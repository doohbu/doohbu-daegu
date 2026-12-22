#!/usr/bin/env python3
"""apt3d 복원 결과 (동별 GLB · scene.json · 윤곽) → 시뮬레이터 건물 자료 (docs/site-format.md).

python3 scripts/export_apt3d.py --model <v6 폴더> --outlines <윤곽 json> --out <내보낼 폴더> [--heights <높이 표 csv> [--heights-kind measured]]

- 표준 라이브러리만 쓴다. 입력 파일은 읽기만 한다.
- 동마다 GLB 에 되풀이해 든 그림을 textures/ 로 한 번만 뺀다.
- 벽 면은 GLB 가 아니라 윤곽의 변이다. 변을 고르는 규칙은 모델을 만들 때와 같다 (simplify_ring).
- 높이는 --heights 표에 있는 동만 그 값으로 바꾸고, 없는 동은 모델을 만든 규칙값으로 둔다.
- 표의 높이는 '추정' 으로 적는다. 검증을 통과한 표일 때만 --heights-kind measured 로 '실측' 이라 적는다.
- 결과에는 거리뷰 · V-World 에서 온 값이 들 수 있다. 저장소 안으로는 내보내지 않는다.
"""
import argparse
import csv
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
JSON_CHUNK, BIN_CHUNK = 0x4E4F534A, 0x004E4942
SCENERY = ('ground', 'member_', 'wall_')                       # model.glb 에서 배경으로 가져올 것: 단지 땅 · 상가 · 옹벽


def read_glb(path):
    b = path.read_bytes()
    magic, version, _ = struct.unpack_from('<III', b)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f'GLB 2.0 이 아니다: {path}')
    n, kind = struct.unpack_from('<II', b, 12)
    if kind != JSON_CHUNK:
        raise ValueError(f'첫 덩이가 JSON 이 아니다: {path}')
    return json.loads(b[20:20 + n]), b[28 + n:]


def write_glb(path, g, blob):
    j = json.dumps(g, ensure_ascii=False, separators=(',', ':')).encode()
    j += b' ' * (-len(j) % 4)
    blob += b'\0' * (-len(blob) % 4)
    path.write_bytes(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(blob))
                     + struct.pack('<II', len(j), JSON_CHUNK) + j + struct.pack('<II', len(blob), BIN_CHUNK) + blob)


def slim_glb(src, dst, textures, keep=None):
    """쓰는 메시만 남기고 그림을 textures 폴더로 뺀다. 돌려주는 값은 그림 파일 이름들."""
    g, blob = read_glb(src)
    nodes = [n for n in g['nodes'] if 'mesh' in n and (keep is None or n['name'].startswith(keep))]
    if not nodes:
        raise ValueError(f'{src} 에 가져올 메시가 없다')
    out, views, access, mats, texs, imgs, names = bytearray(), [], {}, {}, {}, {}, set()
    new = {'asset': {'version': '2.0', 'generator': 'export_apt3d.py'}, 'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}],
           'nodes': [], 'meshes': [], 'materials': [], 'textures': [], 'images': [], 'accessors': [], 'samplers': g.get('samplers', [])}

    def view(i):
        v = g['bufferViews'][i]
        return blob[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']], v

    def accessor(i):
        if i not in access:
            a = dict(g['accessors'][i])
            data, v = view(a['bufferView'])
            out.extend(b'\0' * (-len(out) % 4))
            views.append({'buffer': 0, 'byteOffset': len(out), 'byteLength': len(data), **({'byteStride': v['byteStride']} if 'byteStride' in v else {})})
            out.extend(data)
            a['bufferView'] = len(views) - 1
            access[i] = len(new['accessors'])
            new['accessors'].append(a)
        return access[i]

    def texture(ref):
        t = g['textures'][ref['index']]
        if t['source'] not in imgs:
            im = g['images'][t['source']]
            data, _ = view(im['bufferView'])
            name = hashlib.sha1(data).hexdigest()[:16] + {'image/png': '.png', 'image/jpeg': '.jpg'}[im['mimeType']]
            if not (textures / name).exists():
                (textures / name).write_bytes(data)
            names.add(name)
            imgs[t['source']] = len(new['images'])
            new['images'].append({'uri': '../textures/' + name, 'name': im.get('name', '')})
        if ref['index'] not in texs:
            texs[ref['index']] = len(new['textures'])
            new['textures'].append({**t, 'source': imgs[t['source']]})
        return {**ref, 'index': texs[ref['index']]}

    def material(i):
        if i not in mats:
            m = json.loads(json.dumps(g['materials'][i]))
            for holder, keys in ((m, ('normalTexture', 'emissiveTexture', 'occlusionTexture')),
                                 (m.get('pbrMetallicRoughness', {}), ('baseColorTexture', 'metallicRoughnessTexture'))):
                for k in keys:
                    if k in holder:
                        holder[k] = texture(holder[k])
            mats[i] = len(new['materials'])
            new['materials'].append(m)
        return mats[i]

    for n in nodes:
        prims = [{**p, 'attributes': {k: accessor(v) for k, v in p['attributes'].items() if k in ('POSITION', 'NORMAL', 'TEXCOORD_0')},
                  'indices': accessor(p['indices']), 'material': material(p['material'])} for p in g['meshes'][n['mesh']]['primitives']]
        new['nodes'].append({**{k: v for k, v in n.items() if k != 'children'}, 'mesh': len(new['meshes'])})
        new['meshes'].append({'primitives': prims})
    new['bufferViews'], new['buffers'] = views, [{'byteLength': len(out)}]
    write_glb(dst, new, bytes(out))
    return names


def area(p):
    return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) / 2


def simplify_ring(points, min_edge=.5, collinear_deg=5.):
    """짧은 변과 거의 곧은 꼭짓점을 지운다 (반시계). 모델을 만든 apt3d mesh.simplify_ring 과 같은 규칙이다."""
    p = [tuple(map(float, q[:2])) for q in points]
    if math.dist(p[0], p[-1]) < 1e-6:
        p.pop()
    if area(p) < 0:
        p.reverse()
    changed = True
    while changed and len(p) > 3:
        changed = False
        for i in range(len(p)):
            a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]
            ab, bc = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
            la, lb = math.hypot(*ab), math.hypot(*bc)
            turn = abs(math.degrees(math.atan2(ab[0] * bc[1] - ab[1] * bc[0], ab[0] * bc[0] + ab[1] * bc[1]))) if min(la, lb) > 1e-9 else 0
            if la < min_edge or turn < collinear_deg:
                del p[i]
                changed = True
                break
    return p


def read_heights(path):
    """높이 표: dong, height_m (동 앞 땅 → 난간 위 끝), 있으면 floor_h_m · method. 빈 높이는 못 잰 동으로 본다."""
    out = {}
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = csv.DictReader(f)
        if not {'dong', 'height_m'} <= set(rows.fieldnames or []):
            raise ValueError(f'{path} 에 dong · height_m 열이 없다 (있는 열: {rows.fieldnames})')
        num = lambda r, k: float(r[k]) if (r.get(k) or '').strip() else None
        for r in rows:
            h = num(r, 'height_m')
            if h is None:
                continue
            if not 3 < h < 300:
                raise ValueError(f"{r['dong']} 의 높이 {h} m 가 이상하다")
            out[r['dong'].strip().removesuffix('동')] = {'height': h, 'floor_h': num(r, 'floor_h_m'), 'method': (r.get('method') or '').strip()}
    return out


def read_notes(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = csv.DictReader(f)
        if not {'dong', '비고'} <= set(rows.fieldnames or []):
            raise ValueError(f'{path} 에 dong · 비고 열이 없다 (있는 열: {rows.fieldnames})')
        return {r['dong'].strip().removesuffix('동'): r['비고'].strip() for r in rows if (r['비고'] or '').strip()}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--model', type=Path, required=True, help='buildings/*.glb · model.glb · scene.json 이 있는 폴더')
    a.add_argument('--outlines', type=Path, required=True, help="{'towers': {'101': {'rings': [[[동, 북], …]], 'used': …}}}")
    a.add_argument('--attributes', type=Path, help='동별 식별자를 가져올 GeoJSON (buld_dong_nm · gis_idntfc_no · pnu)')
    a.add_argument('--complex', help='--attributes 에서 이 단지 이름 (buld_nm) 만 본다')
    a.add_argument('--heights', type=Path, help='높이 표 csv')
    a.add_argument('--heights-kind', choices=('estimated', 'measured'), default='estimated', help='표의 높이를 무엇으로 적을지 (기본 추정)')
    a.add_argument('--notes', type=Path, help='모델이 실제와 다른 곳을 적은 csv (dong · 비고 열). 높이는 바꾸지 않는다')
    a.add_argument('--out', type=Path, required=True)
    a.add_argument('--id', default='site')
    a.add_argument('--name', default='복원 단지')
    a.add_argument('--datum', type=float, help='y = 0 의 해발 고도 (m)')
    a.add_argument('--ground-h', type=float, default=3.3, help='모델의 1층 높이 (규칙값)')
    a.add_argument('--floor-h', type=float, default=2.85, help='모델의 층고 (규칙값)')
    a.add_argument('--parapet', type=float, default=1.2, help='모델의 옥상 난간 높이 (규칙값)')
    o = a.parse_args()
    out = o.out.resolve()
    if out.is_relative_to(REPO):
        sys.exit('저장소 안으로는 내보내지 않는다. 저장소 밖의 폴더를 고른다.')
    info = json.loads((o.model / 'scene.json').read_text(encoding='utf-8'))['info']
    towers = json.loads(o.outlines.read_text(encoding='utf-8'))['towers']
    heights = read_heights(o.heights) if o.heights else {}
    notes = read_notes(o.notes) if o.notes else {}
    props = {}
    if o.attributes:
        for f in json.loads(o.attributes.read_text(encoding='utf-8'))['features']:
            p = f['properties']
            if p.get('buld_dong_nm') and o.complex in (None, p.get('buld_nm')):
                props[p['buld_dong_nm'].removesuffix('동')] = p
    unknown = (set(heights) | set(notes)) - {t['name'] for t in info['towers']}
    if unknown:
        sys.exit(f'표의 동을 모델에서 찾지 못했다: {sorted(unknown)}')
    (out / 'buildings').mkdir(parents=True, exist_ok=True)
    (out / 'textures').mkdir(exist_ok=True)
    buildings, used = [], set()
    for t in info['towers']:
        name, base, model_h = t['name'], t['base_z'], t['height_m']
        ring = simplify_ring(towers[name]['rings'][0])
        if len(ring) != len(t['kinds']):
            sys.exit(f"{name}동: 윤곽의 변 {len(ring)}개가 모델의 변 {len(t['kinds'])}개와 다르다. 모델을 만든 윤곽인지 확인한다.")
        rule = o.ground_h + (t['floors'] - 1) * o.floor_h + o.parapet
        if abs(rule - model_h) > .01:
            sys.exit(f'{name}동: 규칙값 {rule:.2f} m 가 모델 높이 {model_h} m 와 다르다. --ground-h · --floor-h · --parapet 을 확인한다.')
        m = heights.get(name)
        h, k = (m['height'], m['height'] / model_h) if m else (model_h, 1)
        # 보이는 모델은 세로로 k 배 된다. 층 선 · 지붕 면도 같은 비율로 두어 모델과 맞춘다.
        lines = [0] + [round((o.ground_h + i * o.floor_h) * k, 3) for i in range(t['floors'])]
        outline = [[round(x, 3), round(-y, 3)] for x, y in ring]
        walls = []
        for i, p in enumerate(outline):
            q = outline[(i + 1) % len(outline)]
            L = math.dist(p, q)
            walls.append({'id': f'{name}-w{i:02d}', 'a': p, 'b': q, 'normal': [round(-(q[1] - p[1]) / L, 6), round((q[0] - p[0]) / L, 6)],
                          'y0': base, 'y1': round(base + h, 3), 'kind': t['kinds'][i], 'source': 'outline'})
        used |= slim_glb(o.model / 'buildings' / f'{name}.glb', out / 'buildings' / f'{name}.glb', out / 'textures')
        p = props.get(name, {})
        src = {'kind': o.heights_kind, 'method': m['method'] or f'높이 표 {o.heights.name}'} if m else \
            {'kind': 'rule', 'method': f"1층 {o.ground_h} + {t['floors'] - 1} × {o.floor_h} + 난간 {o.parapet} m (잰 값이 아님)"}
        floor = {'floor_h': m['floor_h'], 'floor_h_source': {'kind': o.heights_kind, 'method': src['method']}} if m and m['floor_h'] else {}
        buildings.append({
            'id': name, 'name': t['dong'],
            'source_ids': {k2: v for k2, v in (('gis_idntfc_no', p.get('gis_idntfc_no')), ('pnu', p.get('pnu')), ('dong', t['dong'])) if v},
            'use': 'apartments', 'base_y': base, 'base_source': {'kind': 'estimated', 'method': '모델의 지형 (SRTM) 에서 만든 동 바닥'},
            'height': round(h, 3), 'roof_height': lines[-1], 'height_source': src, 'floors': t['floors'],
            'floors_source': {'kind': 'register', 'method': '건축물대장 · V-World 층수'}, 'floor_lines': lines,
            'floor_lines_source': {'kind': 'rule', 'method': '모델의 층고를 높이에 맞춰 늘이거나 줄인 값'},
            **floor, **({'caution': f'{notes[name]}. 모델에는 없으니 그 부분의 조명 길이는 쓰지 않는다'} if name in notes else {}),
            'outline': outline, 'outline_source': {'kind': 'register', 'method': towers[name].get('used', '')},
            'walls': walls, 'mesh': {'path': f'buildings/{name}.glb', 'base_y': base, 'height': model_h}})
    used |= slim_glb(o.model / 'model.glb', out / 'buildings' / 'scenery.glb', out / 'textures', SCENERY)
    low = min(acc['min'][1] for acc in read_glb(out / 'buildings' / 'scenery.glb')[0]['accessors'] if 'min' in acc and acc['type'] == 'VEC3')
    lon, lat = info['origin']
    site = {'format': 'light-site', 'version': 1, 'id': o.id, 'name': o.name, 'kind': 'reconstruction', 'internal': True,
            'source': f'apt3d {o.model.name}', 'attribution': '내부 전용 · 윤곽 V-World · 외벽 색은 거리뷰에서 잰 값',
            'origin': {'lon': lon, 'lat': lat, **({'alt_m': o.datum} if o.datum is not None else {})},
            'ground_y': round(min(low, *(b['base_y'] for b in buildings)) - .2, 2), 'terrain_note': '땅은 SRTM 추정',
            'scenery': [{'path': 'buildings/scenery.glb'}], 'buildings': buildings}
    (out / 'site.json').write_text(json.dumps(site, ensure_ascii=False, indent=1), encoding='utf-8')
    size = sum(f.stat().st_size for f in out.rglob('*') if f.is_file())
    print(f"{out}: {len(buildings)}동, 벽 {sum(len(b['walls']) for b in buildings)}면, 그림 {len(used)}장, {size / 1e6:.1f} MB")
    kinds = [b['height_source']['kind'] for b in buildings]
    print('높이: ' + ', '.join(f'{name} {kinds.count(k)}동' for k, name in (('measured', '실측'), ('estimated', '추정'), ('rule', '규칙값'))))


if __name__ == '__main__':
    main()
