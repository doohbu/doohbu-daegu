"""밖에 내보일 판 (app_server.py --public) 시험. 가짜 자료 서버를 띄우므로 밖으로 나가는 요청이 없다.

python tests/test_public.py
"""
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import HOOK, PROTO, SITE, Report
from test_collect import COMPLEX, SEEN, Fake

R = Report()


def call(url, method='GET', **headers):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers, method=method), timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def ask(api, code, who):
    return call(api + code, 'POST', **{'X-Light-App': '1', 'X-Forwarded-For': who})


def main():
    fake = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Fake)
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    f = f'http://127.0.0.1:{fake.server_port}'
    with tempfile.TemporaryDirectory() as tmp:
        sites = Path(tmp)
        rows = [[k, v['kaptName'], ' '.join(v['kaptAddr'].split()[:3]), None] for k, v in COMPLEX.items()]
        (sites / 'index.json').write_text(json.dumps({'format': 'light-index', 'version': 1, 'rows': rows}, ensure_ascii=False), encoding='utf-8')
        # 같은 폴더에 내부 자료가 섞여 있어도 나가지 않아야 한다
        (sites / 'auto/A10000009').mkdir(parents=True)
        for p in ('catalog.json', 'auto/catalog.json', 'auto/A10000009/site.json', 'auto/A10000009/wall.glb'):
            (sites / p).write_text('{"inside":"internal-only"}', encoding='utf-8')
        before = sorted(str(p) for p in sites.rglob('*'))
        env = dict(os.environ, DATA_GO_KR_KEY='secret-gov-0001', VWORLD_API_KEY='secret-map-0002', VWORLD_DOMAIN='', PYTHONDONTWRITEBYTECODE='1')
        cmd = [sys.executable, str(PROTO / 'scripts/app_server.py'), '--sites-dir', tmp, '--port', '0', '--public']
        no = [subprocess.run([*cmd, *more], capture_output=True, env=env, timeout=20).returncode for more in (['--host', '100.64.0.1'], ['--around-cmd', 'true'], ['--facade-cmd', 'true'])]
        R.add('밖의 주소와 사진 명령은 거절', no == [2, 2, 2], str(no))
        srv = subprocess.Popen([*cmd, '--gap', '0.05', '--keep', '12', '--each', '2', '--daily', '4', '--vworld-url', f + '/vw', '--kapt-url', f + '/kapt',
                                '--register-url', f + '/reg', '--terrain-url', f + '/dem'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        try:
            base = srv.stdout.readline().strip()
            api, bad = base + 'api/complex/', []
            inside = [call(base + p) for p in ('sites/catalog.json', 'sites/auto/catalog.json', 'sites/auto/A10000009/site.json', 'sites/auto/A10000009/wall.glb', 'sites/../sites/catalog.json', 'sites/')]
            R.add('내부 자료가 나가지 않음', all(s == 404 and b'internal-only' not in b for s, b in inside), str([s for s, _ in inside]))
            with sync_playwright() as p:
                b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
                pg = b.new_page(viewport={'width': 1250, 'height': 800})
                pg.on('pageerror', lambda e: bad.append(str(e)[:200]))
                pg.route('**/js/app.js', lambda r: r.fulfill(body=(SITE / 'js/app.js').read_text(encoding='utf-8') + HOOK, content_type='text/javascript'))
                opened = "window.__t&&__t.records().length===4&&document.getElementById('datasetBanner').textContent.includes('건물')"
                pg.goto(base)
                pg.wait_for_selector('#finderList li')
                pg.fill('#finderInput', '가온하늘마루')
                pg.wait_for_function('document.querySelector("#finderList li b")?.textContent==="가온하늘마루"')
                pg.press('#finderInput', 'Enter')
                pg.wait_for_url('**/?site=*', timeout=20000)
                pg.wait_for_function(opened, timeout=30000, polling=200)
                text, credit = pg.inner_text('#datasetBanner'), pg.text_content('#attribution')
                R.add('사진 없이 모델이 열림', '내부 전용' not in text and '추정 모델' in text and '브이월드' in credit and not any('/wmts/' in s or '/dem/' in s for s in SEEN), credit)
                n = len(SEEN)
                R.add('이미 만든 단지는 다시 받지 않음', ask(api, 'A10000001', '9.9.9.9')[0] == 202 and len(SEEN) == n, '횟수에도 넣지 않는다')
                R.add('디스크에 남기지 않음', sorted(str(p) for p in sites.rglob('*')) == before, '')
                end = time.time() + 40
                while call(base + 'sites/auto/A10000001/site.json')[0] == 200 and time.time() < end:
                    time.sleep(.5)
                gone = call(base + 'sites/auto/A10000001/site.json')[0]
                pg.reload()
                pg.wait_for_function(opened, timeout=30000, polling=200)
                R.add('시간이 지나면 지우고, 주소로 열면 다시 만듦', gone == 404 and len(SEEN) > n, f'지운 뒤 {gone}')
                b.close()
            # 여기까지 127.0.0.1 이 2번 썼다. 한 사람 2번, 하루 4번
            me = json.loads(call(api + 'A10000002', 'POST', **{'X-Light-App': '1'})[1])
            forged = ask(api, 'A10000002', '7.7.7.7, 127.0.0.1')
            one = ask(api, 'A10000002', '1.1.1.1')[0]
            two = ask(api, 'A10000003', '2.2.2.2')[0]
            for c in ('A10000002', 'A10000003'):
                end = time.time() + 20
                while json.loads(call(api + c)[1])['state'] != 'failed' and time.time() < end:
                    time.sleep(.1)
            full = ask(api, 'A10000002', '3.3.3.3')
            R.add('한 사람의 횟수 제한', '한 시간에 2곳' in me.get('reason', '') and forged[0] == 429, '앞에 거짓 주소를 붙여도 막힌다')
            R.add('하루 횟수 제한', (one, two, full[0]) == (202, 202, 429) and '오늘' in json.loads(full[1])['reason'], str((one, two, full[0])))
            R.add('다른 사이트의 요청 거절', call(api + 'A10000001', 'POST')[0] == 403 and ask(api, 'A99999999', '1.1.1.1')[0] == 404, '')
            R.add('화면 오류 0', not bad, str(bad[:2]))
        finally:
            srv.terminate()
            log = srv.communicate(timeout=10)[0]
        R.add('키가 기록에 없음', 'secret-' not in log, f'기록 {len(log)}자')
    return R.finish()


if __name__ == '__main__':
    sys.exit(main())
