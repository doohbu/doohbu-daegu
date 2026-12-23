"""작은 SfM 조각의 MVS 점을 조각 0 의 MVS 점에 맞춰 축척 · 방향 · 자리를 고친다 (같은 벽 · 땅을 서로 맞춤). 숫자만.
사용: ~/apt-recon/venv/bin/python -I tools/frag_register.py <기준 npz> <out.json> <이름>=<npz> [<이름>=<npz> …]
- 까닭: 작은 조각은 파노라마 5–25곳의 GPS (오차 1–3 m) 로만 축척을 정해 축척이 몇 % – 십몇 % 틀릴 수 있다.
  조각 0 (187곳, GPS 로 정한 축척이 네이버 메시와 1.1 % 안) 을 자로 쓴다. 층 간격은 축척에 비례하니 이 값으로 고친다.
- 모형: p' = s R_z(θ) (p − c) + c + t (중력은 이미 맞춰져 있어 z 축 회전만; c = 조각 점 전체의 무게 중심). 5 자유도 (s, θ, tx, ty, tz).
- 처음 자리 (coarse): 작은 조각은 GPS 수평 1–3 m · 높이 (모델 땅 기준) 수 m · 방향 몇 ° · 축척 최대 십여 % 틀릴 수 있어, 짝 거리 2 m 로 시작하는 ICP 가 못 잡는다.
  축척 s 0.88–1.12 (0.04 칸) 마다 점 6천 개로 t (높이 ±8 m · 수평 ±4.5 m) → θ (±5°) → t 를 훑어 기준 점이 0.5 m 안에 있는 비율이 가장 큰 자리를 후보로 삼고,
  후보 7개마다 ICP 를 돌려 0.5 m 안 짝이 가장 많은 해를 고른다 (후보 표를 json 에 남긴다). 높이 칸마다 가장 좋은 비율도 적는다 (층마다 되풀이되는 입면 탓에 높이가 한 층 어긋날 수 있다).
- 방법: 두 점구름을 0.1 m 칸으로 줄이고, 기준 점의 법선 (반경 0.5 m) 을 구한 뒤 점 → 면 ICP (가우스-뉴턴, Huber 무게 0.1 m).
  짝 거리 2.0 → 1.0 → 0.5 m 를 한 판으로 (단계마다 50번까지) s · θ 가 멈출 때까지 4판까지. 짝이 2,000개 미만이면 맞추지 않는다.
- 불확실성: (Jᵀ W J)⁻¹ σ² 의 표준오차 (점끼리 상관을 무시해 작게 나온다) 와, 겹친 점을 동 (가장 가까운 V-World 윤곽) 별로 하나씩 빼고 다시 맞춘 축척의 범위.
- 받아들이기 (accepted, 결과를 보기 전 2026-11-08 05:2x 에 정함): 짝 5,000개 이상 · 잔차 |r| 중앙값 0.2 m 이하 · 겹친 동 (겹친 점의 5 % 이상) 2개 이상 ·
  동 하나씩 빼기 축척 범위 0.03 이하. 한 벽만 겹치면 벽을 따라 미끄러지는 방향의 축척이 정해지지 않으니 동 2개를 요구한다.
- 축척 묶기 (2026-11-08 08:3x 에 더함, 거절만 늘린다): 조각 5 (겹친 동 113 하나) 의 후보 5개가 s 0.373 으로 무너졌다 — 조각을 줄이면 모든 점이 기준의 촘촘한 면 위에 앉아
  짝 1만 · |r| 0.16 m 로 앞의 두 기준을 넘는다 (겹친 동 기준이 막았다). 그래서 ICP 중 s 가 0.8–1.2 를 벗어나면 그 후보를 버리고 ('축척 발산'),
  받아들이려면 s 가 0.85–1.15 안이어야 한다 (훑는 범위 0.88–1.12 에 한 칸 여유). 동 빼기 맞춤이 하나라도 갈라지면 거절한다.
- GPS 대조 (2026-11-08 10:1x 에 더함, 거절만 늘린다): 조각 8 (2026-01-07 사진 13곳) 의 해가 위 조건을 모두 넘었지만 파노라마 자리를 12 m 옮겨
  GPS 와 중앙 11.8 m 어긋났다 (맞추기 전 2.8 m). 같은 날짜 사진 46곳은 조각 0 에서 GPS 와 중앙 1.8 m · p90 4.3 m 로 맞는다.
  그래서 맞춘 뒤 파노라마 자리 (work/sfm_full/aligned_<id>.npz) 와 GPS (stats.json 의 sel) 의 수평 거리 중앙값이 5 m 를 넘으면 거절한다.
  이름이 m<id> 가 아니거나 자리 파일이 없으면 (합성 시험) 이 대조를 건너뛴다.
- 결과 json: 조각마다 s, θ (°), t (m), c, 짝 수, 잔차, 겹친 동, 동 빼기 범위, 처음 자리, GPS 대조, accepted · reject_reasons.
"""
import itertools, json, os, re, sys
import numpy as np, open3d as o3d
from scipy.spatial import cKDTree
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'work')
ref_p, outp = sys.argv[1:3]
vw = json.load(open(os.path.join(D, 'vworld_outlines.json')))
cent = {k: np.asarray(v['rings'][0])[:, :2].mean(0) for k, v in vw['towers'].items()}


def load(p, vox=0.1):
    pc = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(np.load(p)['P'].astype(np.float64)))
    return pc.voxel_down_sample(vox)


ref = load(ref_p)
ref.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=0.5, max_nn=30))
R0 = np.asarray(ref.points); N0 = np.asarray(ref.normals); tree = cKDTree(R0)
print('기준 점', len(R0), flush=True)


S_DIV = (0.8, 1.2)      # ICP 중 이 밖으로 가면 그 후보는 버린다 (축척 발산)
S_ACC = (0.85, 1.15)    # 받아들이는 축척
GPS_MAX = 5.0           # 맞춘 뒤 파노라마 자리 ↔ GPS 수평 거리 중앙값의 상한 (m, 10:1x 에 더함)
SFM = os.path.abspath(os.environ.get('SV_SFM') or os.path.join(D, 'sfm_full'))   # SV_SFM (2026-11-09)
_st = os.path.join(SFM, 'stats.json')
SEL = {d['pid']: (d['x'], d['y']) for d in json.load(open(_st))['sel']} if os.path.exists(_st) else {}


def rz(th):
    return np.array([[np.cos(th), -np.sin(th), 0], [np.sin(th), np.cos(th), 0], [0, 0, 1]])


def gps_check(name, s, th, t, c):
    """맞춘 해가 파노라마 자리를 GPS 에서 얼마나 떼어 놓는지. 자리 파일이 없으면 None."""
    m = re.fullmatch(r'm(\d+)', name)
    ap = os.path.join(SFM, f'aligned_{m.group(1)}.npz') if m else None
    if not ap or not os.path.exists(ap):
        return None
    al = np.load(ap); C = al['pano_C'].astype(np.float64); pids = [str(p) for p in al['pano_pids']]
    if not all(p in SEL for p in pids):
        return None
    G = np.array([SEL[p] for p in pids])
    C1 = s * (C - c) @ rz(th).T + c + t
    d0 = np.linalg.norm(C[:, :2] - G, axis=1); d1 = np.linalg.norm(C1[:, :2] - G, axis=1)
    return {'panos': len(C), 'before_median_m': round(float(np.median(d0)), 2), 'after_median_m': round(float(np.median(d1)), 2),
            'after_max_m': round(float(d1.max()), 2), 'moved_median_m': round(float(np.median(np.linalg.norm(C1 - C, axis=1))), 2),
            'moved_z_median_m': round(float(np.median(C1[:, 2] - C[:, 2])), 2)}


def solve(P, x0=None, idx=None, passes=4):
    """P (n,3) → dict. idx 가 있으면 그 점만 쓴다. 실패하면 {'fail': 까닭, 's': 그때 s}.
    짝 거리 2.0 → 1.0 → 0.5 m 를 한 판으로 (단계마다 50번까지), s · θ 가 멈출 때까지 판을 4번까지 되풀이한다.
    (축척이 몇 % 틀리면 먼 점이 짝 거리 밖이라 한 판에 다 끌려오지 않는다 — 합성 시험 B 에서 확인)"""
    s, th, t = (1.0, 0.0, np.zeros(3)) if x0 is None else x0
    t = np.asarray(t, np.float64)
    Pk = P if idx is None else P[idx]
    c = Pk.mean(0)
    for ps in range(passes):
        s_prev, th_prev = s, th
        for dmax in (2.0, 1.0, 0.5):
            for it in range(50):
                Q = s * (Pk - c) @ rz(th).T + c + t
                d, j = tree.query(Q, distance_upper_bound=dmax, workers=4)
                k = np.isfinite(d)
                if k.sum() < 2000:
                    return {'fail': '짝 2,000 미만', 's': float(s)}
                q, x, n = Q[k], R0[j[k]], N0[j[k]]
                r = np.einsum('ij,ij->i', n, q - x)
                a = q - (c + t)
                J = np.c_[np.einsum('ij,ij->i', n, a), n[:, 1] * a[:, 0] - n[:, 0] * a[:, 1], n]   # ∂/∂s (상대), ∂/∂θ, ∂/∂t
                w = np.minimum(1.0, 0.1 / np.maximum(np.abs(r), 1e-9))                            # Huber
                H = J.T @ (J * w[:, None]); g = J.T @ (w * r)
                dx = -np.linalg.solve(H + 1e-9 * np.eye(5), g)
                s *= (1 + dx[0]); th += dx[1]; t = t + dx[2:]
                if not S_DIV[0] < s < S_DIV[1]:
                    return {'fail': '축척 발산', 's': float(s)}
                if np.abs(dx[0]) < 1e-6 and np.abs(dx[1]) < 1e-7 and np.abs(dx[2:]).max() < 1e-4:
                    break
        if abs(s - s_prev) < 1e-4 and abs(th - th_prev) < 1e-5:
            break
    sig2 = float(np.sum(w * r ** 2) / max(1, k.sum() - 5))
    cov = np.linalg.inv(H) * sig2
    return {'s': s, 'theta': th, 't': t, 'c': c, 'pairs': int(k.sum()), 'rms_m': float(np.sqrt(np.mean(r ** 2))),
            'median_abs_m': float(np.median(np.abs(r))), 'se': np.sqrt(np.diag(cov)), 'q': q, 'passes': ps + 1}


def coarse(P, n=6000, seed=0):
    """ICP 처음 자리 후보: 축척 s (0.88–1.12, 0.04 칸) 마다 0.5 m 안에 기준 점이 있는 점 비율이 가장 큰 (θ, t) 하나씩.
    s 마다 t 를 넓게 훑는다: θ = 0 에서 높이 ±8 m (1 m 칸) · 수평 ±4.5 m (1.5 m 칸) → θ ±5° (1° 칸) × t ±1 m (1 m 칸) → t ±0.5 m (0.5 m 칸).
    (s = 1 에서 찾은 t 둘레만 다듬으면 되풀이되는 입면에 걸린 엉뚱한 자리에서 못 빠져나온다 — 합성 시험 B · E.)
    축척 · 회전 중심은 조각 점 전체의 무게 중심 (solve 의 c). 높이 칸별 최고 비율 (s = 1, θ = 0) 도 돌려준다."""
    Sm = P[np.random.default_rng(seed).choice(len(P), min(n, len(P)), replace=False)]
    c = P.mean(0)

    def frac(s, th, t):
        d, _ = tree.query(s * (Sm - c) @ rz(th).T + c + t, distance_upper_bound=0.5, workers=4)
        return float(np.isfinite(d).mean())
    f0 = frac(1.0, 0.0, np.zeros(3)); cands = []; tz_best = {}
    for s in np.arange(0.88, 1.1201, 0.04):
        best = (-1.0, float(s), 0.0, np.zeros(3))
        for tz in np.arange(-8, 8.01, 1.0):
            for tx in np.arange(-4.5, 4.51, 1.5):
                for ty in np.arange(-4.5, 4.51, 1.5):
                    t = np.array([tx, ty, tz]); f = frac(s, 0.0, t)
                    if abs(s - 1) < 1e-9:
                        tz_best[round(float(tz), 1)] = max(tz_best.get(round(float(tz), 1), 0.0), f)
                    if f > best[0]:
                        best = (f, float(s), 0.0, t)
        tb = best[3]
        for th in np.radians(np.arange(-5, 5.01, 1.0)):
            for d in itertools.product((-1, 0, 1), repeat=3):
                t = tb + d; f = frac(s, th, t)
                if f > best[0]:
                    best = (f, float(s), th, t)
        _, _, thb, tb = best
        for d in itertools.product((-0.5, 0, 0.5), repeat=3):
            t = tb + d; f = frac(s, thb, t)
            if f > best[0]:
                best = (f, float(s), thb, t)
        cands.append(best)
    return cands, f0, tz_best


out = {'reference': os.path.relpath(ref_p, os.path.join(D, '..')), 'note': "p' = s R_z(θ)(p − c) + c + t. s > 1 이면 조각이 작았다 (층 간격 등 길이를 s 배 해야 한다).",
       'accept_rule': '짝 ≥ 5000 · |r| 중앙값 ≤ 0.2 m · 겹친 동 (≥ 5 %) ≥ 2 · 동 하나씩 빼기 축척 범위 ≤ 0.03 (결과 보기 전에 정함)'
                      ' + 축척 0.85–1.15 · ICP 중 0.8–1.2 밖은 버림 · 동 빼기 맞춤 갈라지면 거절 (08:3x 에 더함, 조각 5 가 0.373 으로 무너진 것을 보고; 거절만 늘린다)'
                      ' + 맞춘 뒤 파노라마 자리 ↔ GPS 거리 중앙값 ≤ 5 m (10:1x 에 더함, 조각 8 이 GPS 와 11.8 m 어긋난 것을 보고; 거절만 늘린다)', 'fragments': {}}
for spec in sys.argv[3:]:
    name, p = spec.split('=', 1)
    P = np.asarray(load(p).points)
    cands, f0, tzb = coarse(P)
    runs = [(cd, solve(P, (cd[1], cd[2], cd[3]))) for cd in cands]       # 후보마다 ICP → 0.5 m 안 짝이 가장 많은 것
    tab = [{'s0': round(cd[1], 2), 'frac0': round(cd[0], 4), 'theta0_deg': round(float(np.degrees(cd[2])), 1), 't0_m': np.round(cd[3], 2).tolist(),
            's': round(rr['s'], 4), 'pairs': rr.get('pairs', 0), 'median_abs_m': round(rr['median_abs_m'], 3) if 'median_abs_m' in rr else None,
            'fail': rr.get('fail')} for cd, rr in runs]
    cz = {'frac_within_0.5m_start': round(f0, 4), 'candidates': tab, 'best_frac_by_tz': {str(k): round(v, 4) for k, v in sorted(tzb.items())}}
    print(name, '후보', ' · '.join(f"s0 {t['s0']}→{t['s']} " + (t['fail'] if t['fail'] else f"짝 {t['pairs']}") for t in tab), flush=True)
    ok = [(cd, rr) for cd, rr in runs if 'fail' not in rr]
    if not ok:
        why0 = sorted({rr['fail'] for _, rr in runs})
        print(name, '맞춘 후보 없음 (' + ' · '.join(why0) + ') — 맞추지 않음', flush=True)
        out['fragments'][name] = {'pairs': 0, 'coarse': cz, 'accepted': False, 'reject_reasons': ['맞춘 후보 없음: ' + ' · '.join(why0)]}; continue
    cd, r = max(ok, key=lambda x: (x[1]['pairs'], -x[1]['median_abs_m']))
    cz['chosen_s0'] = round(cd[1], 2)
    # 겹친 점의 동 (가장 가까운 윤곽 중심) 별로 하나씩 빼고 다시
    Q = r['q']; names = list(cent); C = np.array([cent[k] for k in names])
    lab = np.array(names)[cKDTree(C).query(Q[:, :2])[1]]
    tw, cnt = np.unique(lab, return_counts=True)
    big = [k for k, n in zip(tw, cnt) if n >= 0.05 * len(Q)]
    lo, lo_fail = [], []
    if len(big) >= 2:
        Pl = np.array(names)[cKDTree(C).query(P[:, :2])[1]]
        for k in big:
            rr = solve(P, (r['s'], r['theta'], r['t']), idx=np.where(Pl != k)[0])
            if 'fail' in rr:
                lo_fail.append(str(k))
            else:
                lo.append((k, round(rr['s'], 4)))
    o = {'s': round(r['s'], 4), 'theta_deg': round(np.degrees(r['theta']), 3), 't_m': np.round(r['t'], 3).tolist(), 'c': np.round(r['c'], 2).tolist(),
         'pairs': r['pairs'], 'rms_m': round(r['rms_m'], 3), 'median_abs_m': round(r['median_abs_m'], 3), 'icp_passes': r['passes'],
         'se': {'s': round(float(r['se'][0]), 5), 'theta_deg': round(float(np.degrees(r['se'][1])), 4), 't_m': np.round(r['se'][2:], 4).tolist()},
         'overlap_towers': {str(k): int(n) for k, n in zip(tw, cnt) if n >= 0.02 * len(Q)},
         'leave_one_tower_out_s': dict(lo), 'leave_one_tower_out_range': round(max(v for _, v in lo) - min(v for _, v in lo), 4) if lo else None,
         'leave_one_tower_out_failed': lo_fail, 'big_towers': [str(k) for k in big], 'coarse': cz}
    g = gps_check(name, r['s'], r['theta'], r['t'], r['c'])
    if g:
        o['gps'] = g
    why = []
    if not S_ACC[0] <= o['s'] <= S_ACC[1]:
        why.append('축척 0.85–1.15 밖')
    if lo_fail:
        why.append('동 빼기 맞춤이 갈라짐')
    if o['pairs'] < 5000:
        why.append('짝 5,000 미만')
    if o['median_abs_m'] > 0.2:
        why.append('|r| 중앙값 0.2 m 초과')
    if len(big) < 2:
        why.append('겹친 동 2개 미만')
    elif not lo_fail and (o['leave_one_tower_out_range'] is None or o['leave_one_tower_out_range'] > 0.03):   # 갈라진 경우는 위에서 적었다
        why.append('동 빼기 축척 범위 0.03 초과')
    if g and g['after_median_m'] > GPS_MAX:
        why.append(f'GPS 와 {GPS_MAX:g} m 넘게 어긋남')
    o['accepted'] = not why; o['reject_reasons'] = why
    out['fragments'][name] = o
    print(name, json.dumps(o, ensure_ascii=False), flush=True)
os.makedirs(os.path.dirname(os.path.abspath(outp)), exist_ok=True)
json.dump(out, open(outp, 'w'), ensure_ascii=False, indent=1)
