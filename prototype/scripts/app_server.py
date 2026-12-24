#!/usr/bin/env python3
"""앱 서버: 화면을 내보내고, 아직 모델이 없는 단지를 고르면 자료를 받아 모델을 만든다. 표준 라이브러리만 쓴다.

python3 scripts/app_server.py --sites-dir <단지 목록 폴더> --env-file <키 파일> [--host 127.0.0.1] [--port 8000]

- 만든 단지는 <단지 목록 폴더>/auto/<단지 번호>/site.json 에 두고, 다음부터는 바로 연다.
- POST /api/complex/<번호> 만들기 시작, GET /api/complex/<번호> 진행. 한 번에 한 단지씩 만든다.
- 이름 목록 (index.json) 에 있는 번호만 받는다. 다른 사이트에서 보낸 요청은 받지 않는다.
- --facade-cmd 를 주면 모델을 만든 뒤 그 명령에 <단지 폴더> <번호> 를 붙여 부른다. 명령은 한 줄 JSON 으로 진행을 알리고 (docs/site-format.md '외벽 단계') site.json 을 바꾼다.
- 받은 자료로 만든 결과가 나가므로 내부망 주소에만 연다.
"""
import argparse
import functools
import http.server
import json
import queue
import re
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect  # noqa: E402
import ground  # noqa: E402
import serve  # noqa: E402

MAX_WAITING = 20


class Jobs:
    def __init__(self, folder, source, codes, facade=None):
        self.auto, self.source, self.codes, self.facade = folder / 'auto', source, codes, facade
        self.photos, self.painting = {}, queue.Queue()
        self.auto.mkdir(exist_ok=True)
        self.state, self.lock, self.line = {}, threading.Lock(), queue.Queue()
        threading.Thread(target=self.work, daemon=True).start()
        if facade:
            threading.Thread(target=self.paint, daemon=True).start()

    def look(self, code):
        with self.lock:
            s, photo = self.state.get(code), self.photos.get(code)
            if s:
                return dict(s, seconds=round((s.get('ended') or time.time()) - s['began'], 1), photo=photo)
        m = self.meta(code)
        return {'state': 'ready', **m, 'photo': photo or m.get('photo')} if m else {'state': 'none'}

    # ---- 외벽: 모델을 먼저 열어 주고 뒤에서 입힌다. 넘어져도 모델은 그대로다 ----
    def dress(self, code):
        """아직 입히지 않은 단지면 줄에 세운다"""
        m = self.meta(code)
        if not self.facade or not m or m.get('photo'):
            return
        with self.lock:
            if self.photos.get(code, {}).get('state') in ('waiting', 'working', 'none', 'failed'):
                return
            self.photos[code] = {'state': 'waiting', 'text': '실제 외벽 사진을 준비합니다.'}
        self.painting.put(code)

    def paint(self):
        while True:
            code = self.painting.get()
            last = {'state': 'failed', 'text': '외벽 사진을 붙이다가 멈췄습니다. 지금 모델은 그대로 쓸 수 있습니다.'}
            try:
                p = subprocess.Popen([*self.facade, str(self.auto / code), code], stdout=subprocess.PIPE, text=True)
                killer = threading.Timer(1800, p.kill)
                killer.start()
                for line in p.stdout:
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    if d.get('state'):
                        last = {'state': d['state'], 'text': str(d.get('text', ''))}
                    else:
                        with self.lock:
                            self.photos[code] = {'state': 'working', 'text': str(d.get('text', ''))}
                p.wait()
                killer.cancel()
                if last['state'] == 'ready':
                    self.save(code, None, {**self.meta(code), 'photo': last, 'note': '실제 외벽 사진을 입힌 추정 모델'})
            except Exception as e:                              # noqa: BLE001
                print(f'{code} 외벽 넘어짐: {type(e).__name__}', file=sys.stderr, flush=True)
            with self.lock:
                self.photos[code] = last
            print(code, '외벽', last, flush=True)

    def meta(self, code):
        f = self.auto / code / 'meta.json'
        return json.loads(f.read_text(encoding='utf-8')) if f.is_file() else None

    def start(self, code):
        with self.lock:
            s = self.state.get(code)
            if s and s['state'] in ('waiting', 'working'):
                return
            if self.line.qsize() >= MAX_WAITING:
                raise collect.Stop('대기', '만들고 있는 단지가 많습니다. 잠시 뒤에 다시 눌러 주세요.')
            self.state[code] = {'state': 'waiting', 'step': 0, 'steps': list(collect.STAGES), 'began': time.time()}
        self.line.put(code)

    def put(self, code, **new):
        with self.lock:
            self.state[code].update(new)

    def work(self):
        while True:
            code = self.line.get()
            try:
                site, meta = collect.build(code, self.source, lambda i: self.put(code, state='working', step=i))
                self.put(code, step=collect.STAGES.index(ground.STAGE))
                try:
                    pictures = ground.add(site, self.source)
                    (self.auto / code).mkdir(exist_ok=True)
                    ground.write(self.auto / code, pictures)
                except Exception as e:                          # noqa: BLE001 — 땅을 못 만들어도 건물은 평평한 땅 위에 연다
                    print(f'{code} 땅 넘어짐: {e if isinstance(e, collect.Stop) else type(e).__name__}', file=sys.stderr, flush=True)
                    site.pop('ground', None)
                    site['notes'].append('땅을 만들지 못해 평평한 바닥으로 보입니다.' + (f' {e.reason}' if isinstance(e, collect.Stop) else ''))
                self.put(code, step=len(collect.STAGES) - 1)
                self.save(code, site, {**meta, 'site': f'{code}/site.json'})
                self.put(code, state='ready', ended=time.time(), **{**meta, 'site': f'{code}/site.json'})
                self.dress(code)
            except collect.Stop as e:
                self.put(code, state='failed', stage=e.stage, reason=e.reason, ended=time.time())
            except Exception as e:                              # noqa: BLE001 — 한 단지가 넘어져도 서버는 계속 돈다
                print(f'{code} 넘어짐: {type(e).__name__}', file=sys.stderr, flush=True)
                step = self.look(code).get('step', 0)
                self.put(code, state='failed', stage=collect.STAGES[step], reason='자료를 처리하다가 예상하지 못한 문제가 생겼습니다.', ended=time.time())
            print(code, {k: v for k, v in self.look(code).items() if k in ('state', 'stage', 'reason', 'dongs', 'seconds')}, flush=True)

    def save(self, code, site, meta):
        d = self.auto / code
        d.mkdir(exist_ok=True)
        for name, data in (('site.json', site), ('meta.json', meta)):
            if data is None:
                continue
            t = d / (name + '.new')
            t.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            t.replace(d / name)
        keep = ('id', 'kapt', 'name', 'address', 'dongs', 'site', 'note', 'internal')
        rows = [json.loads(f.read_text(encoding='utf-8')) for f in sorted(self.auto.glob('*/meta.json'))]
        t = self.auto / 'catalog.json.new'
        t.write_text(json.dumps({'format': 'light-catalog', 'version': 1, 'complexes': [{k: r[k] for k in keep if k in r} for r in rows]}, ensure_ascii=False), encoding='utf-8')
        t.replace(self.auto / 'catalog.json')


class Handler(serve.Handler):
    jobs = None

    def reply(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def wanted(self):
        m = re.fullmatch(r'/api/complex/([A-Z]\d{6,10})', self.path)
        return m and m[1] if m and m[1] in self.jobs.codes else None

    def do_GET(self):
        if self.path == '/api/health':
            return self.reply(200, {'collect': True, 'steps': list(collect.STAGES)})
        if self.path.startswith('/api/'):
            code = self.wanted()
            if not code:
                return self.reply(404, {'state': 'none'})
            if self.headers.get('X-Light-App') == '1':          # 앱이 연 단지에 외벽이 없으면 이때 줄에 세운다
                self.jobs.dress(code)
            return self.reply(200, self.jobs.look(code))
        return super().do_GET()

    def do_POST(self):
        code = self.wanted()
        if not code:
            return self.reply(404, {'state': 'none'})
        if self.headers.get('X-Light-App') != '1':              # 다른 사이트의 화면은 이 머리말을 붙여 보낼 수 없다
            return self.reply(403, {'state': 'none'})
        try:
            self.jobs.start(code)
        except collect.Stop as e:
            return self.reply(503, {'state': 'failed', 'stage': e.stage, 'reason': e.reason})
        return self.reply(202, self.jobs.look(code))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--sites-dir', type=Path, required=True)
    a.add_argument('--env-file', type=Path)
    a.add_argument('--host', default='127.0.0.1')
    a.add_argument('--port', type=int, default=8000)
    for n in ('vworld', 'kapt', 'register', 'terrain'):
        a.add_argument(f'--{n}-url', help='시험용: 자료 주소를 바꾼다')
    a.add_argument('--facade-cmd', help='모델을 만든 뒤 부를 외벽 명령')
    a.add_argument('--gap', type=float, default=1.1, help='같은 곳에 보내는 요청 사이의 초')
    o = a.parse_args()
    if o.host in ('0.0.0.0', '::', ''):
        a.error('모든 주소에 열지 않는다. 내부망 주소 하나를 준다')
    folder = o.sites_dir.resolve()
    codes = {r[0] for r in json.loads((folder / 'index.json').read_text(encoding='utf-8'))['rows']}
    urls = {n: getattr(o, f'{n}_url') for n in ('vworld', 'kapt', 'register', 'terrain') if getattr(o, f'{n}_url')}
    jobs = Jobs(folder, collect.Sources(collect.read_env(o.env_file), gap=o.gap, **urls), codes, shlex.split(o.facade_cmd) if o.facade_cmd else None)
    handler = type('H', (Handler,), {'mounts': {'sites': folder}, 'jobs': jobs})
    with http.server.ThreadingHTTPServer((o.host, o.port), functools.partial(handler, directory=str(serve.ROOT))) as srv:
        print(f'http://{o.host}:{srv.server_port}/', flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
