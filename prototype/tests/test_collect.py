"""없는 단지 만들기 시험. 가짜 자료 서버를 띄우므로 밖으로 나가는 요청이 없다.

python tests/test_collect.py
"""
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import HOOK, PROTO, SITE, Report
from test_ground import Fake as Pictures

R = Report()
LON, LAT, M = 127.0, 36.0, 1 / 111000
COMPLEX = {                                                      # 가상의 단지. 필지 = 법정동 9999910100 의 번지
    'A10000001': dict(kaptName='가온하늘마루', kaptAddr='한밭광역시 은하구 가온동 10 가온하늘마루', doroJuso='은하로 1', kaptDongCnt='4', bjdCode='9999910100'),
    'A10000002': dict(kaptName='빈터마을', kaptAddr='한밭광역시 은하구 빈터동 20 빈터마을', doroJuso='은하로 2', kaptDongCnt='2', bjdCode='9999910200'),
    'A10000003': dict(kaptName='길잃은마을', kaptAddr='한밭광역시 은하구 안개동 30 길잃은마을', doroJuso='없는길 9', kaptDongCnt='2', bjdCode='9999910300'),
}


def block(name, dong, floors, lot, x, y, w=50, d=12):
    p = [[LON + (x + a) * M, LAT + (y + b) * M] for a, b in ((0, 0), (w, 0), (w, d), (0, d), (0, 0))]
    return {'type': 'Feature', 'properties': {'buld_nm': name, 'buld_nm_dc': dong, 'gro_flo_co': str(floors), 'bd_mgt_sn': f'{lot}{x:03d}{y:03d}'},
            'geometry': {'type': 'MultiPolygon', 'coordinates': [[p]]}}


LOT, NEXT = '9999910100100100000', '9999910100100110000'
MAP = [block('가온마을', '101동', 15, LOT, 0, 0), block('가온마을', '102동', 15, LOT, 0, 60), block('가온마을', '103동', 12, LOT, 0, 120),
       block('가온마을', '104동', 1, NEXT, 90, 120),              # 옆 필지에 있고 지도의 층수가 틀린 동
       block('가온마을', '관리동', 6, LOT, 90, 0), block('다른마을', '101동', 20, '9999910100100990000', 200, 0)]
REGISTER = {('0010',): [('101동', 15), ('102동', 15), ('103동', 14), ('상가동', 6)], ('0011',): [('104동', 15)]}
SEEN = []


class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        SEEN.append(u.path)
        if '/wmts/' in u.path or '/dem/' in u.path:
            body = Pictures().fetch(u.path, '땅', '')
            self.send_response(200)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        gov = lambda items: {'response': {'header': {'resultCode': '00'}, 'body': {'totalCount': len(items), 'items': {'item': items}}}}
        if 'getAphusBassInfo' in u.path:
            c = COMPLEX.get(q['kaptCode'])
            d = {'response': {'header': {'resultCode': '00'}, 'body': {'item': dict(c, kaptCode=q['kaptCode']) if c else None}}}
        elif 'getBrTitleInfo' in u.path:
            d = gov([dict(dongNm=n, grndFlrCnt=f) for n, f in REGISTER.get((q['bun'],), [])])
        elif q.get('service') == 'address':
            where = {'은하로 1': (LON, LAT), '은하로 2': (LON + 5, LAT)}.get(q['address'])
            d = {'response': {'status': 'OK', 'result': {'point': {'x': where[0], 'y': where[1]}}} if where else {'status': 'NOT_FOUND'}}
        else:
            x0, y0, x1, y1 = map(float, q['geomFilter'][4:-1].split(','))
            f = [e for e in MAP if x0 <= e['geometry']['coordinates'][0][0][0][0] <= x1 and y0 <= e['geometry']['coordinates'][0][0][0][1] <= y1]
            d = {'response': {'status': 'OK' if f else 'NOT_FOUND', 'page': {'total': '1'}, 'result': {'featureCollection': {'features': f}}}}
        body = json.dumps(d, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


FACADE = '''import json, os, shutil, sys, time
d, code = sys.argv[1:3]
print(json.dumps({'text': '사진을 붙이는 중입니다.'}), flush=True)
while code == 'A10000001' and not os.path.exists(d + '/../../go'): time.sleep(.1)      # 화면이 열릴 때까지 기다린다
if code == 'A10000001':
    s = json.load(open(d + '/site.json')); shutil.copy(GLB, d + '/wall.glb')
    s['buildings'][0]['mesh'] = {'path': 'wall.glb', 'base_y': 0, 'height': s['buildings'][0]['height']}
    json.dump(s, open(d + '/site.json', 'w')); print(json.dumps({'state': 'ready', 'text': '외벽 사진을 붙였습니다.'}), flush=True)
'''


def post(url, headers):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=b'', headers=headers, method='POST')) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def main():
    fake = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Fake)
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    f = f'http://127.0.0.1:{fake.server_port}'
    with tempfile.TemporaryDirectory() as tmp:
        sites = Path(tmp)
        rows = [[k, v['kaptName'], ' '.join(v['kaptAddr'].split()[:3]), None] for k, v in COMPLEX.items()]
        (sites / 'index.json').write_text(json.dumps({'format': 'light-index', 'version': 1, 'rows': rows}, ensure_ascii=False), encoding='utf-8')
        env = dict(os.environ, DATA_GO_KR_KEY='secret-gov-0001', VWORLD_API_KEY='secret-map-0002', VWORLD_DOMAIN='', PYTHONDONTWRITEBYTECODE='1')
        (sites / 'facade.py').write_text(f'GLB = {str(SITE / "data/example/a.glb")!r}\n' + FACADE, encoding='utf-8')
        srv = subprocess.Popen([sys.executable, str(PROTO / 'scripts/app_server.py'), '--sites-dir', tmp, '--port', '0', '--gap', '0.05', '--facade-cmd', f"{sys.executable} {sites / 'facade.py'}",
                                '--vworld-url', f + '/vw', '--kapt-url', f + '/kapt', '--register-url', f + '/reg', '--terrain-url', f + '/dem'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        try:
            base = srv.stdout.readline().strip()
            api = base + 'api/complex/'
            R.add('다른 사이트의 요청 거절', post(api + 'A10000001', {}) == 403 and post(api + 'A99999999', {'X-Light-App': '1'}) == 404, '머리말이 없으면 403, 목록에 없는 번호는 404')
            bad = []
            with sync_playwright() as p:
                b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
                pg = b.new_page(viewport={'width': 1250, 'height': 800})
                pg.on('pageerror', lambda e: bad.append(str(e)[:200]))
                pg.route('**/js/app.js', lambda r: r.fulfill(body=(SITE / 'js/app.js').read_text(encoding='utf-8') + HOOK, content_type='text/javascript'))

                def choose(name):
                    pg.goto(base)
                    pg.wait_for_selector('#finderList li')
                    pg.fill('#finderInput', name)
                    pg.wait_for_function('n=>document.querySelector("#finderList li b")?.textContent===n', arg=name)
                    pg.press('#finderInput', 'Enter')
                choose('가온하늘마루')
                pg.wait_for_url('**/?site=*', timeout=20000)
                pg.wait_for_function("window.__t&&__t.records().length>0&&document.getElementById('datasetBanner').textContent.includes('건물')", timeout=30000)
                got = pg.evaluate('()=>__t.records().map(r=>[r.name,r.floors,r.height])')
                R.add('이름에서 모델까지', got == [['101동', 15, 41.0], ['102동', 15, 41.0], ['103동', 14, 38.3], ['104동', 15, 41.0]], str(got))
                pg.wait_for_function("__t.scene.getObjectByName('LAND_NEAR')", timeout=30000)
                R.add('땅도 함께 만듦', len({r[0] for r in pg.evaluate('()=>__t.records().map(r=>[r.base_y])')}) > 1 and sum('/wmts/' in p for p in SEEN) > 20, '비탈을 따라 동 바닥 높이가 다르고, 항공 사진이 깔린다')
                text = pg.inner_text('#datasetBanner')
                R.add('다른 층수를 화면에 적음', '층수가 다른 동 2개' in text and '103동 (지도 12층, 대장 14층)' in text and '추정 모델' in text, text)
                pg.wait_for_selector('#facade:visible', timeout=10000)
                w = pg.evaluate("()=>{const r=__t.records()[0],w=r.walls[0];return {a:w.a,b:w.b,n:w.normal,h:w.y1,id:r.id}}")
                pg.evaluate("w=>{for(const f of [.1,.9])__t.select({point:new __t.THREE.Vector3(w.a[0]+(w.b[0]-w.a[0])*f,w.h/2,w.a[1]+(w.b[1]-w.a[1])*f),normal:new __t.THREE.Vector3(w.n[0],0,w.n[1]),buildingId:w.id,isBuilding:true,isSky:false})}", w)
                (sites / 'go').touch()
                pg.wait_for_function("document.getElementById('facade').textContent.includes('붙였습니다')", timeout=20000, polling=200)
                R.add('외벽이 준비되면 저절로 바뀜', len(pg.evaluate('()=>__t.plain()')) == 1 and pg.evaluate("()=>__t.scene.children.some(g=>g.children.some(c=>c.userData.buildingId))"), '새로고침 없이 바뀌고 단 조명은 그대로다')
                n = len(SEEN)
                pg.goto(base)
                pg.wait_for_selector('#finderList li')
                R.add('다음부터는 바로 열림', '가온하늘마루' in pg.inner_text('#finderList') and len(SEEN) == n, '만든 단지는 준비된 목록에 오르고 새 요청이 없다')
                for name, stage in (('빈터마을', '건물 윤곽'), ('길잃은마을', '위치')):
                    choose(name)
                    pg.wait_for_selector('#btnRetry:visible', timeout=20000)
                    info = pg.inner_text('#makingInfo')
                    R.add(f'멈춘 단계와 이유 · {stage}', f'‘{stage}’ 단계에서 멈췄습니다' in info and '\n' not in info.strip(), info)
                pg.click('#btnOther')
                R.add('다른 단지 찾기로 돌아감', pg.locator('#finderInput').is_visible(), '')
                b.close()
            R.add('화면 오류 0', not bad, str(bad[:2]))
        finally:
            srv.terminate()
            log = srv.communicate(timeout=10)[0]
        kept = log + ''.join(q.read_text(encoding='utf-8') for q in sites.rglob('*.json'))
        R.add('키가 기록과 결과에 없음', 'secret-' not in kept, f'기록 {len(log)}자')
    return R.finish()


if __name__ == '__main__':
    sys.exit(main())
