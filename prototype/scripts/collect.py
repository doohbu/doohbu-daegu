"""단지 번호 하나 → 건물 자료 (docs/site-format.md). 공공 자료를 그때그때 받아 만든다. 표준 라이브러리만 쓴다.

단계: 단지 정보 (K-apt) → 위치 (V-World 주소) → 건물 윤곽 (V-World 도로명주소 건물) → 층수 (건축물대장) → 모델 → 땅 (ground.py) → 저장
멈추면 Stop(단계, 이유) 를 던진다. 이유는 화면에 그대로 보이므로 짧은 한국어 한 줄이고, 키와 주소창 내용은 넣지 않는다.

- 벽 높이는 층수로 정한다: 층수 × 2.7 m + 난간 0.5 m. 건축물대장의 높이는 옥탑까지 잰 값이 섞여 있어 쓰지 않는다.
- 키: 환경 변수나 env 파일의 DATA_GO_KR_KEY · VWORLD_API_KEY · VWORLD_DOMAIN. 기록 · 결과 · 오류 글에 남기지 않는다.
- 받은 자료로 만든 결과는 내부 전용이다. 저장소에 넣지 않는다.
"""
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

STAGES = ('단지 정보', '위치', '건물 윤곽', '층수', '모델', '땅', '저장')
FLOOR_M, PARAPET_M, MIN_FLOORS = 2.7, .5, 5                     # 5층부터 아파트로 본다 (건축법)
OK_CODES = ('00', '0', '000', '03')


class Stop(Exception):
    def __init__(self, stage, reason):
        super().__init__(f'{stage}: {reason}')
        self.stage, self.reason = stage, reason


def read_env(path):
    out = {}
    if path and Path(path).is_file():
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            k, sep, v = line.strip().removeprefix('export ').partition('=')
            if sep and not k.startswith('#'):
                out[k.strip()] = v.strip().strip('\'"')
    return out


class Sources:
    """바깥 자료. 요청 사이를 띄우고, 오류는 까닭만 남긴다 (주소에 키가 들어 있다)."""

    def __init__(self, env=None, vworld='https://api.vworld.kr/req', kapt='https://apis.data.go.kr/1613000/AptBasisInfoServiceV5',
                 register='https://apis.data.go.kr/1613000/BldRgstHubService',
                 terrain='https://s3.amazonaws.com/elevation-tiles-prod/terrarium', gap=1.1):
        self.env, self.vworld, self.kapt, self.register, self.terrain, self.gap = env or {}, vworld, kapt, register, terrain, gap
        self.lock, self.last = threading.Lock(), {}

    def key(self, name):
        return (os.environ.get(name) or self.env.get(name) or '').strip()

    def get(self, base, op, params, stage, who):
        url = f'{base}/{op}?{urllib.parse.urlencode(params)}'
        host = urllib.parse.urlsplit(base).netloc
        why = ''
        for n in range(3):
            with self.lock:
                wait = self.last.get(host, 0) + self.gap - time.time()
                if wait > 0:
                    time.sleep(wait)
                self.last[host] = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'light-simulator'}), timeout=40) as r:
                    text = r.read().decode('utf-8', 'replace')
                try:
                    return json.loads(text)
                except json.JSONDecodeError:
                    why = f'{who}가 읽을 수 없는 답을 보냈습니다.'
            except urllib.error.HTTPError as e:
                why = f'{who}가 요청을 받지 않았습니다 (HTTP {e.code}).'
                if e.code < 500 and e.code != 429:
                    break
            except (urllib.error.URLError, TimeoutError, OSError):
                why = f'{who}에 연결하지 못했습니다.'
            time.sleep(n * self.gap)
        raise Stop(stage, why)

    def fetch(self, url, stage, who):
        """그림 조각 하나. 그림이 아니면 멈춘다."""
        why = ''
        for n in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'light-simulator'}), timeout=8) as r:
                    data = r.read()
                if data[:3] == b'\xff\xd8\xff' or data[:4] == b'\x89PNG':
                    return data
                why = f'{who}을(를) 읽을 수 없습니다.'
                break
            except urllib.error.HTTPError as e:
                why = f'{who} 제공처가 요청을 받지 않았습니다 (HTTP {e.code}).'
                if e.code < 500:
                    break
            except (urllib.error.URLError, TimeoutError, OSError):
                why = f'{who} 제공처에 연결하지 못했습니다.'
            time.sleep(n * self.gap)
        raise Stop(stage, why)

    def gov(self, base, op, params, stage, who):
        key = self.key('DATA_GO_KR_KEY')
        if not key:
            raise Stop(stage, '공공데이터포털 키가 없습니다.')
        d = self.get(base, op, {**params, 'serviceKey': urllib.parse.unquote(key) if '%' in key else key, '_type': 'json'}, stage, who)
        head = (d.get('response') or {}).get('header') or {}
        if str(head.get('resultCode', '')) not in OK_CODES:
            raise Stop(stage, f'{who}가 오류를 알렸습니다 (코드 {head.get("resultCode", "없음")}).')
        body = (d.get('response') or {}).get('body') or {}
        items = body.get('items')
        items = items.get('item') if isinstance(items, dict) else body.get('item')
        return [items] if isinstance(items, dict) else items or [], int(body.get('totalCount') or 0)

    def basic(self, code):
        got, _ = self.gov(self.kapt, 'getAphusBassInfoV5', {'kaptCode': code}, STAGES[0], 'K-apt')
        return got[0] if got else None

    def titles(self, bjd, bun, ji):
        out, page = [], 1
        while page <= 20:
            got, total = self.gov(self.register, 'getBrTitleInfo', {'sigunguCd': bjd[:5], 'bjdongCd': bjd[5:], 'platGbCd': '0', 'bun': bun, 'ji': ji,
                                                                    'numOfRows': 100, 'pageNo': page}, STAGES[3], '건축물대장')
            out += got
            if not got or len(out) >= total:
                break
            page += 1
        return out

    def vw(self, op, params, stage):
        key = self.key('VWORLD_API_KEY')
        if not key:
            raise Stop(stage, 'V-World 키가 없습니다.')
        q = {**params, 'version': '2.0', 'format': 'json', 'key': key}
        if self.key('VWORLD_DOMAIN'):
            q['domain'] = self.key('VWORLD_DOMAIN')
        r = self.get(self.vworld, op, q, stage, 'V-World').get('response') or {}
        if r.get('status') == 'ERROR':
            raise Stop(stage, f'V-World가 오류를 알렸습니다 ({(r.get("error") or {}).get("code", "코드 없음")}).')
        return r

    def geocode(self, address, kind):
        r = self.vw('address', {'service': 'address', 'request': 'getcoord', 'crs': 'epsg:4326', 'address': address, 'refine': 'true', 'simple': 'false', 'type': kind}, STAGES[1])
        p = (r.get('result') or {}).get('point') if r.get('status') == 'OK' else None
        return (float(p['x']), float(p['y'])) if p else None

    def outlines(self, box):
        out, page = {}, 1
        while page <= 6:
            r = self.vw('data', {'service': 'data', 'request': 'GetFeature', 'data': 'LT_C_SPBD', 'geomFilter': 'BOX({},{},{},{})'.format(*box), 'size': 1000,
                                 'page': page, 'geometry': 'true', 'attribute': 'true', 'crs': 'EPSG:4326'}, STAGES[2])
            if r.get('status') == 'NOT_FOUND':
                break
            for f in ((r.get('result') or {}).get('featureCollection') or {}).get('features', []):
                out[f['properties'].get('bd_mgt_sn') or f.get('id') or len(out)] = f
            if page >= int((r.get('page') or {}).get('total', page)):
                break
            page += 1
        return list(out.values())


# ---- 자료 다루기 ----
def number(name):
    """'101동' · '제101동' · '101' → '101'. 숫자가 없으면 그대로."""
    m = re.search(r'\d+', name or '')
    return str(int(m[0])) if m else (name or '').strip()


def plain(name):
    return re.sub(r'아파트|단지|[^0-9a-z가-힣]', '', (name or '').lower())


def parcel(bjd, address):
    """K-apt 의 지번 주소에서 필지 번호 (19자리) 와 본번 · 부번."""
    m = re.search(r'[가-힣0-9]+(?:동|리|가|읍|면)\s+(산\s*)?(\d+)(?:-(\d+)?)?(?=\s|$|번지)', address or '')
    if not m or len(bjd) != 10:
        return None
    bun, ji = m[2].zfill(4), (m[3] or '0').zfill(4)
    return bjd + ('2' if m[1] else '1') + bun + ji, bun, ji


def metres(origin):
    """경위도 → 원점에서 (동, 남) m."""
    phi = math.radians(origin[1])
    e2, a = 6.69437999014e-3, 6378137.0
    s = 1 - e2 * math.sin(phi) ** 2
    ky, kx = math.radians(a * (1 - e2) / s ** 1.5), math.radians(a / math.sqrt(s) * math.cos(phi))
    return lambda p: [round((p[0] - origin[0]) * kx, 3), round(-(p[1] - origin[1]) * ky, 3)]


def area(ring):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))) / 2


def tidy(ring, near=.3):
    """겹친 점과, 앞뒤 점을 잇는 선에서 near m 안에 있는 점을 뺀다."""
    p = [q for i, q in enumerate(ring) if math.dist(q, ring[i - 1]) > .05]
    i = 0
    while len(p) > 3 and i < len(p):
        a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]
        L = math.dist(a, c)
        off = abs((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / L if L > .05 else 0
        if off < near:
            p.pop(i)
            i = max(0, i - 1)
        else:
            i += 1
    return p


OTHER = re.compile(r'상가|관리|복지|유치|경비|주차|노인|경로|커뮤|주민|기계|체육|보육|어린이|근린')


def floors_of(f):
    return int(f['properties'].get('gro_flo_co') or 0)


def middle(f, to):
    ring = [to(q) for q in rings(f)[0]]
    return sum(q[0] for q in ring) / len(ring), sum(q[1] for q in ring) / len(ring), area(ring)


def pick(features, pnu, name, want, to):
    """단지의 동만 고른다 → {동 번호: [윤곽]}.

    1) K-apt 와 필지가 같거나 이름이 같은 5층 이상 건물에서 시작한다. 여러 묶음이면 동 수가 K-apt 에 가까운 쪽.
    2) 모자라면 그 동들과 건물 이름이 같고 150 m 안에 이어진 동을 가까운 것부터 더한다. 한 단지가 여러 필지 · 구에 걸치는 경우다.
       지도의 층수가 틀린 곳이 있어 이때는 층수를 보지 않고, 나중에 건축물대장으로 가린다.
    """
    features = [f for f in features if not OTHER.search(f['properties'].get('buld_nm_dc') or '')]
    tall = [f for f in features if floors_of(f) >= MIN_FLOORS]
    title = lambda f: plain(f['properties'].get('buld_nm'))
    n = plain(name)
    same_lot = [f for f in tall if pnu and (f['properties'].get('bd_mgt_sn') or '').startswith(pnu)]
    same_name = [f for f in tall if n and (n == title(f) or len(n) > 3 and n in title(f))]
    groups = []
    for s in (same_lot, same_name, same_lot + [f for f in same_name if f not in same_lot]):
        g = {}
        for i, f in enumerate(s):
            g.setdefault(number(f['properties'].get('buld_nm_dc')) or f'이름 없음 {i + 1}', []).append(f)
        if g:
            groups.append(g)
    if not groups:                                              # 지도의 이름과 필지 번호가 K-apt 와 다르다 (행정구역이 바뀐 곳 등): 주소 자리의 건물이 선 필지로 고른다
        here = [(math.dist((0, 0), middle(f, to)[:2]), i) for i, f in enumerate(tall)]
        if not here or min(here)[0] > 80:
            return {}
        spot = tall[min(here)[1]]['properties'].get('bd_mgt_sn', '')[:19]
        g = {}
        for i, f in enumerate(tall):
            if f['properties'].get('bd_mgt_sn', '').startswith(spot):
                g.setdefault(number(f['properties'].get('buld_nm_dc')) or f'이름 없음 {i + 1}', []).append(f)
        groups.append(g)
    got = min(groups, key=lambda g: abs(len(g) - want) if want else -len(g))
    names = {title(f) for fs in got.values() for f in fs} - {''}
    hundreds = {d[:-2] for d in got if d.isdigit() and len(d) > 2}
    at = [middle(f, to)[:2] for fs in got.values() for f in fs]
    rest = []
    for f in features:
        d = number(f['properties'].get('buld_nm_dc'))
        if d.isdigit() and len(d) > 2 and d not in got and title(f) in names:
            x, y, size = middle(f, to)
            if size >= 150:
                rest.append((d, f, (x, y)))
    while rest and len(got) < want:
        near = lambda e: min(math.dist(e[2], p) for p in at)
        close = [e for e in rest if near(e) <= 150]
        if not close:
            break
        d, f, p = min(close, key=lambda e: (e[0][:-2] not in hundreds, near(e)))
        got[d] = [f] + [g for e, g, _ in rest if e == d and g is not f and math.dist(middle(g, to)[:2], p) < 10]
        at.append(p)
        rest = [e for e in rest if e[0] != d]
    return got


def rings(feature):
    g = feature['geometry']
    polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    return [p[0][:-1] if p[0][0] == p[0][-1] else p[0] for p in polys]


def build(code, src, progress=lambda stage: None):
    """(건물 자료, 요약) 을 돌려준다."""
    progress(0)
    b = src.basic(code)
    if not b:
        raise Stop(STAGES[0], 'K-apt에 이 단지의 정보가 없습니다.')
    name = ' '.join(str(b.get('kaptName') or code).split())
    want = int(b['kaptDongCnt']) if str(b.get('kaptDongCnt') or '').isdigit() else 0
    lot = parcel(str(b.get('bjdCode') or ''), b.get('kaptAddr'))

    progress(1)
    road, at = (b.get('doroJuso') or '').strip(), None
    if road:
        at = src.geocode(road, 'road')
    if not at and lot:
        words = b['kaptAddr'].split()
        at = src.geocode(' '.join(words[:next(i for i, w in enumerate(words) if re.match(r'\d+(-\d+)?$', w)) + 1] if any(re.match(r'\d+(-\d+)?$', w) for w in words) else words), 'parcel')
    if not at:
        raise Stop(STAGES[1], '단지 주소의 위치를 찾지 못했습니다.')

    progress(2)
    dongs, to = {}, metres(at)
    kx, ky = to((at[0] + .001, at[1]))[0] * 1000, -to((at[0], at[1] + .001))[1] * 1000
    box, found = [at[0] - 350 / kx, at[1] - 350 / ky, at[0] + 350 / kx, at[1] + 350 / ky], -1
    for _ in range(5):                                          # 큰 단지는 정문에서 1 km 까지 뻗는다. 찾은 동의 둘레로 넓혀 간다
        dongs = pick(src.outlines(box), lot and lot[0], name, want, to)
        if want and len(dongs) >= want or len(dongs) == found and found:
            break
        found = len(dongs)
        ends = [q for fs in dongs.values() for f in fs for q in rings(f)[0]] or [at]
        box = [min(box[0], min(q[0] for q in ends) - 350 / kx), min(box[1], min(q[1] for q in ends) - 350 / ky),
               max(box[2], max(q[0] for q in ends) + 350 / kx), max(box[3], max(q[1] for q in ends) + 350 / ky)]
    if not dongs:
        raise Stop(STAGES[2], f'‘{name}’의 {MIN_FLOORS}층 이상 건물을 지도에서 찾지 못했습니다.')

    progress(3)
    register, register_note, lots = {}, '', [lot[0]] if lot else []
    lots += [k for k in dict.fromkeys((f['properties'].get('bd_mgt_sn') or '')[:19] for fs in dongs.values() for f in fs) if len(k) == 19 and k not in lots]
    try:
        for k in lots[:12]:
            if all(d in register for d in dongs):
                break
            if k[10] != '1':                                    # 산 번지에는 아파트 대장이 거의 없다
                continue
            for t in src.titles(k[:10], k[11:15], k[15:19]):
                fl = int(t.get('grndFlrCnt') or 0)
                if fl < MIN_FLOORS or OTHER.search(t.get('dongNm') or ''):
                    continue
                d = number((t.get('dongNm') or '').strip())
                if len(dongs) == 1 and want == 1:               # 한 동짜리는 이름이 비었거나 다르게 적힌다
                    d = next(iter(dongs))
                if d and d not in register:
                    register[d] = fl
    except Stop as e:                                           # 대장이 없어도 지도 층수로 만든다. 못 맞춰 본 것은 화면에 적는다
        register_note = e.reason
    if not register and not register_note:
        register_note = '이 단지 필지의 건축물대장에 동별 층수가 없습니다.'
    dongs = {d: fs for d, fs in dongs.items() if d in register or max(map(floors_of, fs)) >= MIN_FLOORS}

    progress(4)
    points = [q for fs in dongs.values() for f in fs for ring in rings(f) for q in ring]
    origin = [round((min(p[k] for p in points) + max(p[k] for p in points)) / 2, 7) for k in (0, 1)]
    to, buildings, differ, unchecked = metres(origin), [], [], []
    for dong, fs in sorted(dongs.items(), key=lambda e: (len(e[0]), e[0])):
        shapes = [tidy([to(q) for q in ring]) for f in fs for ring in rings(f)]
        ring = max((s for s in shapes if len(s) >= 3), key=area, default=None)       # 같은 동이 겹쳐 실린 경우 큰 쪽
        if not ring or area(ring) < 20:
            continue
        drawn = max(map(floors_of, fs))
        floors = register.get(dong, drawn)
        label = f'{dong}동' if dong.isdigit() else name if len(dongs) == 1 else dong
        entry = {'id': dong, 'name': label, 'source_ids': {'dong': dong, 'bd_mgt_sn': fs[0]['properties'].get('bd_mgt_sn')}, 'use': 'apartments',
                 'base_y': 0, 'height': round(floors * FLOOR_M + PARAPET_M, 2), 'floors': floors,
                 'floors_source': {'kind': 'register' if dong in register else 'tagged', 'method': '건축물대장' if dong in register else 'V-World 도로명주소 건물'},
                 'height_source': {'kind': 'estimated', 'method': f'{floors}층 × {FLOOR_M} m + 난간 {PARAPET_M} m'}, 'outline': ring}
        if dong in register and register[dong] != drawn:
            differ.append(f'{label} (지도 {drawn}층, 대장 {floors}층)')
            entry['caution'] = f'지도에는 {drawn}층, 건축물대장에는 {floors}층입니다. 대장 값으로 세웠습니다.'
        elif dong not in register:
            unchecked.append(label)
            entry['caution'] = '건축물대장과 층수를 맞춰 보지 못했습니다.'
        buildings.append(entry)
    if not buildings:
        raise Stop(STAGES[4], '건물 윤곽이 너무 작거나 망가져 있어 세우지 못했습니다.')
    notes = []
    if want and len(buildings) != want:
        notes.append(f'동 수가 다릅니다: K-apt {want}개, 모델 {len(buildings)}개.')
    if differ:
        notes.append(f'층수가 다른 동 {len(differ)}개: ' + ', '.join(differ[:4]) + (' 등' if len(differ) > 4 else '') + '.')
    if register_note:
        notes.append('층수를 건축물대장과 맞춰 보지 못했습니다. ' + register_note)
    elif unchecked:
        notes.append(f'대장에서 찾지 못한 동 {len(unchecked)}개: ' + ', '.join(unchecked[:4]) + (' 등' if len(unchecked) > 4 else '') + '.')
    address = ' '.join((b.get('kaptAddr') or '').split()[:3])
    site = {'format': 'light-site', 'version': 1, 'id': f'kapt-{code}', 'name': name, 'kind': 'estimated', 'internal': True, 'source': 'K-apt · V-World · 건축물대장',
            'attribution': '윤곽 V-World · 층수 건축물대장 · 단지 K-apt', 'origin': {'lon': origin[0], 'lat': origin[1], 'alt_m': None}, 'ground_y': -.05,
            'terrain_note': '땅은 평면', 'notes': notes, 'scenery': [], 'roads': [], 'buildings': buildings}
    same = sum(e['id'] in register for e in buildings)
    return site, {'id': code, 'kapt': code, 'name': name, 'address': address, 'dongs': len(buildings), 'note': '층수로 세운 추정 모델', 'internal': True,
                  'kapt_dongs': want, 'register_same': same - len(differ), 'register_known': same, 'notes': notes}
