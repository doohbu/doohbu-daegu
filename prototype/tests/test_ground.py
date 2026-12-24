"""땅 시험. 가짜 지형 (동쪽으로 오르는 비탈) 과 가짜 항공 사진 (지붕이 옆으로 누워 찍힌 건물) 으로 만든다. 밖으로 나가는 요청이 없다.

python tests/test_ground.py [--shots 폴더]
"""
import argparse
import json
import re
import struct
import sys
import tempfile
import zlib
from pathlib import Path

from harness import Report, app, direct_hit, look, picture
from test_night import READ, light

import collect
import ground

ORIGIN, SLOPE, LEAN = (127.0, 36.0), .05, (.2, -.25)              # 동쪽 1 m 에 5 cm 오름. 지붕은 높이 1 m 에 동 0.2 · 북 0.25 m 밀려 찍힘
BOXES = {'101': (-70, -20, -20, -6), '102': (0, -20, 50, -6), '103': (0, 40, 50, 54), '104': (-70, 40, -20, 54)}
TALL = 40.5


def png(w, rows):
    chunk = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, len(rows), 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b''.join(b'\0' + r for r in rows), 1)) + chunk(b'IEND', b'')


class Fake(collect.Sources):
    fail = ''

    def fetch(self, url, stage, who):
        if self.fail and self.fail in url:
            raise collect.Stop(stage, f'{who} 제공처가 요청을 받지 않았습니다 (HTTP 500).')
        to = collect.metres(ORIGIN)
        m = re.search(r'Satellite/(\d+)/(\d+)/(\d+)\.jpeg$', url)
        if m:
            z, y, x = map(int, m.groups())
            (x0, z0), (x1, z1) = to(ground.tile_corner(x, y, z)), to(ground.tile_corner(x + 1, y + 1, z))
            k, rows = 256 / (x1 - x0), [bytearray(b'\x60\x64\x60' * 256) for _ in range(256)]
            for a, b, c, d in BOXES.values():
                for (dx, dz), color in (((0, 0), b'\x30\x30\x34'), ((LEAN[0] * TALL, LEAN[1] * TALL), b'\xf0\xf0\xf0')):
                    i, j, p, q = [max(0, min(256, round(v))) for v in ((a + dx - x0) * k, (b + dz - z0) * k, (c + dx - x0) * k, (d + dz - z0) * k)]
                    for r in rows[j:q]:
                        r[i * 3:p * 3] = color * max(0, p - i)
            return png(256, rows)
        z, x, y = map(int, re.search(r'/(\d+)/(\d+)/(\d+)\.png$', url).groups())
        row = bytearray()
        for i in range(256):
            h = 50 + to(ground.tile_corner(x + (i + .5) / 256, y, z))[0] * SLOPE + 32768
            row += bytes((int(h) // 256, int(h) % 256, int(h % 1 * 256)))
        return png(256, [row] * 256)


def site():
    b = [{'id': k, 'name': f'{k}동', 'base_y': 0, 'height': TALL, 'floors': 15, 'outline': [[p[0], p[1]], [p[2], p[1]], [p[2], p[3]], [p[0], p[3]]]} for k, p in BOXES.items()]
    return {'format': 'light-site', 'version': 1, 'id': 'fake', 'name': '가짜 비탈 단지', 'kind': 'estimated', 'attribution': '시험', 'ground_y': -.05,
            'origin': {'lon': ORIGIN[0], 'lat': ORIGIN[1], 'alt_m': None}, 'scenery': [], 'roads': [], 'buildings': b}


DOWN = """pts=>{const g=__t.scene.getObjectByName('LAND_NEAR').parent;g.updateMatrixWorld(true);const r=new __t.THREE.Raycaster();
  return pts.map(([x,z])=>{r.set(new __t.THREE.Vector3(x,500,z),new __t.THREE.Vector3(0,-1,0));return r.intersectObject(g,true)[0]?.point.y??null;});}"""
SHADE = """pts=>{const m=__t.scene.getObjectByName('LAND_NEAR').material,c=m.map.image,b=pts.box,g=c.getContext('2d');
  return pts.at.map(([x,z])=>[...g.getImageData(Math.round((x-b[0])/(b[2]-b[0])*c.width),Math.round((z-b[1])/(b[3]-b[1])*c.height),1,1).data].slice(0,3));}"""


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--shots')
    o = a.parse_args()
    R, src = Report(), Fake({'VWORLD_API_KEY': 'secret-map-0002'})
    for part in ('Satellite', 'terrarium'):
        src.fail, s = part, site()
        try:
            ground.add(s, src)
            stopped = ''
        except collect.Stop as e:
            stopped = e.reason
        R.add(f'못 받으면 자료를 건드리지 않음 · {part}', stopped and s == site() and 'secret' not in stopped, stopped)
    src.fail, s = '', site()
    files = ground.add(s, src)
    base = {b['id']: b['base_y'] for b in s['buildings']}
    R.add('동 바닥이 비탈을 따름', abs(base['102'] - base['101'] - 70 * SLOPE) < .3 and abs(base['101'] - base['104']) < .1, str(base))
    R.add('키가 결과에 없음', 'secret' not in json.dumps(s), '')
    with tempfile.TemporaryDirectory() as tmp:
        ground.write(tmp, files)
        (Path(tmp) / 'site.json').write_text(json.dumps(s, ensure_ascii=False), encoding='utf-8')
        q, mounts = '?site=sites/x/site.json', {'sites/x': tmp}
        with app(q, mounts, frozen=True) as (pg, log):
            pg.wait_for_function("__t.scene.getObjectByName('LAND_NEAR')", timeout=60000, polling=100)
            foot = [(k, [(p[0] + p[2]) / 2, z]) for k, p in BOXES.items() for z in (p[1] - 1, p[3] + 1)]
            gap = [y - base[k] for (k, _), y in zip(foot, pg.evaluate(DOWN, [p for _, p in foot]))]
            R.add('동 둘레의 땅이 바닥 높이와 맞음', max(map(abs, gap)) < .25, f'{min(gap):.2f}…{max(gap):.2f} m')
            far = pg.evaluate(DOWN, [[-150, 10], [150, 10]])
            R.add('떨어진 땅은 비탈 그대로', abs(far[1] - far[0] - 300 * SLOPE) < 1.5, f'300 m 에 {far[1] - far[0]:.1f} m')
            roof = [[(p[0] + p[2]) / 2 + LEAN[0] * TALL, (p[1] + p[3]) / 2 + LEAN[1] * TALL] for p in BOXES.values()]
            at = roof + [[p[0] - 25 if p[0] < 0 else p[2] + 25, p[1]] for p in BOXES.values()]
            shade = pg.evaluate(SHADE, {'box': s['ground']['near']['box'], 'at': at})
            R.add('누워 찍힌 지붕을 지움', all(light(c) < 125 for c in shade[:4]) and all(abs(light(c) - 99) < 4 for c in shade[4:]), f'지붕 자리 밝기 {[round(light(c)) for c in shade[:4]]} (사진 240, 둘레 99)')
            look(pg, [25, base['103'] + 25, 110], [25, base['103'], 56])
            spot = [[25, base['103'] + .02, 56.5]]
            dark = light(pg.evaluate(READ, spot)[0])
            direct_hit(pg, '103', [10, base['103'] + 2, 54], [40, base['103'] + 2, 54], [0, 0, 1])
            lit = light(pg.evaluate(READ, spot)[0])
            R.add('벽에 단 조명이 땅도 비춤', lit > dark * 1.5, f'땅 밝기 {dark:.0f} → {lit:.0f}')
            look(pg, [140, -30, 0], [0, 10, 0])
            pg.evaluate('window.__frame(performance.now())')
            R.add('카메라가 땅속으로 들어가지 않음', pg.evaluate('()=>__t.camera.position.y') > pg.evaluate(DOWN, [[140, 0]])[0] + 1, '')
            if o.shots:
                look(pg, [150, 110, 190], [0, 5, 10])
                picture(pg, f'{o.shots}/땅.png')
            bad = [m for m in log['console'] if 'GPU stall' not in m[1] and 'GL Driver' not in m[1]]
            R.add('오류 없음', not log['errors'] and not bad, str((log['errors'] + bad)[:3]))
        next((Path(tmp) / 'ground').glob('16-*')).unlink()
        with app(q, mounts, frozen=True) as (pg, log):
            pg.wait_for_function("document.getElementById('datasetBanner').textContent.includes('읽지 못해')", timeout=60000, polling=100)
            R.add('땅 사진이 빠져도 건물은 열림', len(pg.evaluate('()=>__t.records()')) == 4 and not log['errors'], pg.inner_text('#datasetBanner'))
    return R.finish()


if __name__ == '__main__':
    sys.exit(main())
