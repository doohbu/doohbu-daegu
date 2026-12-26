"""고품질 저장 시험 (app_server.py --picture-cmd). 가짜 그리기 명령을 쓰므로 그래픽 장치도 밖으로 나가는 요청도 없다.

python tests/test_picture.py
"""
import http.client
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import HOOK, PROTO, SITE, Report

R = Report()
FAKE = '''
import json, struct, sys, time, zlib
folder, wanted, out = sys.argv[1:]
d = json.load(open(wanted)); open(folder + '/seen.json', 'w').write(json.dumps(d))
print('섞여 나온 글'); print(json.dumps({'text': '시험으로 그리는 중입니다.'}), flush=True); time.sleep(1.2)
if d['view']['fov'] == 33: print(json.dumps({'state': 'failed', 'text': '컴퓨터가 바쁩니다.'})); sys.exit(1)
if d['view']['fov'] == 34: sys.exit(1)
w, h = d['size']; c = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
open(out, 'wb').write(b'\\x89PNG\\r\\n\\x1a\\n' + c(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0)) + c(b'IDAT', zlib.compress((b'\\0' + b'\\x40' * w) * h)) + c(b'IEND', b''))
print(json.dumps({'state': 'ready', 'text': '됨'}))
'''
LAMP = {'type': 'line', 'points': [[0, 5, 0], [3, 5, 0]], 'normal': [0, 0, 1], 'front': [0, 0, 1], 'color': '#ffb46b', 'offset': .18, 'intensity': 7, 'elevation': 40, 'angle': 45, 'pan': 0}
GOOD = {'site': 'auto/A10000001', 'plan': {'entries': [LAMP]}, 'view': {'position': [0, 10, 50], 'target': [0, 5, 0], 'fov': 55}, 'aspect': 1.6, 'width': 2560, 'around': True}


def call(url, data=None, head=True):
    body = None if data is None else data if isinstance(data, bytes) else json.dumps(data).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, {'X-Light-App': '1'} if head else {}), timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def huge(base):
    """길이만 크게 적어 보낸다. 서버는 본문을 읽지 않고 거절해야 한다"""
    c = http.client.HTTPConnection(base.split('/')[2], timeout=20)
    c.putrequest('POST', '/api/picture')
    for k, v in (('X-Light-App', '1'), ('Content-Length', '2000001')):
        c.putheader(k, v)
    c.endheaders()
    return c.getresponse().status


def finish(api, key):
    for _ in range(150):
        s = json.loads(call(f'{api}/{key}')[1])
        if s['state'] in ('ready', 'failed'):
            return s
        time.sleep(.2)
    raise RuntimeError('끝나지 않음')


def serve(tmp, *more):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    p = subprocess.Popen([sys.executable, str(PROTO / 'scripts/app_server.py'), '--sites-dir', tmp, '--port', '0', *more], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    return p, p.stdout.readline().strip()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        sites = Path(tmp)
        (sites / 'index.json').write_text('{"format":"light-index","version":1,"rows":[]}', encoding='utf-8')
        shutil.copytree(SITE / 'data/example', sites / 'auto/A10000001')
        (sites / 'fake.py').write_text(FAKE, encoding='utf-8')
        plain, base0 = serve(tmp)
        srv, base = serve(tmp, '--picture-cmd', shlex.join([sys.executable, str(sites / 'fake.py')]))
        api = base + 'api/picture'
        try:
            has = lambda b: urllib.request.urlopen(b + 'sites/auto/A10000001/site.json', timeout=20).headers.get('X-Light-Picture')
            no = has(base0), has(base), call(base0 + 'api/picture', GOOD)[0]
            R.add('명령이 없으면 쓰지 않는다', no == (None, '1', 404), str(no))
            swap = lambda **k: {**GOOD, **k}
            view = lambda **k: swap(view={**GOOD['view'], **k})
            lamp = lambda **k: swap(plan={'entries': [{**LAMP, **k}]})
            bad = [swap(site='../auto/A10000001'), swap(site='auto/A10000002'), swap(site=None), swap(aspect='1'), swap(plan={}), swap(plan={'entries': [LAMP] * 1001}), view(position=[0, 1]), view(position=[0, float('nan'), 0]), view(position=[0, 5, 0]),
                   lamp(color='red'), lamp(type='x'), lamp(points=[[0, 0, 0]]), lamp(intensity=1e9), [], 3, b'{', b'[' * 100000]
            got = [call(api, b)[0] for b in bad]
            R.add('틀린 부탁은 거절', set(got) == {400}, str(got))
            got = call(api, GOOD, head=False)[0], huge(base), call(api + '/' + '0' * 24)[0], call(api + '/' + '0' * 24 + '.png')[0]
            R.add('다른 사이트 · 큰 부탁 · 모르는 번호', got == (403, 413, 404, 404), str(got))
            asked = [call(api, GOOD) for _ in range(9)]
            codes = [c for c, _ in asked]
            R.add('기다리는 그림은 5장까지', 5 <= codes.count(202) <= 6 and codes[-1] == 503, str(codes))
            keys = [json.loads(b)['id'] for c, b in asked if c == 202]
            ends = [finish(api, k) for k in keys]
            png = call(f'{api}/{keys[0]}.png')[1]
            R.add('차례로 모두 그린다', all(e['state'] == 'ready' for e in ends) and png[:4] == b'\x89PNG', str([e['seconds'] for e in ends]))
            fail = [finish(api, json.loads(call(api, view(fov=f))[1])['id']) for f in (33, 34)]
            R.add('멈춘 까닭을 알린다', [f['state'] for f in fail] == ['failed'] * 2 and fail[0]['text'] == '컴퓨터가 바쁩니다.' and fail[1]['text'], str([f['text'] for f in fail]))
            with sync_playwright() as p:
                b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
                pg = b.new_page(viewport={'width': 1200, 'height': 800}, accept_downloads=True)
                pg.set_default_timeout(90000)
                errors = []
                pg.on('pageerror', lambda e: errors.append(str(e)))
                pg.route('**/js/app.js', lambda r: r.fulfill(body=(SITE / 'js/app.js').read_text(encoding='utf-8') + HOOK, content_type='text/javascript'))
                pg.goto(base0 + '?site=sites/auto/A10000001/site.json')
                pg.wait_for_function('window.__t&&document.getElementById("status").textContent.includes("누르세요")')
                pg.wait_for_timeout(500)
                R.add('명령이 없으면 단추도 없다', not pg.is_visible('#btnFine'), '')
                pg.goto(base + '?site=sites/auto/A10000001/site.json')
                pg.wait_for_selector('#btnFine:visible')
                pg.evaluate("""()=>{const b=__t.records()[0],w=[...b.walls].sort((x,y)=>y.length-x.length)[0],V=u=>new __t.THREE.Vector3(w.a[0]+(w.b[0]-w.a[0])*u,w.y0+3,w.a[1]+(w.b[1]-w.a[1])*u);
                  for(const u of [.2,.8])__t.select({point:V(u),normal:new __t.THREE.Vector3(w.normal[0],0,w.normal[1]),buildingId:b.id,isBuilding:true,isSky:false});}""")
                with pg.expect_download(timeout=30000) as got:
                    pg.click('#btnFine')
                    pg.wait_for_function('document.getElementById("btnFine").textContent.includes("시험으로 그리는 중")')
                    busy = pg.is_disabled('#btnFine') and pg.is_enabled('#btnPicture')
                cam = pg.evaluate('({p:__t.camera.position.toArray(),t:__t.controls.target.toArray(),n:__t.inst().length})')
                seen = json.loads((sites / 'auto/A10000001/seen.json').read_text())
                same = all(abs(a - b) < .5 for a, b in zip(seen['view']['position'] + seen['view']['target'], cam['p'] + cam['t']))
                R.add('화면에서 눌러 내려받는다', '밤-고품질' in got.value.suggested_filename and seen['size'][0] == 2560 and busy, f"{got.value.suggested_filename} {seen['size']}")
                R.add('지금 시점과 단 조명을 보낸다', same and len(seen['plan']['entries']) == cam['n'] == 1, str(cam))
                pg.wait_for_function('!document.getElementById("btnFine").disabled')
                pg.evaluate('__t.camera.fov=33')
                pg.click('#btnFine')
                pg.wait_for_function('document.getElementById("status").textContent.includes("컴퓨터가 바쁩니다")')
                R.add('안 되면 다른 길을 알려 준다', '밤 그림 저장' in pg.inner_text('#status') and pg.is_enabled('#btnFine') and not errors, pg.inner_text('#status') + str(errors))
                b.close()
        finally:
            for s in (srv, plain):
                s.terminate()
                s.wait()
    return R.finish()


if __name__ == '__main__':
    sys.exit(main())
