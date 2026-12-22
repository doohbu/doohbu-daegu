#!/usr/bin/env python3
"""건물 자료 형식의 예제 (site/data/example/) 를 만든다. 세 채 모두 가상 건물이다.

A동: 튀어나온 계단실이 있는 ㄷ자 윤곽과 보이는 모델 (GLB). 모델을 만든 높이 (30 m) 와 자료의 높이 (28.2 m) 가 일부러 다르다.
B동: 모델 없이 윤곽만. 바닥이 4.5 m 높다.
C동: 벽 목록을 생략한 가장 짧은 꼴.
"""
import json
import math
import struct
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'site/data/example'


def turned(points, deg, cx, cz):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[round(cx + x * c - z * s, 3), round(cz + x * s + z * c, 3)] for x, z in points]


def normal(a, b):
    L = math.dist(a, b)
    return [round(-(b[1] - a[1]) / L, 6), round((b[0] - a[0]) / L, 6)]


def box_model(outline, height, floors, path):
    """벽 + 지붕 + 층마다 창 띠 (벽에서 3 cm 앞)."""
    parts = {0: ([], []), 1: ([], [])}

    def quad(mat, a, b, y0, y1, n, off):
        pos, nor = parts[mat]
        p = [(a[0] + n[0] * off, y0, a[1] + n[1] * off), (b[0] + n[0] * off, y0, b[1] + n[1] * off),
             (b[0] + n[0] * off, y1, b[1] + n[1] * off), (a[0] + n[0] * off, y1, a[1] + n[1] * off)]
        for i in (0, 1, 2, 0, 2, 3):
            pos.append(p[i])
            nor.append((n[0], 0, n[1]))

    for i, a in enumerate(outline):
        b = outline[(i + 1) % len(outline)]
        n, L = normal(a, b), math.dist(a, b)
        quad(0, a, b, 0, height, n, 0)
        if L > 6:
            at = lambda f: (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            for k in range(floors):
                y = height / floors * k
                quad(1, at(1 / L), at(1 - 1 / L), y + 1, y + 2.3, n, .03)
    # 지붕: 이 윤곽은 앞 몸통과 계단실의 두 네모로 나뉜다
    pos, nor = parts[0]
    for q in ((0, 1, 2, 7), (3, 4, 5, 6)):
        for i in (0, 1, 2, 0, 2, 3):
            pos.append((outline[q[i]][0], height, outline[q[i]][1]))
            nor.append((0, 1, 0))
    blob, views, acc, prims = b'', [], [], []
    for mat, (p, nn) in parts.items():
        at = {}
        for name, rows in (('POSITION', p), ('NORMAL', nn)):
            data = b''.join(struct.pack('<3f', *r) for r in rows)
            views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(data)})
            acc.append({'bufferView': len(views) - 1, 'componentType': 5126, 'count': len(rows), 'type': 'VEC3',
                        **({'min': [min(c) for c in zip(*rows)], 'max': [max(c) for c in zip(*rows)]} if name == 'POSITION' else {})})
            blob += data
            at[name] = len(acc) - 1
        prims.append({'attributes': at, 'material': mat})
    pbr = lambda c, r: {'baseColorFactor': c, 'metallicFactor': 0, 'roughnessFactor': r}
    g = {'asset': {'version': '2.0', 'generator': 'build_example.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'A'}],
         'meshes': [{'primitives': prims}], 'bufferViews': views, 'accessors': acc, 'buffers': [{'byteLength': len(blob)}],
         'materials': [{'name': 'wall', 'doubleSided': True, 'pbrMetallicRoughness': pbr([.72, .7, .66, 1], .9)},
                       {'name': 'window', 'doubleSided': True, 'pbrMetallicRoughness': pbr([.05, .07, .1, 1], .2)}]}
    j = json.dumps(g, separators=(',', ':')).encode()
    j += b' ' * (-len(j) % 4)
    path.write_bytes(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(blob)) + struct.pack('<II', len(j), 0x4E4F534A) + j
                     + struct.pack('<II', len(blob), 0x004E4942) + blob)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # 위에서 보아 반시계 (남쪽 벽을 왼쪽에서 오른쪽으로). 북쪽으로 계단실이 3 m 튀어나온다.
    A = turned([[-20, 6], [20, 6], [20, -6], [4, -6], [4, -9], [-4, -9], [-4, -6], [-20, -6]], 12, -30, 0)
    B = turned([[-15, 5], [15, 5], [15, -5], [-15, -5]], -20, 30, 5)
    C = [[-8, 48], [8, 48], [8, 36], [-8, 36]]
    h, floors, base = 28.2, 10, .5
    box_model(A, 30.0, floors, OUT / 'a.glb')
    walls = lambda name, o, y0, y1: [{'id': f'{name}-w{i:02d}', 'a': a, 'b': o[(i + 1) % len(o)], 'normal': normal(a, o[(i + 1) % len(o)]),
                                      'y0': y0, 'y1': y1, 'source': 'outline'} for i, a in enumerate(o)]
    site = {
        'format': 'light-site', 'version': 1, 'id': 'example', 'name': '예제 단지', 'kind': 'demo', 'source': 'build_example.py (가상 건물)',
        'attribution': '가상 건물 예제', 'origin': {'lon': 128.6, 'lat': 35.87, 'alt_m': 40.0}, 'ground_y': 0, 'terrain_note': '지형은 평면',
        'buildings': [
            {'id': 'A', 'name': 'A동', 'source_ids': {'example': 'A-0001'}, 'use': 'apartments', 'base_y': base, 'height': h, 'roof_height': h,
             'height_source': {'kind': 'demo', 'method': '예제 값'}, 'floors': floors, 'floor_lines': [round(h / floors * i, 3) for i in range(floors + 1)],
             'floor_lines_source': {'kind': 'demo'}, 'outline': A, 'walls': walls('A', A, base, base + h),
             'mesh': {'path': 'a.glb', 'base_y': 0, 'height': 30.0}},
            {'id': 'B', 'name': 'B동', 'use': 'office', 'caution': '동쪽 끝은 실제로 한 층 낮다 (예제)', 'base_y': 4.5, 'height': 18, 'roof_height': 17, 'height_source': {'kind': 'demo', 'method': '예제 값'},
             'floors': 5, 'outline': B, 'walls': walls('B', B, 4.5, 22.5)},
            {'id': 'C', 'base_y': 0, 'height': 9, 'height_source': {'kind': 'unknown'}, 'outline': C}],
        'roads': [{'type': 'residential', 'points': [[-90, -28], [90, -28]]}]}
    (OUT / 'site.json').write_text(json.dumps(site, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('예제를 만들었다:', OUT)


if __name__ == '__main__':
    main()
