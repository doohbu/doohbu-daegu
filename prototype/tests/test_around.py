"""단지 둘레의 3D: 뒤이어 만들어지는가, 단지를 가리지 않는가, 끄고 켤 수 있는가. 바깥에 요청하지 않는다."""
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import PROTO, SITE, Report

R = Report()
HOOK = ';window.__t={THREE,scene,camera,controls,renderer,pick,ready:()=>dataLoaded,around:()=>aroundGroup};'


def box_glb(x0, z0, x1, z1, h):
    """색만 있는 상자 하나. TEXCOORD_1 = 가운데 자리"""
    P, N, U, S, F = [], [], [], [], []
    c = [(x0, z0), (x0, z1), (x1, z1), (x1, z0)]
    for i in range(4):
        a, b = c[i], c[(i + 1) % 4]
        n = (-(b[1] - a[1]), 0, b[0] - a[0])
        k = len(P)
        P += [(a[0], 0, a[1]), (b[0], 0, b[1]), (b[0], h, b[1]), (a[0], h, a[1])]
        N += [tuple(v / (sum(q * q for q in n) ** .5) for v in n)] * 4
        U += [(0, 9), (9, 9), (9, 0), (0, 0)]
        F += [k, k + 1, k + 2, k, k + 2, k + 3]
    k = len(P)
    P += [(x, h, z) for x, z in c]
    N += [(0, 1, 0)] * 4
    U += [(0, 0)] * 4
    F += [k, k + 1, k + 2, k, k + 2, k + 3]
    S = [((x0 + x1) / 2, (z0 + z1) / 2)] * len(P)
    parts = [struct.pack(f'<{len(q) * len(q[0])}f', *(v for e in q for v in e)) for q in (P, N, U, S)] + [struct.pack(f'<{len(F)}I', *F)]
    views, at = [], 0
    for b in parts:
        views.append({'buffer': 0, 'byteOffset': at, 'byteLength': len(b)})
        at += len(b)
    acc = [{'bufferView': i, 'componentType': 5126, 'count': len(P), 'type': t} for i, t in enumerate(('VEC3', 'VEC3', 'VEC2', 'VEC2'))] + [{'bufferView': 4, 'componentType': 5125, 'count': len(F), 'type': 'SCALAR'}]
    acc[0].update(min=[x0, 0, z0], max=[x1, h, z1])
    g = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}], 'accessors': acc, 'bufferViews': views, 'buffers': [{'byteLength': at}],
         'materials': [{'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': [1, 0, 1, 1], 'metallicFactor': 0}}],
         'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2, 'TEXCOORD_1': 3}, 'indices': 4, 'material': 0}]}]}
    j = json.dumps(g).encode()
    j += b' ' * (-len(j) % 4)
    return struct.pack('<III', 0x46546c67, 2, 28 + len(j) + at) + struct.pack('<II', len(j), 0x4e4f534a) + j + struct.pack('<II', at, 0x4e4942) + b''.join(parts)


MAKE = '''import json, shutil, sys
d = sys.argv[1]; s = json.load(open(d + '/site.json')); assert s['buildings'][0].get('mesh'), '외벽보다 먼저 불렸다'
print(json.dumps({'text': '깊이를 합치는 중입니다.'}), flush=True)
shutil.copy(HERE + '/blocks.glb', d + '/blocks.glb'); shutil.copy(HERE + '/street.glb', d + '/street.glb')
s['around'] = [{'path': 'street.glb', 'kind': 'street'}, {'path': 'blocks.glb', 'kind': 'blocks'}, {'path': 'x', 'kind': '모르는 것'}]; json.dump(s, open(d + '/site.json', 'w'))
print(json.dumps({'state': 'ready', 'text': '둘레를 3D로 만들었습니다.'}), flush=True)
'''
WALL = '''import json, sys
d = sys.argv[1]; s = json.load(open(d + '/site.json')); s['buildings'][0]['mesh'] = {'path': 'a.glb', 'base_y': 0, 'height': s['buildings'][0]['height']}; json.dump(s, open(d + '/site.json', 'w'))
print(json.dumps({'state': 'ready', 'text': '외벽 사진을 붙였습니다.'}), flush=True)
'''
PINK = '''([p,t])=>{const {camera,controls,renderer,scene}=__t;controls.enableDamping=false;camera.position.set(...p);controls.target.set(...t);controls.update();renderer.render(scene,camera);
const g=renderer.getContext(),w=g.drawingBufferWidth,h=g.drawingBufferHeight,d=new Uint8Array(w*h*4);g.readPixels(0,0,w,h,g.RGBA,g.UNSIGNED_BYTE,d);let n=0;for(let i=0;i<d.length;i+=4)if(d[i]>d[i+1]*2+12&&d[i+2]>d[i+1]*2+12)n++;return n/(w*h);}'''

HIDDEN = '''([p,t,q])=>{const {camera,controls,renderer,scene,THREE}=__t;controls.enableDamping=false;camera.position.set(...p);controls.target.set(...t);controls.update();camera.updateMatrixWorld();renderer.render(scene,camera);
const g=renderer.getContext(),w=g.drawingBufferWidth,h=g.drawingBufferHeight,d=new Uint8Array(4);let n=0,all=0;for(const a of q){const v=new THREE.Vector3(...a).project(camera);if(Math.abs(v.x)>1||Math.abs(v.y)>1)continue;all++;g.readPixels((v.x+1)/2*w|0,(v.y+1)/2*h|0,1,1,g.RGBA,g.UNSIGNED_BYTE,d);n+=d[0]>d[1]*2+12&&d[2]>d[1]*2+12;}return n/all;}'''


def main():
    with tempfile.TemporaryDirectory() as tmp:
        t, code = Path(tmp), 'A10000001'
        d = t / 'auto' / code
        d.mkdir(parents=True)
        site = json.loads((SITE / 'data/example/site.json').read_text(encoding='utf-8'))
        for b in site['buildings']:
            b.pop('mesh', None)
        (d / 'site.json').write_text(json.dumps(site, ensure_ascii=False), encoding='utf-8')
        (d / 'meta.json').write_text(json.dumps({'id': code, 'kapt': code, 'name': '시험', 'site': f'{code}/site.json'}), encoding='utf-8')
        shutil.copy(SITE / 'data/example/a.glb', d / 'a.glb')
        P = [p for b in site['buildings'] for p in b['outline']]
        x0, x1, z0, z1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        (t / 'blocks.glb').write_bytes(box_glb(cx - 45, z0 - 90, cx + 45, z0 - 60, 110))      # 단지 북쪽에 단지를 가리는 높은 건물
        (t / 'street.glb').write_bytes(box_glb(x0 - 3, z1 + 2, x1 + 3, z1 + 4, 12))            # 단지 남쪽 벽 앞의 나무 대신
        (t / 'index.json').write_text(json.dumps({'format': 'light-index', 'version': 1, 'rows': [[code, '시험', '가상', 3]]}), encoding='utf-8')
        (t / 'around.py').write_text(f'HERE = {tmp!r}\n' + MAKE, encoding='utf-8')
        (t / 'wall.py').write_text(WALL, encoding='utf-8')
        srv = subprocess.Popen([sys.executable, '-B', str(PROTO / 'scripts/app_server.py'), '--sites-dir', tmp, '--port', '0', '--facade-cmd', f'{sys.executable} {t}/wall.py', '--around-cmd', f'{sys.executable} {t}/around.py'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            base, bad = srv.stdout.readline().strip(), []
            with sync_playwright() as p:
                b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
                pg = b.new_page(viewport={'width': 900, 'height': 620})
                pg.on('pageerror', lambda e: bad.append(str(e)[:200]))
                pg.on('console', lambda m: bad.append(m.text[:300]) if m.type == 'error' else None)
                pg.route('**/js/app.js', lambda r: r.fulfill(body=(SITE / 'js/app.js').read_text(encoding='utf-8') + HOOK, content_type='text/javascript'))
                url = f'{base}?site=sites/auto/{code}/site.json'
                pg.goto(url)
                pg.wait_for_function("window.__t&&__t.around().children.length===2", timeout=40000)
                R.add('외벽 다음에 저절로 들어옴', pg.locator('#btnAround').is_visible() and '둘레를 3D로' in pg.inner_text('#facade'), '새로고침 없이 나타나고, 모르는 종류는 뺀다')
                pg.goto(url)
                pg.wait_for_function("window.__t&&__t.around().children.length===2", timeout=40000)
                R.add('다시 열면 바로 보임', pg.locator('#facade').is_hidden() or '불러오는' in pg.inner_text('#facade'), '')
                pg.click('#btnDay')
                target = [cx, 5, cz]
                spots = [[(w[0] + v[0]) / 2, h, (w[1] + v[1]) / 2] for q in site['buildings'] for w, v in zip(q['outline'], q['outline'][1:] + q['outline'][:1]) for h in (2, q['height'] * .6)]
                hidden = lambda y: pg.evaluate(HIDDEN, [[cx, y, z0 - 230], target, spots])
                high, street = hidden(120), hidden(3)
                R.add('높은 곳에서는 단지를 가리지 않음', high == 0 and street > .5, f'가려진 단지 벽의 점: 높은 곳 {high:.0%}, 길 높이 {street:.0%}')
                far = pg.evaluate(PINK, [[cx, 120, z1 + 160], [cx, 40, z0 - 75]])
                R.add('단지 뒤의 건물은 낮추지 않음', far > .02, f'{far:.1%}')
                pg.evaluate(PINK, [[cx, 6, z1 + 60], [cx, 6, cz]])
                r = pg.evaluate("()=>{const c=document.querySelector('#viewport canvas').getBoundingClientRect(),h=__t.pick({clientX:c.left+c.width/2,clientY:c.top+c.height/2});return h&&h.object===undefined?[h.isBuilding,h.point.z]:null}")
                R.add('누를 때 가리지 않음', r is not None and r[1] < z1 + 1.9, f'앞의 나무를 지나 {r}')
                pg.click('#btnAround')
                off = pg.evaluate(PINK, [[cx, 3, z0 - 230], target])
                R.add('둘레 끄고 켜기', off == 0 and pg.get_attribute('#btnAround', 'aria-pressed') == 'false', f'끈 뒤 {off:.1%}')
                pg.click('#btnAround')
                pg.click('#btnNight')
                pg.wait_for_timeout(300)
                b.close()
            R.add('화면 오류 0', not bad, str(bad[:2]))
        finally:
            srv.terminate()
            srv.communicate(timeout=10)
    return R.finish()


if __name__ == '__main__':
    sys.exit(main())
