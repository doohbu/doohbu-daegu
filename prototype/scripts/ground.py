#!/usr/bin/env python3
"""단지 자료에 땅을 붙인다: 높낮이 (SRTM) 와 위에서 찍은 사진 (V-World 항공 정사사진). 표준 라이브러리만 쓴다.

앱 서버는 모델을 만든 뒤 add() 를 부른다. 이미 만든 단지에는 손으로 한 번 돌린다:
python3 scripts/ground.py --env-file <키 파일> <단지 폴더 (site.json 이 있는 곳)> …

- 높이는 약 30 m 간격 자료라 건물 높이가 섞여 있다. 둘레 130 m 의 낮은 쪽 (아래에서 25%) 을 고른 뒤 부드럽게 해서 쓴다. 계단 · 옹벽 · 지하 진입로는 나오지 않는다.
- 동 바닥이 모두 0 이면 땅 높이로 옮긴다. 이미 높이가 있는 자료는 그대로 두고 땅을 맞춘다.
- 사진은 받은 조각을 그대로 두고 화면에서 잇는다. 받은 자료로 만든 결과는 내부 전용이다.
"""
import argparse
import concurrent.futures
import json
import math
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect  # noqa: E402

STAGE = '땅'
NEAR, FAR, STEP, FADE = 110, 450, 20, 160                       # 가까운 사진의 여유, 먼 사진의 여유, 높이 격자, 가장자리에서 평지로 잇는 폭 (m)
MOST_TILES, FAR_ZOOM, DEM_ZOOM = 150, 16, 13


def tile_at(lon, lat, z):
    n = 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def tile_corner(x, y, z):
    n = 2 ** z
    return x / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))


def png_rgb(data):
    """8비트 RGB PNG → (너비, 높이, 줄마다 bytearray)"""
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('PNG 가 아니다')
    at, idat, w, h, n = 8, b'', 0, 0, 0
    while at < len(data):
        size, kind = struct.unpack('>I4s', data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        at += 12 + size
        if kind == b'IHDR':
            w, h, depth, color, _, _, lace = struct.unpack('>IIBBBBB', body)
            n = {2: 3, 6: 4}.get(color, 0)
            if depth != 8 or not n or lace:
                raise ValueError('읽지 않는 PNG 종류')
        elif kind == b'IDAT':
            idat += body
    raw, rows, last = zlib.decompress(idat), [], bytearray(w * n)
    for y in range(h):
        i = y * (w * n + 1)
        f, row = raw[i], bytearray(raw[i + 1:i + 1 + w * n])
        for k in range(len(row)):
            a, b, c = row[k - n] if k >= n else 0, last[k], last[k - n] if k >= n else 0
            if f == 1:
                row[k] = (row[k] + a) & 255
            elif f == 2:
                row[k] = (row[k] + b) & 255
            elif f == 3:
                row[k] = (row[k] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[k] = (row[k] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(row)
        last = row
    return w, h, n, rows


def heights(src, box, lonlat, step):
    """box (동·남 m) 를 step 간격으로 덮는 해발 고도. 줄 = 남북, 칸 = 동서."""
    pad, k = 260, 15                                            # 거르는 데 쓸 둘레, 표본 간격 (m)
    x0, z0 = box[0] - pad, box[1] - pad
    nx, nz = int((box[2] - box[0] + 2 * pad) / k) + 2, int((box[3] - box[1] + 2 * pad) / k) + 2
    at = [[tile_at(*lonlat(x0 + i * k, z0 + j * k), DEM_ZOOM) for i in range(nx)] for j in range(nz)]
    tiles = {(int(p[0]), int(p[1])) for row in at for p in row}
    if len(tiles) > 16:
        raise collect.Stop(STAGE, '단지가 너무 넓어 땅 높이를 받지 않았습니다.')
    pics = {t: png_rgb(src.fetch(f'{src.terrain}/{DEM_ZOOM}/{t[0]}/{t[1]}.png', STAGE, '높이 자료')) for t in sorted(tiles)}

    def sample(p):
        w, h, n, rows = pics[int(p[0]), int(p[1])]
        i, row = min(w - 1, int(p[0] % 1 * w)) * n, rows[min(h - 1, int(p[1] % 1 * h))]
        return row[i] * 256 + row[i + 1] + row[i + 2] / 256 - 32768
    raw = [[sample(p) for p in row] for row in at]
    r = 4                                                       # 9 × 9 칸 = 약 130 m
    low = [[0.0] * nx for _ in range(nz)]
    for j in range(nz):
        for i in range(nx):
            v = sorted(q for row in raw[max(0, j - r):j + r + 1] for q in row[max(0, i - r):i + r + 1])
            low[j][i] = v[len(v) // 4]
    g = [math.exp(-(d / 3) ** 2 / 2) for d in range(-8, 9)]     # σ = 45 m

    def blur(rows):
        out = []
        for row in rows:
            n = len(row)
            out.append([sum(w * row[min(n - 1, max(0, i + d - 8))] for d, w in enumerate(g)) / sum(g) for i in range(n)])
        return [list(c) for c in zip(*out)]
    soft = blur(blur(low))

    def value(x, z):
        u, v = (x - x0) / k, (z - z0) / k
        i, j = min(nx - 2, max(0, int(u))), min(nz - 2, max(0, int(v)))
        a, b = u - i, v - j
        return (soft[j][i] * (1 - a) + soft[j][i + 1] * a) * (1 - b) + (soft[j + 1][i] * (1 - a) + soft[j + 1][i + 1] * a) * b
    return [[value(box[0] + i * step, box[1] + j * step) for i in range(round((box[2] - box[0]) / step) + 1)] for j in range(round((box[3] - box[1]) / step) + 1)]


def photo(src, box, zoom, lonlat, to):
    """box 를 덮는 사진 조각 → (자료, {파일: 내용})"""
    a, b = tile_at(*lonlat(box[0], box[1]), zoom), tile_at(*lonlat(box[2], box[3]), zoom)
    x0, y0, nx, ny = int(a[0]), int(a[1]), int(b[0]) - int(a[0]) + 1, int(b[1]) - int(a[1]) + 1
    key = src.key('VWORLD_API_KEY')
    if not key:
        raise collect.Stop(STAGE, 'V-World 키가 없습니다.')
    names = [(f'{zoom}-{x}-{y}.jpg', f'{src.vworld}/wmts/1.0.0/{key}/Satellite/{zoom}/{y}/{x}.jpeg') for y in range(y0, y0 + ny) for x in range(x0, x0 + nx)]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda e: src.fetch(e[1], STAGE, '항공 사진'), names))
    corner = [*to(tile_corner(x0, y0, zoom)), *to(tile_corner(x0 + nx, y0 + ny, zoom))]
    return {'path': 'ground/', 'zoom': zoom, 'x': x0, 'y': y0, 'nx': nx, 'ny': ny, 'box': corner}, {n: d for (n, _), d in zip(names, got)}


def add(site, src):
    """site 에 ground 를 붙이고 {파일 이름: 내용} 을 돌려준다. 못 만들면 Stop 을 던지고 site 는 그대로다."""
    o = site['origin']
    to = collect.metres((o['lon'], o['lat']))
    kx, ky = to((o['lon'] + .001, o['lat']))[0] * 1000, -to((o['lon'], o['lat'] + .001))[1] * 1000
    lonlat = lambda x, z: (o['lon'] + x / kx, o['lat'] - z / ky)
    points = [p for b in site['buildings'] for p in b['outline']]
    low, high = [min(p[k] for p in points) for k in (0, 1)], [max(p[k] for p in points) for k in (0, 1)]
    core = [math.floor((low[k] - NEAR) / STEP) * STEP for k in (0, 1)] + [math.ceil((high[k] + NEAR) / STEP) * STEP for k in (0, 1)]
    wide = [core[0] - math.ceil(FAR / STEP) * STEP, core[1] - math.ceil(FAR / STEP) * STEP, core[2] + math.ceil(FAR / STEP) * STEP, core[3] + math.ceil(FAR / STEP) * STEP]

    alt = heights(src, wide, lonlat, STEP)

    def count(z):                                                # 한 변이 4096 화소를 넘으면 못 그리는 휴대폰이 있다
        a, b = tile_at(*lonlat(core[0], core[1]), z), tile_at(*lonlat(core[2], core[3]), z)
        nx, ny = int(b[0]) - int(a[0]) + 1, int(b[1]) - int(a[1]) + 1
        return nx * ny if max(nx, ny) <= 16 else MOST_TILES + 1
    zoom = next((z for z in (19, 18, 17) if count(z) <= MOST_TILES), 16)
    near, files = photo(src, core, zoom, lonlat, to)
    far, more = photo(src, wide, FAR_ZOOM, lonlat, to)

    def value(x, z):
        u, v = (x - wide[0]) / STEP, (z - wide[1]) / STEP
        i, j = min(len(alt[0]) - 2, max(0, int(u))), min(len(alt) - 2, max(0, int(v)))
        a, b = u - i, v - j
        return (alt[j][i] * (1 - a) + alt[j][i + 1] * a) * (1 - b) + (alt[j + 1][i] * (1 - a) + alt[j + 1][i + 1] * a) * b
    middle = lambda b: [sum(p[k] for p in b['outline']) / len(b['outline']) for k in (0, 1)]
    place = [value(*middle(b)) for b in site['buildings']]
    if any(b['base_y'] for b in site['buildings']):             # 바닥 높이가 이미 있는 자료: 땅을 동 바닥에 맞춘다
        zero = sorted(a - b['base_y'] for a, b in zip(place, site['buildings']))[len(place) // 2]
    else:
        zero = round(sum(place) / len(place), 1)
        for a, b in zip(place, site['buildings']):
            b['base_y'] = round(a - zero, 2)
            b['base_source'] = {'kind': 'estimated', 'method': 'SRTM 높이를 부드럽게 한 땅'}
        o['alt_m'] = zero
    edge = sorted(a - zero for row in (alt[0], alt[-1], [r[0] for r in alt], [r[-1] for r in alt]) for a in row)
    plain = round(edge[len(edge) // 2], 2)
    y = []
    for j, row in enumerate(alt):                               # 가장자리는 먼 평지와 이어지게 눕힌다
        for i, a in enumerate(row):
            t = min(1, min(i, j, len(row) - 1 - i, len(alt) - 1 - j) * STEP / FADE)
            t = t * t * (3 - 2 * t)
            y.append(round(plain + (a - zero - plain) * t, 2))
    hides = (site.get('ground') or {}).get('hides')
    site['ground'] = {**({'hides': hides} if hides else {}), 'core': core, 'wide': wide, 'step': STEP, 'nx': len(alt[0]), 'nz': len(alt), 'y': y, 'near': near, 'far': far}
    site['ground_y'] = round(min(*y, *(b['base_y'] for b in site['buildings'])) - .5, 2)       # 먼 평면은 어느 땅보다도 낮아야 가리지 않는다
    site['terrain_note'] = '땅은 항공 사진, 높낮이는 추정'
    if '항공 사진' not in site.get('attribution', ''):
        site['attribution'] = ' · '.join(filter(None, [site.get('attribution'), '항공 사진 V-World · 높이 SRTM']))
    return {**files, **more}


def write(folder, files):
    """땅 사진을 새 폴더에 다 쓴 뒤 바꿔 끼운다"""
    d = Path(folder) / 'ground'
    d.mkdir(exist_ok=True)
    for name, data in files.items():
        t = d / (name + '.new')
        t.write_bytes(data)
        t.replace(d / name)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('folders', type=Path, nargs='+')
    a.add_argument('--env-file', type=Path)
    a.add_argument('--hides', nargs='+', help='자료에 이미 있는 땅 모델 (scenery 의 노드 이름) 을 감춘다')
    o = a.parse_args()
    src, bad = collect.Sources(collect.read_env(o.env_file)), 0
    for d in o.folders:
        f = d / 'site.json'
        site = json.loads(f.read_text(encoding='utf-8'))
        if o.hides:
            site['ground'] = {'hides': o.hides}
        try:
            files = add(site, src)
        except collect.Stop as e:
            print(d.name, e.reason)
            bad = 1
            continue
        write(d, files)
        t = d / 'site.json.new'
        t.write_text(json.dumps(site, ensure_ascii=False), encoding='utf-8')
        t.replace(f)
        base = [b['base_y'] for b in site['buildings']]
        print(f"{d.name} 사진 {len(files)}장 ({sum(map(len, files.values())) / 1e6:.1f} MB, 배율 {site['ground']['near']['zoom']}), 동 바닥 {min(base):.1f}…{max(base):.1f} m")
    return bad


if __name__ == '__main__':
    sys.exit(main())
