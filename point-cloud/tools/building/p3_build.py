"""새 동: 앞면(S) + 옥상 · 탑. 뒷면은 잰 판만 measured, 나머지는 unknown(닫기용 깊이). p3_build.py <동> (p2 + joints_S). CB=후보 폴더 로 돌린다. walls.json 에 그 동만 더한다 (임시 파일 → 이름 바꿈). 203동은 거절한다.
picks/read_<동>.json: {"W":[남면 s…],"E":[…],"W_N":[북면 s…],"E_N":[…],"parapet":[z…],"towers":[{"s0","s1"(u 로),"z":[…],"wf":앞 w,"wb":뒤 w,"flush":"S"|"N"|null,"note"}]}"""
from flib import *; import trimesh; from trimesh.visual import TextureVisuals
k = sys.argv[1]; assert k != '203', '203동 값은 바꾸지 않는다'
c, u, w = frame(k); T = json.load(open(f'../picks/read_{k}.json')); G = json.load(open(f'../work/ends_{k}.json')); FL = json.load(open(f'../work/floors_{k}.json')); md = lambda v: float(np.median(v))
uW = md([md(T['W'])] + ([-md(T['W_N'])] if T.get('W_N') else [])); uE = md([md(T['E'])] + ([-md(T['E_N'])] if T.get('E_N') else [])); zP = md(T['parapet']); g0 = G.get('ground_S', md([v for q, v in G.items() if q.startswith('ground')])); gz = {f: G.get('ground_' + f, g0) for f in 'SNEW'}
def face(f):
    A = [dict(a) for a in json.load(open(f'../work/panels_{k}_{f}.json'))]; lo, hi = (uW, uE) if f == 'S' else (-uE, -uW); P = []
    for a in A:
        s0, s1 = max(a['s0'], lo), min(a['s1'], hi)
        if s1 - s0 < .05: continue
        g = [x for x in a.get('groups', []) if x is not None] if a['known'] else []; sp = max(g) - min(g) if len(g) == 3 else None; P.append(dict(s0=s0, s1=s1, d=a.get('d'), sp=sp, st='measured' if sp is not None and sp <= .2 else ('uncertain' if a['known'] else 'unknown')))
    for q, r in zip(P[:-1], P[1:]): r['s0'] = q['s1']      # 건너뛴 틈 닫기
    ch = True
    while ch:
        ch = False
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]; la, lb = a['s1'] - a['s0'], b['s1'] - b['s0']; same = a['d'] is not None and b['d'] is not None and abs(a['d'] - b['d']) < .12; thin = min(la, lb) < 1.1 and (a if la < lb else b)['st'] != 'measured'
            if same or thin:
                big = a if la >= lb else b; m = dict(big, s0=a['s0'], s1=b['s1'])
                if same: m['d'] = (a['d'] * la + b['d'] * lb) / (la + lb); m['st'] = 'measured' if a['st'] == b['st'] == 'measured' else 'uncertain'; q = [x for x in (a['sp'], b['sp']) if x is not None]; m['sp'] = max(q) if q else None
                P[i:i + 2] = [m]; ch = True; break
    P[0]['s0'], P[-1]['s1'] = lo, hi
    for t in T['towers']:      # 벽과 한 면인 탑: 그 구간을 잘라 넣는다
        if t.get('flush') != f: continue
        a0, a1 = (t['s0'], t['s1']) if f == 'S' else (-t['s1'], -t['s0']); mid = (a0 + a1) / 2; o = []; hit = next(p for p in P if p['s0'] <= mid <= p['s1']); d = (-t['wf'] if f == 'S' else t['wb'])
        for p in P:
            if p['s1'] <= a0 or p['s0'] >= a1: o.append(p); continue
            if p['s0'] < a0 - .3: o.append(dict(p, s1=a0))
            elif o and not o[-1].get('tower'): o[-1]['s1'] = a0
            if not any(q.get('tower') == md(t['z']) and q['s0'] == a0 for q in o): o.append(dict(hit, s0=a0, s1=a1, d=d, tower=md(t['z']), tz=t['z']))
            if p['s1'] > a1 + .3: o.append(dict(p, s0=a1))
        for q, r in zip(o[:-1], o[1:]): r['s0'] = q['s1'] if not r.get('tower') else r['s0']; q['s1'] = r['s0']
        # 탑 깊이로 잰 판의 남은 자투리 (1.2 m 미만) 는 탑 경계가 사진에서 읽은 값이므로 옆 판에 붙인다
        j = 0
        while j < len(o):
            p = o[j]
            if not p.get('tower') and p['s1'] - p['s0'] < 1.2 and p['d'] == hit['d'] and len(o) > 2:
                if j and not o[j - 1].get('tower'): o[j - 1]['s1'] = p['s1']; o.pop(j); continue
                if j + 1 < len(o) and not o[j + 1].get('tower'): o[j + 1]['s0'] = p['s0']; o.pop(j); continue
            j += 1
        P = o
    for x in T.get('merge_' + f, []):      # 사진에서 꺾임이 없는 경계: 이웃 두 판을 길이 가중으로 합친다
        i = min(range(len(P) - 1), key=lambda i: abs(P[i]['s1'] - x)); p, q = P[i], P[i + 1]; assert abs(p['s1'] - x) < .8 and not p.get('tower') and not q.get('tower'), (x, p, q); la, lb = p['s1'] - p['s0'], q['s1'] - q['s0']; z_ = [v for v in (p['sp'], q['sp']) if v is not None]; print('합침', f, x, '깊이 %.2f %.2f' % (p['d'], q['d'])); P[i:i + 2] = [dict(p, s1=q['s1'], d=(p['d'] * la + q['d'] * lb) / (la + lb), sp=max(z_) if z_ else None, st='measured' if p['st'] == q['st'] == 'measured' else 'uncertain')]
    for x in T.get('joints_' + f, []):      # 사진에서 읽은 꺾임 자리 (홀수째 중앙값)
        i = min(range(len(P) - 1), key=lambda i: abs(P[i]['s1'] - x)); assert abs(P[i]['s1'] - x) < 1.2, (f, x, P[i]['s1']); P[i]['s1'] = P[i + 1]['s0'] = x
    kn = [p for p in P if p['d'] is not None]
    if not kn: P[0]['d'] = float(T['closing_depth'][f]); kn = [P[0]]      # 잰 판이 없음: 메시의 대강 깊이로 닫기만 한다 (상태는 unknown)
    for p in P: p['d'] = p['d'] if p['d'] is not None else min(kn, key=lambda q: abs(q['s0'] - p['s0']))['d']
    return P
W = []; XY = lambda a, b: c + u * a + w * b
def add(i, kind, f, p0, p1, z0, z1, st, unc, src, **e):
    p0, p1 = XY(*p0), XY(*p1); t = p1 - p0; L = float(np.hypot(*t))
    if L < .02 or z1 - z0 < .02: return
    n = np.array([t[1], -t[0]]) / L; W.append(dict(id=f'{k}_{i}', kind=kind, face=f, corners=[[round(float(v), 3) for v in q] for q in ((*p0, z0), (*p1, z0), (*p1, z1), (*p0, z1))], normal=[round(float(n[0]), 4), round(float(n[1]), 4), 0.], width_m=round(L, 2), z_bottom=round(z0, 2), z_top=round(z1, 2), status=st, uncertainty_m=unc, source=src, **e))
PS, PN = face('S'), face('N')
for f, P in (('S', PS), ('N', PN)):
    ref = md([a['d'] for a in P for _ in range(max(1, int(4 * (a['s1'] - a['s0']))))]); at = (lambda s, d: (s, -d)) if f == 'S' else (lambda s, d: (-s, d))
    for i, a in enumerate(P):
        st = a['st'] if f == 'S' or a['st'] == 'measured' else 'unknown'; src = {'measured': '여러 파노라마 사진의 깊이 훑기, 세 무리 차 %.2f m' % (a['sp'] or 0), 'uncertain': '깊이 훑기, 세 무리가 0.2 m 넘게 다르거나 세 무리로 재지 못함', 'unknown': '모름. 형상을 닫으려고 넣은 깊이'}[st]; e = dict(tower_front=True, top_readings=a['tz']) if a.get('tower') else {}
        add(f'{f}{i + 1:02d}', 'panel', f, at(a['s0'], a['d']), at(a['s1'], a['d']), gz[f], a.get('tower') or zP, st, None if st == 'unknown' else round(max(.1, (a['sp'] or .8) / 2), 2), src, relief_m=round(a['d'] - ref, 2), **e)
        if i: q = P[i - 1]; js = 'measured' if a['st'] == q['st'] == 'measured' else ('uncertain' if f == 'S' else 'unknown'); add(f'{f}J{i:02d}', 'jog', f, at(a['s0'], q['d']), at(a['s0'], a['d']), gz[f], min(a.get('tower') or zP, q.get('tower') or zP), js, .3 if js != 'unknown' else None, '두 판 사이의 옆면')
for i, f, a, b, r in (('E01', 'E', (uE, -PS[-1]['d']), (uE, PN[0]['d']), T['E']), ('W01', 'W', (uW, PN[-1]['d']), (uW, -PS[0]['d']), T['W'])): add(i, 'end', f, a, b, gz[f], zP, 'measured' if len(r) >= 3 else 'uncertain', round(max(.15, float(np.ptp(r)) / 2), 2), '앞면 사진 %d장의 끝 모서리' % len(r))
for j, t in enumerate(T['towers']):
    zt = md(t['z']); s0, s1, f0, b0 = t['s0'], t['s1'], t['wf'], t['wb']; fl = t.get('flush'); sd = 'uncertain'
    for nm, fc, a, b in (('E', 'E', (s1, f0), (s1, b0)), ('N', 'N', (s1, b0), (s0, b0)), ('W', 'W', (s0, b0), (s0, f0)), ('S', 'S', (s0, f0), (s1, f0))):
        if nm == fl: continue
        add(f'T{j+1}{nm}', 'tower', fc, a, b, zP, zt, sd, .5, t.get('note', ''), top_readings=t['z'])
br = sorted({round(x, 3) for a in PS for x in (a['s0'], a['s1'])} | {round(-x, 3) for a in PN for x in (a['s0'], a['s1'])}); dS = lambda x: -next(a for a in PS if a['s0'] - 1e-3 <= x <= a['s1'] + 1e-3)['d']; dN = lambda x: next(a for a in PN if a['s0'] - 1e-3 <= -x <= a['s1'] + 1e-3)['d']; roof = [[(x0, dS(m)), (x1, dS(m)), (x1, dN(m)), (x0, dN(m))] for x0, x1 in zip(br[:-1], br[1:]) if x1 - x0 > 2e-3 for m in [(x0 + x1) / 2]]
fz = [round(FL['z0'] + n * FL['p'], 2) for n in range(-3, 40) if g0 + 1 < FL['z0'] + n * FL['p'] < zP]; J = json.load(open(B + 'walls.json')); old = json.dumps(J['towers']['203'], ensure_ascii=False)
J['towers'][k] = dict(walls=W, ground_z={a: round(b, 2) for a, b in gz.items()}, parapet_z=round(zP, 2), parapet_height_above_ground_S_m=round(zP - g0, 1), tower_top_z=[md(t['z']) for t in T['towers']], floor_lines_z=fz, floor_pitch_m=round(FL['p'], 3), floor_line_meaning='흰 난간 띠 아래 끝 = 창 윗선', scope='앞면(S) · 옥상 · 탑만. 뒷면은 잰 판만', front_azimuth_deg=round(math.degrees(math.atan2(*(-w))) % 360, 1), pose_file=f'work/pose_{k}.npz', verdict=J['towers'].get(k, {}).get('verdict', '판정 전')); assert json.dumps(J['towers']['203'], ensure_ascii=False) == old
assert sum(a.get('tower_front', False) for a in W) == sum(bool(t.get('flush')) for t in T['towers']), '탑 앞면이 빠졌다'
def put(J): tmp = B + 'walls.json.tmp'; f = open(tmp, 'w'); json.dump(J, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno()); f.close(); os.replace(tmp, B + 'walls.json')
put(J); sc = trimesh.Scene(); g = lambda q: np.array([[x, z, -y] for x, y, z in q])
for a in W: sc.add_geometry(trimesh.Trimesh(g(a['corners']), [[0, 1, 2], [0, 2, 3]], visual=TextureVisuals(uv=[[0, 0], [1, 0], [1, 1], [0, 1]]), process=False), geom_name=a['id'], node_name=a['id'])
def cap(P, z, nm): v = np.vstack([g([(*XY(*p), z) for p in q]) for q in P]); sc.add_geometry(trimesh.Trimesh(v, [[4*i + a for a in t] for i in range(len(P)) for t in ((0, 1, 2), (0, 2, 3))], process=False), geom_name=nm, node_name=nm)
cap(roof, zP, f'{k}_roof'); [cap([[(t['s0'], t['wf']), (t['s1'], t['wf']), (t['s1'], t['wb']), (t['s0'], t['wb'])]], md(t['z']), f'{k}_T{j+1}_roof') for j, t in enumerate(T['towers'])]
sc.export(B + f'{k}.tmp.glb'); os.replace(B + f'{k}.tmp.glb', B + f'{k}.glb')
F_ = [a for a in W if a['kind'] == 'panel' and a['face'] == 'S']; L = sum(a['width_m'] for a in F_); ms = sum(a['width_m'] for a in F_ if a['status'] == 'measured'); BN = [a for a in W if a['kind'] == 'panel' and a['face'] == 'N']; print(k, '벽', len(W), '| 길이 %.1f 난간 z %.2f 땅 %.2f → %.1f m · 탑 %s' % (uE - uW, zP, g0, zP - g0, [round(md(t['z']), 1) for t in T['towers']]), '| 층 줄', len(fz)); print('H2 앞면 판 %d 중 %d (길이 %.0f%%)' % (len(F_), sum(a['status'] == 'measured' for a in F_), 100 * ms / L), '뒷면 잰 판 %d/%d' % (sum(a['status'] == 'measured' for a in BN), len(BN)), '윗선 차: 난간 %.2f 탑 %s' % (np.ptp(T['parapet']), [round(float(np.ptp(t['z'])), 2) for t in T['towers']]))
for a in F_: print('  ', a['id'], 'L%.1f' % a['width_m'], '%+.2f' % a['relief_m'], a['status'], a['uncertainty_m'])
