"""15-10절: 땅 맞춤 (판 G) — 파노라마마다 땅 판의 길 표시 짝으로 수평 이동 · 방위를, 땅 면 높이 겹침으로 높이 · 기울기를 푼다 (내부 전용 자료).
사용: ~/apt-recon/venv/bin/python -I tools/ground_align.py <register 폴더> <바탕 판의 multi_topdown 폴더 (예: topdown_A)> [--base A] [--folds 5] [--with-scale] [--no-surface]
입력: 바탕 판 (--base) 의 poses.json 자세, multi_topdown 의 ground_gray4.npz · ground_z4.npz (바탕 판 자세 · 연직으로 만든 파노라마별 땅 판 밝기 · 높이, 4 cm) · meta.json
방법 [규칙]
1. 수평 (길 표시): ground_match.match_pairs 의 믿는 쌍의 안 짝 (두 땅 판에서 같은 길 표시, 고른 틀의 동 · 북 m).
   파노라마 k 마다 고른 틀에서 카메라 중심 c_k 둘레 2D 닮음 T_k(p) = c_k + s_k R(θ_k) (p − c_k) + t_k 를 둔다.
   잔차: 안 짝마다 T_a(p_a) − T_b(p_b) (σ 0.05 m, Huber). 사전: t ~ 0 ± 1 m, θ ~ 0 ± 2° (게이지도 이 사전이 잡는다).
   축척은 기본으로 풀지 않는다 (s = 1). 축척은 VGGT-Ω 깊이로 따로 재고 네이버 메시로 확인한 값이다. 두 곳 시험에서 축척까지 풀면
   짝 하나에 이동 · 축척이 섞여, 메시로는 맞던 파노라마의 축척을 3 % 바꿨다 (메시 거리 0.18 → 0.31 m). --with-scale 이면 log s ~ 0 ± 0.03 으로 푼다.
2. 높이 · 기울기 (땅 면): 카메라 12 m 안 쌍마다 두 파노라마 모두 2–8 m 안이고 두 땅 판이 모두 판판한 (4 cm 칸 기울기 < 0.3) 칸에서,
   높이 차 z_a − z_b 가 그 쌍 중앙에서 0.3 m 안인 칸을 300개까지 고른다.
   파노라마 k 마다 높이 dz_k 와 기울기 (a_x, a_y) 를 두고, z_a(p) + dz_a + a_a·(p − c_a) − z_b(p) − dz_b − a_b·(p − c_b) = 0 을 강건 최소제곱으로 푼다
   (σ 0.03 m, Huber, 사전 dz ~ 0 ± 0.5 m · 기울기 ~ 0 ± tan 3°). 길 표시는 높이 · 기울기를, 땅 면은 수평 · 방위를 거의 재지 못하므로 두 단계는 따로 푼다.
3. 3D 자세로 옮김: 고른 틀에서 카메라 중심 둘레로 기울기 회전 → 연직 둘레 회전 θ, 이동 (t_x, t_y, dz) → 판 G 의 회전 · 중심 · 축척.
   카메라 중심 둘레 기울기는 h 아래의 땅을 수평으로 (h·a_x, h·a_y) 만큼 민다 (h = 카메라 높이, 그 파노라마 땅 판의 2–4 m 고리 중앙으로 잼).
   그래서 이동에서 그만큼 빼 1 에서 맞춘 길 표시 자리를 지킨다 (8곳 시험: 빼지 않으면 다시 잰 밀림 0.026 → 0.155 m).
4. 검증: 쌍을 --folds 묶음으로 나눠, 한 묶음을 빼고 푼 해로 뺀 묶음 쌍의 밀림 (안 짝 잔차의 중앙 이동) · 높이 차 (칸 잔차의 중앙 절댓값) 를 잰다.
나오는 것: <register>/ground_align.json (해 · 전후 잔차 · 검증), poses.json 에 판 G 를 더하고, register.json 의 up_world 에 G (= 바탕 판) 를 더한다.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
import ground_match

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
RD, TD = sys.argv[1], sys.argv[2]
BASE = arg('--base', 'A'); FOLDS = arg('--folds', 5); SURF = '--no-surface' not in sys.argv
POS = json.load(open(os.path.join(RD, 'poses.json'))); REG = json.load(open(os.path.join(RD, 'register.json')))
META = json.load(open(os.path.join(TD, 'meta.json'))); assert META['var'] == BASE, (META['var'], BASE)
Rc = np.array(META['R_level'], float); C0 = np.array(POS[BASE][META['center']]['C'], float)
z = np.load(os.path.join(TD, 'ground_gray4.npz')); PIDS = [str(p) for p in z['_pids']]; CAM = {p: np.asarray(c, float)[:2] for p, c in zip(PIDS, z['_cams'])}
pairs, inl = ground_match.match_pairs(z)
print(f'쌍 {len(pairs)}, 믿는 쌍 {len(inl)}, 안 짝 {sum(len(a) for _, _, a, _ in inl)}', flush=True)
K = {p: i for i, p in enumerate(PIDS)}; N = len(PIDS)
SIG, ST, SA = 0.05, 1.0, math.radians(2.0)
SS = 0.03 if '--with-scale' in sys.argv else 1e-6
st = lambda v: dict(median_m=round(float(np.median(v)), 3), p90_m=round(float(np.percentile(v, 90)), 3), within_10cm=round(float(np.mean(np.array(v) < 0.10)), 3),
                    within_25cm=round(float(np.mean(np.array(v) < 0.25)), 3), n=len(v)) if len(v) else None
rng = np.random.default_rng(0)


# --- 1. 수평 (길 표시) ---
def T(x, k, P):
    tx, ty, th, rho = x[4 * k:4 * k + 4]; c = CAM[PIDS[k]]
    R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    return c + math.exp(rho) * (P - c) @ R.T + np.array([tx, ty])


def solve_xy(use):
    def fun(x):
        r = [np.concatenate([x[0::4] / ST, x[1::4] / ST, x[2::4] / SA, x[3::4] / SS])]
        for a, b, pa, pb in use:
            r.append(((T(x, K[a], pa) - T(x, K[b], pb)) / SIG).ravel())
        return np.concatenate(r)
    return least_squares(fun, np.zeros(4 * N), loss='huber', f_scale=1.0, x_scale='jac').x


pair_shift = lambda x, a, b, pa, pb: np.median(T(x, K[b], pb) - T(x, K[a], pa), axis=0)
x = solve_xy(inl)
before = [float(np.linalg.norm(np.median(pb - pa, axis=0))) for a, b, pa, pb in inl]
after = [float(np.linalg.norm(pair_shift(x, a, b, pa, pb))) for a, b, pa, pb in inl]
fold = rng.permutation(len(inl)) % FOLDS
held = []
for f_ in range(FOLDS):
    xf = solve_xy([m for m, g in zip(inl, fold) if g != f_])
    held += [float(np.linalg.norm(pair_shift(xf, *m))) for m, g in zip(inl, fold) if g == f_]
print('수평 — 맞춘 쌍 밀림 전 → 후:', st(before), '→', st(after), flush=True)
print('수평 — 뺀 쌍 검증:', st(held), flush=True)

# --- 2. 높이 · 기울기 (땅 면) ---
zz = np.load(os.path.join(TD, 'ground_z4.npz')) if SURF else None
SZ, SDZ, STL = 0.03, 0.5, math.tan(math.radians(3.0))
obs = []
if SURF:
    R4 = float(zz['_res']); x0 = float(zz['_x0']); y1 = float(zz['_y1']); h = zz[PIDS[0]].shape[0]
    yy, xx = np.mgrid[0:h, 0:h]; X4 = x0 + (xx + 0.5) * R4; Y4 = y1 - (yy + 0.5) * R4
    Z = {p: zz[p].astype(np.float64) for p in PIDS}
    flat = {}
    for p in PIDS:
        gy_, gx_ = np.gradient(Z[p]); flat[p] = np.hypot(gx_, gy_) / R4 < 0.3
    for a in range(N):
        for b in range(a + 1, N):
            pa, pb = PIDS[a], PIDS[b]; ca, cb = CAM[pa], CAM[pb]
            if np.linalg.norm(ca - cb) > 12:
                continue
            da = np.hypot(X4 - ca[0], Y4 - ca[1]); db = np.hypot(X4 - cb[0], Y4 - cb[1])
            m = (da > 2) & (da < 8) & (db > 2) & (db < 8) & flat[pa] & flat[pb] & np.isfinite(Z[pa]) & np.isfinite(Z[pb])
            if m.sum() < 500:
                continue
            dz = Z[pa][m] - Z[pb][m]; md = np.median(dz); k = np.flatnonzero(np.abs(dz - md) < 0.3)
            if len(k) < 300:
                continue
            k = rng.choice(k, 300, replace=False)
            P_ = np.stack([X4[m][k], Y4[m][k]], 1)
            obs.append((pa, pb, P_, Z[pa][m][k], Z[pb][m][k]))
    print(f'땅 면: 쌍 {len(obs)}', flush=True)


def zres(y, use):
    r = [y[0::3] / SDZ, y[1::3] / STL, y[2::3] / STL]
    for pa, pb, P_, za, zb in use:
        ia, ib = K[pa], K[pb]
        fa = za + y[3 * ia] + (P_ - CAM[pa]) @ y[3 * ia + 1:3 * ia + 3]; fb = zb + y[3 * ib] + (P_ - CAM[pb]) @ y[3 * ib + 1:3 * ib + 3]
        r.append((fa - fb) / SZ)
    return np.concatenate(r)


def solve_z(use):
    return least_squares(lambda y: zres(y, use), np.zeros(3 * N), loss='huber', f_scale=1.0).x if use else np.zeros(3 * N)


def pair_dz(y, pa, pb, P_, za, zb):
    ia, ib = K[pa], K[pb]
    return float(np.median(np.abs(za + y[3 * ia] + (P_ - CAM[pa]) @ y[3 * ia + 1:3 * ia + 3] - zb - y[3 * ib] - (P_ - CAM[pb]) @ y[3 * ib + 1:3 * ib + 3])))


yv = solve_z(obs)
zb_before = [pair_dz(np.zeros(3 * N), *o) for o in obs]; zb_after = [pair_dz(yv, *o) for o in obs]
zheld = []
if obs:
    zf = rng.permutation(len(obs)) % FOLDS
    for f_ in range(FOLDS):
        yf = solve_z([o for o, g in zip(obs, zf) if g != f_])
        zheld += [pair_dz(yf, *o) for o, g in zip(obs, zf) if g == f_]
    print('높이 — 맞춘 쌍 높이 차 전 → 후:', st(zb_before), '→', st(zb_after), flush=True)
    print('높이 — 뺀 쌍 검증:', st(zheld), flush=True)

corr = {p: dict(t_m=np.round(x[4 * k:4 * k + 2], 3).tolist(), t_abs_m=round(float(np.linalg.norm(x[4 * k:4 * k + 2])), 3),
                yaw_deg=round(math.degrees(x[4 * k + 2]), 3), scale=round(math.exp(x[4 * k + 3]), 4),
                dz_m=round(float(yv[3 * k]), 3), tilt_deg=round(math.degrees(math.atan(float(np.linalg.norm(yv[3 * k + 1:3 * k + 3])))), 3),
                matched=bool(any(p in (a, b) for a, b, _, _ in inl)), surface=bool(any(p in (o[0], o[1]) for o in obs))) for p, k in K.items()}
print('보정 (이동 m, 방위 °, 높이 m, 기울기 °):', {p[:6]: (c['t_abs_m'], c['yaw_deg'], c['dz_m'], c['tilt_deg']) for p, c in corr.items()}, flush=True)
# 판 G
POS['G'] = {}
for p, k in K.items():
    e = POS[BASE][p]; tx, ty, th, rho = x[4 * k:4 * k + 4]; dz, ax_, ay_ = yv[3 * k:3 * k + 3]
    Rz = np.array([[math.cos(th), -math.sin(th), 0], [math.sin(th), math.cos(th), 0], [0, 0, 1.0]])
    Rt = Rot.from_rotvec([ay_, -ax_, 0.0]).as_matrix()                # 수평 변위 (dx, dy) 에 높이 ax·dx + ay·dy 를 더하는 작은 기울기
    Rn = Rc.T @ Rz @ Rt @ Rc @ np.array(e['R_pano_to_world'], float)
    Cl = Rc @ (np.array(e['C'], float) - C0) + C0
    hk = 0.0
    if SURF:                                                            # 카메라 높이: 그 파노라마 땅 판의 2–4 m 고리 중앙
        dd_ = np.hypot(X4 - CAM[p][0], Y4 - CAM[p][1]); ring_ = (dd_ > 2) & (dd_ < 4) & np.isfinite(Z[p])
        hk = float(Cl[2] - np.median(Z[p][ring_])) if ring_.sum() > 100 else 2.4
        corr[p]['cam_h_m'] = round(hk, 3)
    sh_ = Rz[:2, :2] @ np.array([hk * ax_, hk * ay_])                  # 기울기가 땅을 미는 양 (방위 회전 뒤)
    Cn = np.array(e['C'], float) + Rc.T @ np.array([tx - sh_[0], ty - sh_[1], dz])
    assert np.allclose(Cl[:2], CAM[p], atol=1e-3), (p, Cl[:2], CAM[p])
    POS['G'][p] = dict(R_pano_to_world=np.round(Rn, 7).tolist(), C=np.round(Cn, 4).tolist(), scale=round(e['scale'] * math.exp(rho), 5), faces=e['faces'])
json.dump(POS, open(os.path.join(RD, 'poses.json'), 'w'), indent=0)
REG['up_world']['G'] = REG['up_world'][BASE]
json.dump(REG, open(os.path.join(RD, 'register.json'), 'w'), ensure_ascii=False, indent=1)
json.dump(dict(base=BASE, topdown=os.path.abspath(TD), pairs=len(pairs), reliable_pairs=len(inl), inliers=int(sum(len(a) for _, _, a, _ in inl)),
               xy=dict(fit_before=st(before), fit_after=st(after), held_out=st(held)),
               surface=dict(pairs=len(obs), fit_before=st(zb_before), fit_after=st(zb_after), held_out=st(zheld)) if SURF else None,
               folds=FOLDS, correction=corr,
               t_abs_median_m=round(float(np.median([c['t_abs_m'] for c in corr.values()])), 3),
               yaw_abs_median_deg=round(float(np.median([abs(c['yaw_deg']) for c in corr.values()])), 3),
               dz_abs_median_m=round(float(np.median([abs(c['dz_m']) for c in corr.values()])), 3),
               tilt_median_deg=round(float(np.median([c['tilt_deg'] for c in corr.values()])), 3),
               unmatched=[p for p, c in corr.items() if not c['matched']], per_pair=pairs),
          open(os.path.join(RD, 'ground_align.json'), 'w'), ensure_ascii=False, indent=1)
print(f'끝 → {RD}/ground_align.json · poses.json 에 판 G')
