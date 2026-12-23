"""판 · 끝 모서리 · 윗선 → walls.json + <동>.glb. p1_build.py <동> <자세 이름(기록용)>
벽 네 모서리 순서 = 바깥에서 볼 때 [왼아래, 오른아래, 오른위, 왼위]; UV = (0,0) (1,0) (1,1) (0,1) (v 는 위로)"""
from flib import *; import trimesh; from trimesh.visual import TextureVisuals
k = sys.argv[1]; c, u, w = frame(k); C = json.load(open(f'../picks/corners_{k}.json')); T = json.load(open(f'../picks/tops_{k}.json')); G = json.load(open(f'../work/ends_{k}.json')); FL = json.load(open(f'../work/floors_{k}.json')); md = lambda v: float(np.median(v))
uW = md([md(C['SW']['s']), -md(C['NW']['s'])]); uE = md([md(C['SE']['s']), -md(C['NE']['s'])]); zP = md(T['parapet']['z']); gz = {f: G['ground_' + f] for f in 'SNEW'}
def face(f):
    """남: s=u, 깊이 = −w. 북: s=−u, 깊이 = w. → [(s0,s1,w,정보)] 로 정리: 끝 자르기, 탑 경계, 0.12 m 안 합치기, 0.8 m 미만 조각은 이웃에"""
    A = json.load(open(f'../work/panels_{k}_{f}_e.json')); lo, hi = (uW, uE) if f == 'S' else (-uE, -uW); P = []
    if f == 'S':     # 탑 경계는 사진에서 읽은 값
        for t in T['towers']:
            j = min((i for i, a in enumerate(A) if a['known']), key=lambda i: abs((A[i]['s0'] + A[i]['s1'] - t['s0'] - t['s1']) / 2)); A[j]['s0'], A[j]['s1'] = t['s0'], t['s1']; A[j - 1]['s1'] = t['s0']; A[j + 1]['s0'] = t['s1']; A[j]['tower'] = md(t['z']); A[j]['tz'] = t['z']
    for a in A:
        s0, s1 = max(a['s0'], lo), min(a['s1'], hi)
        if s1 - s0 < .05: continue
        g = [x for x in a.get('groups', []) if x is not None] if a['known'] else []; sp = max(g) - min(g) if len(g) == 3 else None; st = 'measured' if sp is not None and sp <= .2 else ('uncertain' if a['known'] else 'unknown')
        P.append(dict(s0=s0, s1=s1, d=a.get('d'), n=len(g), sp=sp, st=st, tower=a.get('tower'), tz=a.get('tz')))
    ch = True
    while ch:
        ch = False
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]
            if a['tower'] or b['tower']: continue
            thin = min(a['s1'] - a['s0'], b['s1'] - b['s0']) < 1.1 and 'uncertain' in (a['st'], b['st']); same = a['d'] is not None and b['d'] is not None and abs(a['d'] - b['d']) < .12
            if thin or same:
                la, lb = a['s1'] - a['s0'], b['s1'] - b['s0']; big = a if la >= lb else b; m = dict(big); m['s0'], m['s1'] = a['s0'], b['s1']; m['d'] = (a['d'] * la + b['d'] * lb) / (la + lb) if same else big['d']; m['st'] = 'measured' if a['st'] == b['st'] == 'measured' else ('uncertain' if same else big['st']); q = [x for x in (a['sp'], b['sp']) if x is not None]; m['sp'] = max(q) if q and same else big['sp']; P[i:i + 2] = [m]; ch = True; break
    P[0]['s0'], P[-1]['s1'] = lo, hi
    for i, a in enumerate(P):   # 모름: 이웃 깊이로 이어 닫되 unknown 으로 적는다
        if a['d'] is None: a['d'] = P[i - 1]['d'] if i else P[i + 1]['d']
    return P
W = []; XY = lambda a, b: c + u * a + w * b
def add(i, kind, f, p0, p1, z0, z1, st, unc, src, **e):
    p0, p1 = XY(*p0), XY(*p1); t = p1 - p0; L = float(np.hypot(*t))
    if L < .02 or z1 - z0 < .02: return
    n = np.array([t[1], -t[0]]) / L; W.append(dict(id=f'{k}_{i}', kind=kind, face=f, corners=[[round(float(v), 3) for v in q] for q in ((*p0, z0), (*p1, z0), (*p1, z1), (*p0, z1))], normal=[round(float(n[0]), 4), round(float(n[1]), 4), 0.], width_m=round(L, 2), z_bottom=round(z0, 2), z_top=round(z1, 2), status=st, uncertainty_m=unc, source=src, **e))
PS, PN = face('S'), face('N'); wS = lambda a: -a['d']; J = 0
for f, P, sg in (('S', PS, 1), ('N', PN, -1)):
    ref = md([a['d'] for a in P for _ in range(max(1, int(4 * (a['s1'] - a['s0']))))]); at = (lambda s, d: (s, -d)) if f == 'S' else (lambda s, d: (-s, d))
    for i, a in enumerate(P):
        top = a['tower'] or zP; unc = round(max(.1, (a['sp'] or .8) / 2), 2) if a['st'] != 'unknown' else None; src = {'measured': '여러 파노라마 사진의 깊이 훑기, 세 무리 차 %.2f m' % (a['sp'] or 0), 'uncertain': '깊이 훑기, 세 무리가 0.2 m 넘게 다르거나 세 무리로 재지 못함', 'unknown': '보이지 않음. 이웃 깊이로 닫음'}[a['st']]
        add(f'{f}{i + 1:02d}', 'panel', f, at(a['s0'], a['d']), at(a['s1'], a['d']), gz[f], top, a['st'], unc, src, relief_m=round(a['d'] - ref, 2), **(dict(tower_front=True, top_readings=a['tz']) if a['tower'] else {}))
        if i: q = P[i - 1]; z1 = min(top, q['tower'] or zP); add(f'{f}J{i:02d}', 'jog', f, at(a['s0'], q['d']), at(a['s0'], a['d']), gz[f], z1, 'measured' if a['st'] == q['st'] == 'measured' else 'uncertain', .3, '두 판 사이의 옆면 (경계는 사진의 세로 모서리)')
dW = lambda P, first: P[0]['d'] if first else P[-1]['d']
add('E01', 'end', 'E', (uE, -PS[-1]['d']), (uE, PN[0]['d']), gz['E'], zP, 'measured', .2, '사진 11장의 끝 모서리 (남 8 · 북 3)'); add('W01', 'end', 'W', (uW, PN[-1]['d']), (uW, -PS[0]['d']), gz['W'], zP, 'measured', .2, '사진 14장의 끝 모서리 (남 10 · 북 4)')
for j, t in enumerate(T['towers']):
    a = [q for q in PS if q['tower'] and abs(q['s0'] - t['s0']) < .01][0]; zt = md(t['z']); f0, b0, s0, s1 = -a['d'], t['back_w'], t['s0'], t['s1']; note = '앞면 · 윗선은 사진 7장. 뒷면은 %s' % ('북쪽 사진의 깊이 훑기' if j == 3 else '메시 점, ±0.5 m'); bu = .4 if j == 3 else .5
    add(f'T{j+1}E', 'tower', 'E', (s1, f0), (s1, b0), zP, zt, 'measured', .3, note); add(f'T{j+1}N', 'tower', 'N', (s1, b0), (s0, b0), zP, zt, 'uncertain', bu, note); add(f'T{j+1}W', 'tower', 'W', (s0, b0), (s0, f0), zP, zt, 'measured', .3, note)
# 지붕: 남 · 북 경계를 합친 띠
br = sorted({round(x, 3) for a in PS for x in (a['s0'], a['s1'])} | {round(-x, 3) for a in PN for x in (a['s0'], a['s1'])}); dS = lambda x: -[a for a in PS if a['s0'] - 1e-6 <= x <= a['s1'] + 1e-6][0]['d']; dN = lambda x: [a for a in PN if a['s0'] - 1e-6 <= -x <= a['s1'] + 1e-6][0]['d']; roof = [[(x0, dS(m)), (x1, dS(m)), (x1, dN(m)), (x0, dN(m))] for x0, x1 in zip(br[:-1], br[1:]) if x1 - x0 > 1e-3 for m in [(x0 + x1) / 2]]
fl = [round(FL['z0'] + n * FL['p'], 2) for n in range(-2, 20) if gz['S'] + 1 < FL['z0'] + n * FL['p'] < zP]
out = dict(meta=dict(coords='outlines.json 과 같은 지역 좌표 [동, 북, 위] m. z 0 = 파노라마 카메라 높이의 중앙값', corners='바깥에서 볼 때 왼아래 · 오른아래 · 오른위 · 왼위', uv='왼아래 (0,0), 오른위 (1,1)', pose=sys.argv[2], status=dict(measured='세 무리 이상이 기준 안에서 같음', uncertain='쟀지만 무리끼리 다르거나 수가 모자람', unknown='보이지 않아 이웃으로 닫음'), note='확인 결과는 RESULT.md'), towers={k: dict(walls=W, ground_z=gz, parapet_z=zP, parapet_height_above_ground_S_m=round(zP - gz['S'], 1), tower_top_z=[md(t['z']) for t in T['towers']], floor_lines_z=fl, floor_pitch_m=round(FL['p'], 3), floor_line_meaning='흰 난간 띠 아래 끝 = 창 윗선', parapet_note='북쪽 난간 윗선은 따로 재지 못해 남쪽 값을 썼다')})
json.dump(out, open(B + 'walls.json', 'w'), ensure_ascii=False, indent=1)
sc = trimesh.Scene(); g = lambda q: np.array([[x, z, -y] for x, y, z in q])
for a in W: sc.add_geometry(trimesh.Trimesh(g(a['corners']), [[0, 1, 2], [0, 2, 3]], visual=TextureVisuals(uv=[[0, 0], [1, 0], [1, 1], [0, 1]]), process=False), geom_name=a['id'], node_name=a['id'])
def cap(P, z, nm): v = np.vstack([g([(*XY(*p), z) for p in q]) for q in P]); sc.add_geometry(trimesh.Trimesh(v, [[4*i + a for a in t] for i in range(len(P)) for t in ((0, 1, 2), (0, 2, 3))], process=False), geom_name=nm, node_name=nm)
cap(roof, zP, f'{k}_roof'); [cap([[(t['s0'], -[q for q in PS if q['tower'] and abs(q['s0'] - t['s0']) < .01][0]['d']), (t['s1'], -[q for q in PS if q['tower'] and abs(q['s0'] - t['s0']) < .01][0]['d']), (t['s1'], t['back_w']), (t['s0'], t['back_w'])]], md(t['z']), f'{k}_T{j+1}_roof') for j, t in enumerate(T['towers'])]
sc.export(B + f'{k}.glb'); import collections; print('벽', len(W), collections.Counter((a['kind'], a['status']) for a in W)); print('난간 z %.2f 땅 %.2f → 높이 %.1f m · 층 줄 %d개 간격 %.3f' % (zP, gz['S'], zP - gz['S'], len(fl), FL['p']))
for a in W:
    if a['kind'] == 'panel': print(a['id'], 'L%.1f' % a['width_m'], '요철 %+.2f' % a['relief_m'], a['status'], a['uncertainty_m'])
m = trimesh.load(B + f'{k}.glb'); print('GLB', len(m.geometry), '범위', m.bounds.round(1).tolist(), 'UV 있음', sum(hasattr(q.visual, 'uv') and q.visual.uv is not None for q in m.geometry.values()))
# 바깥 방향 검사: 벽 가운데에서 법선 쪽 0.3 m 가 지붕 띠 밖인지
from matplotlib.path import Path; RP = [Path([XY(*p) for p in q]) for q in roof]; bad = [a['id'] for a in W if a['kind'] != 'tower' and any(r.contains_point(np.mean(a['corners'], 0)[:2] + .05 * np.array(a['normal'][:2])) for r in RP)]; print('바깥 방향이 틀린 벽', bad)
