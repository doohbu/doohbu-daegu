#!/usr/bin/env python3
"""앱 서버: 화면을 내보내고, 아직 모델이 없는 단지를 고르면 자료를 받아 모델을 만든다. 표준 라이브러리만 쓴다.

python3 scripts/app_server.py --sites-dir <단지 목록 폴더> --env-file <키 파일> [--host 127.0.0.1] [--port 8000]

- 만든 단지는 <단지 목록 폴더>/auto/<단지 번호>/site.json 에 두고, 다음부터는 바로 연다.
- POST /api/complex/<번호> 만들기 시작, GET /api/complex/<번호> 진행. 한 번에 한 단지씩 만든다.
- 이름 목록 (index.json) 에 있는 번호만 받는다. 다른 사이트에서 보낸 요청은 받지 않는다.
- --facade-cmd 를 주면 모델을 만든 뒤 그 명령에 <단지 폴더> <번호> 를 붙여 부른다. 명령은 한 줄 JSON 으로 진행을 알리고 (docs/site-format.md '외벽 단계') site.json 을 바꾼다.
- --around-cmd 도 같은 꼴이다. 외벽 다음에 단지 둘레의 3D 를 만들어 site.json 에 around 를 더한다.
- --picture-cmd 를 주면 화면에 '고품질 저장' 이 생긴다. POST /api/picture 로 지금 시점과 조명을 받아 한 장씩 그리고, 결과는 메모리에 잠깐만 둔다 (docs/site-format.md '고품질 그림').
- 받은 자료로 만든 결과가 나가므로 내부망 주소에만 연다.
- --public 은 밖에 내보일 판이다. 사진 · 땅 사진 · 둘레를 쓰지 않고, 만든 결과를 디스크에 적지 않고 메모리에 잠깐만 둔다.
  단지 폴더에서는 이름 목록 (index.json) 만 읽는다. 만들기 횟수를 사람마다, 하루마다 제한한다. 127.0.0.1 에만 열리므로 앞에 중계 (https) 를 둔다.
"""
import argparse
import functools
import http.server
import json
import math
import queue
import re
import secrets
import shlex
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect  # noqa: E402
import ground  # noqa: E402
import serve  # noqa: E402

MAX_WAITING = 20


class Jobs:
    steps, land = collect.STAGES, True
    # 모델을 연 뒤에 하는 일: 기다릴 때의 글, 넘어졌을 때의 글, 끝나면 목록에 적을 글
    LATER = {'photo': ('실제 외벽 사진을 준비합니다.', '외벽 사진을 붙이다가 멈췄습니다. 지금 모델은 그대로 쓸 수 있습니다.', '실제 외벽 사진을 입힌 추정 모델'),
             'around': ('둘레를 3D로 만들 준비를 합니다.', '둘레를 만들다가 멈췄습니다. 단지는 그대로 쓸 수 있습니다.', None)}

    def __init__(self, folder, source, codes, facade=None, around=None):
        self.auto, self.source, self.codes = folder / 'auto', source, codes
        self.commands = {k: c for k, c in (('photo', facade), ('around', around)) if c}
        self.later, self.painting = {}, queue.Queue()
        self.auto.mkdir(exist_ok=True)
        self.state, self.lock, self.line = {}, threading.Lock(), queue.Queue()
        threading.Thread(target=self.work, daemon=True).start()
        if self.commands:
            threading.Thread(target=self.paint, daemon=True).start()

    def look(self, code):
        with self.lock:
            s, later = self.state.get(code), {k: self.later.get((k, code)) for k in self.LATER}
        m = self.meta(code) or {}
        later = {k: v or m.get(k) for k, v in later.items()}
        if s:
            return dict(s, seconds=round((s.get('ended') or time.time()) - s['began'], 1), **later)
        return {'state': 'ready', **m, **later} if m else {'state': 'none'}

    # ---- 외벽과 둘레: 모델을 먼저 열어 주고 뒤에서 만든다. 넘어져도 모델은 그대로다 ----
    def dress(self, code):
        """아직 하지 않은 일이 있으면 줄에 세운다. 외벽이 먼저다"""
        m = self.meta(code)
        for kind in self.commands if m else ():
            with self.lock:
                if m.get(kind) or (kind, code) in self.later:
                    continue
                self.later[kind, code] = {'state': 'waiting', 'text': self.LATER[kind][0]}
            self.painting.put((kind, code))

    def paint(self):
        while True:
            kind, code = self.painting.get()
            last = {'state': 'failed', 'text': self.LATER[kind][1]}
            try:
                p = subprocess.Popen([*self.commands[kind], str(self.auto / code), code], stdout=subprocess.PIPE, text=True)
                killer = threading.Timer(5400 if kind == 'around' else 1800, p.kill)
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
                            self.later[kind, code] = {'state': 'working', 'text': str(d.get('text', ''))}
                p.wait()
                killer.cancel()
                if last['state'] == 'ready':
                    note = self.LATER[kind][2]
                    self.save(code, None, {**self.meta(code), kind: last, **({'note': note} if note else {})})
            except Exception as e:                              # noqa: BLE001
                print(f'{code} {kind} 넘어짐: {type(e).__name__}', file=sys.stderr, flush=True)
            with self.lock:
                self.later[kind, code] = last
            print(code, kind, last, flush=True)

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
            self.state[code] = {'state': 'waiting', 'step': 0, 'steps': list(self.steps), 'began': time.time()}
        self.line.put(code)

    def put(self, code, **new):
        with self.lock:
            self.state[code].update(new)

    def work(self):
        while True:
            code = self.line.get()
            try:
                site, meta = collect.build(code, self.source, lambda i: self.put(code, state='working', step=i))
                if self.land:
                    self.lay(code, site)
                self.put(code, step=len(self.steps) - 1)
                self.save(code, site, {**meta, 'site': f'{code}/site.json'})
                self.put(code, state='ready', ended=time.time(), **{**meta, 'site': f'{code}/site.json'})
                self.dress(code)
            except collect.Stop as e:
                self.put(code, state='failed', stage=e.stage, reason=e.reason, ended=time.time())
            except Exception as e:                              # noqa: BLE001 — 한 단지가 넘어져도 서버는 계속 돈다
                print(f'{code} 넘어짐: {type(e).__name__}', file=sys.stderr, flush=True)
                step = self.look(code).get('step', 0)
                self.put(code, state='failed', stage=self.steps[step], reason='자료를 처리하다가 예상하지 못한 문제가 생겼습니다.', ended=time.time())
            print(code, {k: v for k, v in self.look(code).items() if k in ('state', 'stage', 'reason', 'dongs', 'seconds')}, flush=True)

    def lay(self, code, site):
        self.put(code, step=collect.STAGES.index(ground.STAGE))
        try:
            pictures = ground.add(site, self.source)
            (self.auto / code).mkdir(exist_ok=True)
            ground.write(self.auto / code, pictures)
        except Exception as e:                                  # noqa: BLE001 — 땅을 못 만들어도 건물은 평평한 땅 위에 연다
            print(f'{code} 땅 넘어짐: {e if isinstance(e, collect.Stop) else type(e).__name__}', file=sys.stderr, flush=True)
            site.pop('ground', None)
            site['notes'].append('땅을 만들지 못해 평평한 바닥으로 보입니다.' + (f' {e.reason}' if isinstance(e, collect.Stop) else ''))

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


def clean_picture(d):
    """화면이 보낸 부탁에서 아는 값만 골라 다시 적는다. 틀리면 ValueError"""
    def num(v, lo, hi):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
            raise ValueError('숫자')
        return float(v)

    def vec(v, most=5e4):
        if not isinstance(v, list) or len(v) != 3:
            raise ValueError('좌표')
        return [num(x, -most, most) for x in v]
    if not isinstance(d, dict) or not isinstance(d.get('plan'), dict) or not isinstance(d.get('view'), dict):
        raise ValueError('모양')
    entries, out = d['plan'].get('entries'), []
    if not isinstance(entries, list) or len(entries) > 1000:
        raise ValueError('조명 수')
    for i, e in enumerate(entries):
        kind = e.get('type') if isinstance(e, dict) else None
        if kind not in ('line', 'indirect', 'flood') or not isinstance(e.get('points'), list) or len(e['points']) != {'line': 2, 'indirect': 3, 'flood': 1}[kind]:
            raise ValueError('조명')
        if not isinstance(e.get('color'), str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', e['color']):
            raise ValueError('색')
        out.append({'id': i + 1, 'type': kind, 'points': [vec(p) for p in e['points']], 'normal': vec(e.get('normal'), 2), 'front': vec(e.get('front'), 2), 'color': e['color'],
                    'offset': num(e.get('offset'), 0, 1), 'intensity': num(e.get('intensity'), 1, 10), 'elevation': num(e.get('elevation'), -25, 88), 'angle': num(e.get('angle'), 15, 100), 'pan': num(e.get('pan'), -180, 180)})
    v = d['view']
    view = {'position': vec(v.get('position')), 'target': vec(v.get('target')), 'fov': num(v.get('fov'), 10, 120)}
    if math.dist(view['position'], view['target']) < .01:
        raise ValueError('시점')
    width = 1920 if d.get('width') == 1920 else 2560
    return {'plan': {'entries': out}, 'view': view, 'size': [width, round(width / num(d.get('aspect'), 1, 2.4) / 2) * 2], 'around': d.get('around') is not False}


class Pictures:
    """고품질 그림: 한 번에 한 장씩 그린다. 결과는 메모리에만 있고 KEEP 초가 지나면 지운다."""
    KEEP, WAITING, MOST = 900, 5, 12

    def __init__(self, folder, command, limit=420):
        self.folder, self.command, self.limit = folder, command, limit
        self.jobs, self.lock, self.line = {}, threading.Lock(), queue.Queue()
        threading.Thread(target=self.work, daemon=True).start()

    def ask(self, data):
        site = data.get('site') if isinstance(data, dict) else None
        if not isinstance(site, str) or not re.fullmatch(r'(auto/)?[A-Za-z0-9_-]+', site) or not (self.folder / site / 'site.json').is_file():
            raise ValueError('단지')
        wanted, now = clean_picture(data), time.time()
        with self.lock:
            done = sorted((k for k, j in self.jobs.items() if j.get('ended')), key=lambda k: self.jobs[k]['ended'])
            for k in [k for k in done if now - self.jobs[k]['ended'] > self.KEEP] + done[:-self.MOST]:
                self.jobs.pop(k, None)
            if sum(j['state'] == 'waiting' for j in self.jobs.values()) >= self.WAITING:
                return None
            key = secrets.token_hex(12)
            self.jobs[key] = {'state': 'waiting', 'text': '앞의 그림이 끝나기를 기다립니다.', 'began': now, 'site': site, 'wanted': wanted}
        self.line.put(key)
        return key

    def look(self, key):
        with self.lock:
            j = self.jobs.get(key)
            if not j:
                return None
            ahead = sum(o['state'] in ('waiting', 'working') and o['began'] < j['began'] for o in self.jobs.values())
            return {'id': key, 'state': j['state'], 'text': j['text'], 'ahead': ahead, 'seconds': round((j.get('ended') or time.time()) - j['began'], 1)}

    def png(self, key):
        with self.lock:
            return (self.jobs.get(key) or {}).get('png')

    def put(self, key, **new):
        with self.lock:
            self.jobs[key].update(new)

    def work(self):
        while True:
            key = self.line.get()
            last, png = {'state': 'failed', 'text': '고품질 그림을 그리다가 멈췄습니다.'}, None
            try:
                with self.lock:
                    j = self.jobs[key]
                    j.update(state='working', text='고품질 그림을 그리는 중입니다.')
                with tempfile.TemporaryDirectory(prefix='light-picture-') as t:
                    wanted, out = Path(t, 'wanted.json'), Path(t, 'out.png')
                    wanted.write_text(json.dumps(j['wanted']), encoding='utf-8')
                    p = subprocess.Popen([*self.command, str(self.folder / j['site']), str(wanted), str(out)], stdout=subprocess.PIPE, text=True)
                    killer = threading.Timer(self.limit, p.kill)
                    killer.start()
                    for line in p.stdout:
                        try:
                            d = json.loads(line)
                        except ValueError:
                            continue
                        if d.get('state') in ('ready', 'failed'):
                            last = {'state': d['state'], 'text': str(d.get('text', ''))}
                        elif d.get('text'):
                            self.put(key, text=str(d['text']))
                    p.wait()
                    killer.cancel()
                    if last['state'] == 'ready':
                        png = out.read_bytes()
            except Exception as e:                              # noqa: BLE001 — 한 장이 넘어져도 다음 그림은 그린다
                print(f'그림 넘어짐: {type(e).__name__}', file=sys.stderr, flush=True)
                last = {'state': 'failed', 'text': '고품질 그림을 그리다가 멈췄습니다.'}
            self.put(key, **last, png=png, ended=time.time())
            print('그림', self.look(key), flush=True)


class PublicJobs(Jobs):
    """밖에 내보일 판. 결과는 메모리에만 있고 keep 초가 지나면 지운다."""
    steps, land = tuple(s for s in collect.STAGES if s != ground.STAGE), False
    MOST = 100                                                  # 한꺼번에 들고 있는 단지

    def __init__(self, source, codes, keep=1800, each=10, daily=200):
        self.source, self.codes, self.commands, self.later = source, codes, {}, {}
        self.keep, self.each, self.daily = keep, each, daily
        self.state, self.lock, self.line = {}, threading.Lock(), queue.Queue()
        self.made, self.asked = {}, deque()                     # {번호: (때, 건물 자료, 요약)}, [(때, 누구)]
        threading.Thread(target=self.work, daemon=True).start()
        threading.Thread(target=self.sweep, daemon=True).start()

    def sweep(self):
        while True:
            time.sleep(min(30, self.keep / 4))
            self.forget()

    def forget(self):
        now = time.time()
        with self.lock:
            old = [c for c, m in self.made.items() if now - m[0] > self.keep]
            old += sorted((c for c in self.made if c not in old), key=lambda c: self.made[c][0])[:max(0, len(self.made) - len(old) - self.MOST)]
            for c in old:
                del self.made[c]
            for c in [c for c, s in self.state.items() if c in old or s['state'] == 'failed' and now - s['ended'] > self.keep]:
                del self.state[c]
            while self.asked and now - self.asked[0][0] > 86400:
                self.asked.popleft()

    def meta(self, code):
        with self.lock:
            m = self.made.get(code)
        return dict(m[2]) if m else None

    def site(self, code):
        self.forget()
        with self.lock:
            m = self.made.get(code)
        return m[1] if m else None

    def ask(self, code, who):
        """만들기를 부탁한다. 이미 있거나 만드는 중이면 횟수에 넣지 않는다."""
        self.forget()
        now = time.time()
        with self.lock:
            s = self.state.get(code)
            if code in self.made or s and s['state'] in ('waiting', 'working'):
                return
            if len(self.asked) >= self.daily:
                raise collect.Stop('대기', '오늘 새로 만들 수 있는 단지 수를 다 썼습니다. 내일 다시 눌러 주세요.')
            if sum(w == who and now - t < 3600 for t, w in self.asked) >= self.each:
                raise collect.Stop('대기', f'한 시간에 {self.each}곳까지 만들 수 있습니다. 잠시 뒤에 다시 눌러 주세요.')
            self.asked.append((now, who))
        self.start(code)

    def save(self, code, site, meta):
        site['internal'] = meta['internal'] = False
        site['attribution'] += ' · 공간정보 오픈플랫폼 (브이월드) 을 이용해 만듦'
        with self.lock:
            self.made[code] = (time.time(), site, meta)


class Handler(serve.Handler):
    jobs = pictures = None

    def end_headers(self):
        if self.pictures and self.path.split('?')[0].endswith('/site.json'):
            self.send_header('X-Light-Picture', '1')            # 화면은 이것을 보고 '고품질로 저장' 을 보인다
        super().end_headers()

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
        m = self.pictures and re.fullmatch(r'/api/picture/([0-9a-f]{24})(\.png)?', self.path)
        if m:
            data = self.pictures.png(m[1]) if m[2] else self.pictures.look(m[1])
            if not data:
                return self.reply(404, {'state': 'none'})
            if not m[2]:
                return self.reply(200, data)
            self.send_response(200)
            self.send_header('Content-Type', 'image/png')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            return self.wfile.write(data)
        if self.path.startswith('/api/'):
            code = self.wanted()
            if not code:
                return self.reply(404, {'state': 'none'})
            if self.headers.get('X-Light-App') == '1':          # 앱이 연 단지에 외벽이 없으면 이때 줄에 세운다
                self.jobs.dress(code)
            return self.reply(200, self.jobs.look(code))
        return super().do_GET()

    def picture(self):
        if self.headers.get('X-Light-App') != '1':
            return self.reply(403, {'state': 'none'})
        n = self.headers.get('Content-Length', '')
        if not n.isdigit() or int(n) > 2_000_000:
            self.close_connection = True
            return self.reply(413, {'state': 'failed', 'text': '조명이 너무 많아 그리지 못했습니다.'})
        try:
            key = self.pictures.ask(json.loads(self.rfile.read(int(n))))
        except (ValueError, TypeError, RecursionError):
            return self.reply(400, {'state': 'failed', 'text': '이 화면은 고품질로 그리지 못합니다.'})
        if not key:
            return self.reply(503, {'state': 'failed', 'text': '기다리는 그림이 많습니다. 잠시 뒤에 다시 눌러 주세요.'})
        return self.reply(202, self.pictures.look(key))

    def do_POST(self):
        if self.pictures and self.path == '/api/picture':
            return self.picture()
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


class PublicHandler(Handler):
    timeout, index = 20, b'{}'                                  # 느리게 붙잡고 있는 연결은 끊는다

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == '/api/health':
            return self.reply(200, {'collect': True, 'steps': list(self.jobs.steps)})
        if path == '/sites/index.json':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(self.index)))
            self.end_headers()
            return self.wfile.write(self.index)
        m = re.fullmatch(r'/sites/auto/([A-Z]\d{6,10})/site\.json', path)
        if m:
            site = self.jobs.site(m[1])
            return self.reply(200, site) if site else self.reply(404, {'state': 'none'})
        return super().do_GET()

    def do_POST(self):
        code = self.wanted()
        if not code:
            return self.reply(404, {'state': 'none'})
        if self.headers.get('X-Light-App') != '1':
            return self.reply(403, {'state': 'none'})
        who = (self.headers.get('X-Forwarded-For') or '').split(',')[-1].strip() or self.client_address[0]     # 바로 앞의 중계가 적은 값만 믿는다
        try:
            self.jobs.ask(code, who)
        except collect.Stop as e:
            return self.reply(429, {'state': 'failed', 'stage': e.stage, 'reason': e.reason})
        return self.reply(202, self.jobs.look(code))


class Server(http.server.ThreadingHTTPServer):
    """동시에 받는 연결을 묶는다. 넘치면 바로 끊는다."""
    room = threading.BoundedSemaphore(64)

    def process_request(self, request, client_address):
        if not self.room.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.room.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.room.release()


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--sites-dir', type=Path, required=True)
    a.add_argument('--env-file', type=Path)
    a.add_argument('--host', default='127.0.0.1')
    a.add_argument('--port', type=int, default=8000)
    for n in ('vworld', 'kapt', 'register', 'terrain'):
        a.add_argument(f'--{n}-url', help='시험용: 자료 주소를 바꾼다')
    a.add_argument('--facade-cmd', help='모델을 만든 뒤 부를 외벽 명령')
    a.add_argument('--around-cmd', help='외벽 다음에 부를 둘레 명령')
    a.add_argument('--picture-cmd', help='고품질 그림을 그릴 명령')
    a.add_argument('--gap', type=float, default=1.1, help='같은 곳에 보내는 요청 사이의 초')
    a.add_argument('--public', action='store_true', help='밖에 내보일 판: 사진 없이, 디스크에 남기지 않고, 횟수를 제한한다')
    a.add_argument('--keep', type=float, default=1800, help='--public: 만든 결과를 메모리에 두는 초')
    a.add_argument('--each', type=int, default=10, help='--public: 한 사람이 한 시간에 새로 만들 수 있는 단지')
    a.add_argument('--daily', type=int, default=200, help='--public: 하루에 새로 만들 수 있는 단지')
    o = a.parse_args()
    if o.public and (o.facade_cmd or o.around_cmd or o.picture_cmd):
        a.error('--public 에는 외벽 · 둘레 · 그림 명령을 함께 쓰지 않는다')
    if o.public and o.host != '127.0.0.1':
        a.error('--public 은 127.0.0.1 에만 연다')
    if o.host in ('0.0.0.0', '::', ''):
        a.error('모든 주소에 열지 않는다. 내부망 주소 하나를 준다')
    folder = o.sites_dir.resolve()
    index = (folder / 'index.json').read_bytes()
    codes = {r[0] for r in json.loads(index)['rows']}
    urls = {n: getattr(o, f'{n}_url') for n in ('vworld', 'kapt', 'register', 'terrain') if getattr(o, f'{n}_url')}
    source = collect.Sources(collect.read_env(o.env_file), gap=o.gap, **urls)
    if o.public:
        jobs = PublicJobs(source, codes, o.keep, o.each, o.daily)
        handler, server = type('H', (PublicHandler,), {'jobs': jobs, 'index': index}), Server
    else:
        jobs = Jobs(folder, source, codes, *(shlex.split(c) if c else None for c in (o.facade_cmd, o.around_cmd)))
        handler, server = type('H', (Handler,), {'mounts': {'sites': folder}, 'jobs': jobs, 'pictures': Pictures(folder, shlex.split(o.picture_cmd)) if o.picture_cmd else None}), http.server.ThreadingHTTPServer
    with server((o.host, o.port), functools.partial(handler, directory=str(serve.ROOT))) as srv:
        print(f'http://{o.host}:{srv.server_port}/', flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
