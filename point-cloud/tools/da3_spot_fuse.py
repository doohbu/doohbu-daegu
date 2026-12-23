"""15절: da3_spot.py 의 회전 뷰 깊이를 한 틀로 합친다 → 점 (v5 좌표) · 점검 수치. 내부 전용 (사진 색 점).
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/da3_spot_fuse.py <da3 폴더> <한 자리 colmap 텍스트 모델> <out npz> [--cam-h 2.40]
      [--mesh-pano 5_zHRfaM17xovyoDA4qsuw]
방법 [규칙]
1. 쓰는 화소: SAM 3 무시 가림판 (car · vehicle · person) 과 하늘 가림판 (sky) 밖이고 깊이가 0 보다 큰 화소.
2. 뷰끼리 축척: 광축이 90° 안인 두 뷰마다, 한 뷰의 점을 다른 뷰에 투영해 '그 뷰가 본 깊이 ÷ 점의 깊이' 의 로그 중앙값을 잰다.
   뷰마다 로그 축척 s 를 최소제곱으로 푼다 (s 의 평균 0). 고치기 전 · 뒤의 화소별 |로그 비| 중앙값을 남긴다.
3. 절대 축척: 내려다본 각 17° 넘고 수평 12 (예측 단위) 안의 점에 수평에 가까운 평면을 RANSAC 으로 맞춘다.
   카메라에서 그 평면까지 거리가 --cam-h (14절에서 희소 점으로 잰 2.40 m) 가 되게 늘인다.
4. 놓기: 한 자리 SfM (조각 0 에 맞춘 틀) 의 그 파노라마 면 회전 다섯을 평균해 '틀 → v5' 회전을 구하고, 면 중심을 카메라 자리로 쓴다.
5. 점검: (가) 그 파노라마가 본 SfM 희소 점까지 거리 ÷ DA3 거리, (나) 가까운 날짜 다른 파노라마 (--mesh-pano) 의 네이버 3D 메시까지 거리.
6. 점: 화소마다 광축이 가장 가까운 뷰 하나에서만 낸다 (겹친 곳 중복 없음).
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
dd, model, outp = sys.argv[1], sys.argv[2], sys.argv[3]
CAMH = arg('--cam-h', 2.40); MESHP = arg('--mesh-pano', '5_zHRfaM17xovyoDA4qsuw')
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
a = np.load(os.path.join(dd, 'da3.npz'))
D, RV, K, names, V = a['depth'].astype(np.float64), a['R_view'], a['K'], [str(n) for n in a['names']], a['views']
S, H, W = D.shape
PID = json.load(open(os.path.join(dd, 'da3_info.json')))['pano']


def mask(kind, nm):
    p = os.path.join(dd, kind, 'v', nm + '.png')
    return np.asarray(Image.open(p).resize((W, H), Image.NEAREST)) > 0 if os.path.exists(p) else np.zeros((H, W), bool)


IGN = np.stack([mask('mask_ignore', n) for n in names]); SKY = np.stack([mask('mask_sky', n) for n in names])
VAL = ~IGN & ~SKY & (D > 0)
jj, ii = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
RAY = np.stack([(jj - K[0, 2]) / K[0, 0], (ii - K[1, 2]) / K[1, 1], np.ones_like(jj)], -1)     # 카메라 z = 1
AX = RV[:, 2, :]                                                                               # 틀에서 뷰 광축


def pts(i, scale=1.0, m=None):
    X = (RAY * D[i][..., None] * scale) @ RV[i]                                             # 틀 좌표 (행 벡터: x Rᵀ ... = X_cam @ R)
    return X if m is None else X[m]


def project(j, X):
    x = X @ RV[j].T
    z = x[:, 2]; ok = z > 1e-3
    u = np.where(ok, K[0, 0] * x[:, 0] / np.where(ok, z, 1) + K[0, 2], -1); v = np.where(ok, K[1, 1] * x[:, 1] / np.where(ok, z, 1) + K[1, 2], -1)
    ok &= (u >= 0) & (u < W) & (v >= 0) & (v < H)
    return ok, u, v, z


# 2) 뷰끼리 축척
pairs = []
for i in range(S):
    for j in range(S):
        if i == j or AX[i] @ AX[j] < 0.0:
            continue
        m = VAL[i].copy(); m[::1, ::] &= True
        sel = np.zeros_like(m); sel[::3, ::3] = True; m &= sel
        X = pts(i, m=m)
        ok, u, v, z = project(j, X)
        if ok.sum() < 200:
            continue
        uj, vj = u[ok].astype(int), v[ok].astype(int)
        good = VAL[j][vj, uj]
        if good.sum() < 200:
            continue
        lr = np.log(D[j][vj, uj][good] / z[ok][good])
        pairs.append((i, j, float(np.median(lr)), int(good.sum()), lr))
A = np.zeros((len(pairs) + 1, S)); b = np.zeros(len(pairs) + 1); w = np.zeros(len(pairs) + 1)
for k, (i, j, m_, n, _) in enumerate(pairs):
    A[k, j] = 1; A[k, i] = -1; b[k] = -m_; w[k] = math.sqrt(n)
A[-1, :] = 1; b[-1] = 0; w[-1] = 100.0
s = np.linalg.lstsq(A * w[:, None], b * w, rcond=None)[0]
before = np.concatenate([np.abs(p[4]) for p in pairs])
after = np.concatenate([np.abs(p[4] + (s[p[1]] - s[p[0]])) for p in pairs])
pair_med = np.array([abs(p[2]) for p in pairs])
print(f'겹친 뷰 짝 {len(pairs)}개 · 짝별 축척 차 |로그| 중앙 {np.median(pair_med):.3f} (최대 {pair_med.max():.3f}) · 뷰 축척 범위 {np.exp(s.min()):.3f} – {np.exp(s.max()):.3f}')
print(f'화소별 깊이 어긋남 |로그 비| 중앙: 고치기 전 {np.median(before):.3f} → 뒤 {np.median(after):.3f} (90 % {np.percentile(before, 90):.3f} → {np.percentile(after, 90):.3f})')
SC = np.exp(s)

# 3) 절대 축척: 땅 평면 (카메라 아래)
G = []
for i in range(S):
    X = pts(i, SC[i], VAL[i])
    hd = np.hypot(X[:, 0], X[:, 1])
    k = (X[:, 2] < -0.3 * hd) & (hd < 12) & (hd > 1.0)
    G.append(X[k][::4])
G = np.concatenate(G); rng = np.random.default_rng(0); best, bn = None, 0
for _ in range(500):
    q = G[rng.choice(len(G), 3, replace=False)]
    n = np.cross(q[1] - q[0], q[2] - q[0]); nn = np.linalg.norm(n)
    if nn < 1e-9:
        continue
    n /= nn
    if abs(n[2]) < 0.95:
        continue
    inl = np.abs((G - q[0]) @ n) < 0.05 * np.median(np.abs(G[:, 2]))
    if inl.sum() > bn:
        bn, best = int(inl.sum()), inl
Gi = G[best]; c_ = Gi.mean(0); n = np.linalg.svd(Gi - c_, full_matrices=False)[2][-1]; n = n if n[2] > 0 else -n
h_pred = abs(c_ @ n)
ABS = CAMH / h_pred
tilt = math.degrees(math.acos(abs(n[2])))
print(f'땅 평면: 점 {bn}/{len(G)} · 예측 카메라 높이 {h_pred:.3f} → 축척 {ABS:.3f} (카메라 {CAMH} m) · 평면 기울기 {tilt:.1f}°')

# 4) 한 자리 SfM 에서 그 파노라마의 자세 (텍스트 모델)
ims, obs = {}, {}
with open(os.path.join(model, 'images.txt')) as f:
    lines = [l for l in f if not l.startswith('#')]
for k in range(0, len(lines), 2):
    t = lines[k].split()
    if len(t) < 10:
        continue
    iid, qw, qx, qy, qz, tx, ty, tz, cid, nm = int(t[0]), *map(float, t[1:8]), int(t[8]), t[9]
    Rw = np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                   [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                   [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
    ims[iid] = (nm, Rw, np.array([tx, ty, tz]))


def pano_pose(pid):
    Rs, Cs = [], []
    for iid, (nm, Rw, t) in ims.items():
        face, p = nm.split('/'); p = p[:-4]
        if p == pid:
            Rs.append(Rw.T @ cube.face_R(face, 0.0)); Cs.append(-Rw.T @ t)
    if not Rs:
        return None, None, None
    U, _, Vt = np.linalg.svd(np.sum(Rs, 0)); Rm = U @ Vt
    spread = max(math.degrees(math.acos(max(-1, min(1, (np.trace(Rm.T @ r) - 1) / 2)))) for r in Rs)
    return Rm, np.mean(Cs, 0), spread


Rp, Cp, sp = pano_pose(PID)
print(f'파노라마 자세: 중심 (v5) {np.round(Cp, 2)} · 면 회전끼리 최대 차 {sp:.2f}°')
# 5가) SfM 희소 점 (그 파노라마 면이 본 점)
mine = {iid for iid, (nm, _, _) in ims.items() if PID in nm}
P3 = []
with open(os.path.join(model, 'points3D.txt')) as f:
    for l in f:
        if l.startswith('#'):
            continue
        t = l.split(); tr = list(map(int, t[8:]))[0::2]
        if mine & set(tr):
            P3.append([float(x) for x in t[1:4]])
P3 = np.array(P3)
Xp = (P3 - Cp) @ Rp                                                                                 # v5 → 틀 (Rpᵀ (X − C))
ratios = []
for X in Xp:
    i = int(np.argmax(AX @ (X / np.linalg.norm(X))))
    ok, u, v, z = project(i, X[None])
    if ok[0] and VAL[i][int(v[0]), int(u[0])]:
        dz = D[i][int(v[0]), int(u[0])] * SC[i] * ABS
        ratios.append((np.linalg.norm(X), z[0] / dz))
ratios = np.array(ratios)
chk = {}
if len(ratios):
    near = ratios[:, 0] < 30
    chk['sfm_points'] = dict(n=int(len(ratios)), ratio_sfm_over_da3_median=round(float(np.median(ratios[:, 1])), 3),
                             ratio_iqr=[round(float(np.percentile(ratios[:, 1], 25)), 3), round(float(np.percentile(ratios[:, 1], 75)), 3)],
                             within_30m=int(near.sum()), ratio_within_30m_median=round(float(np.median(ratios[near, 1])), 3) if near.any() else None)
    print('SfM 점 ÷ DA3 거리:', chk['sfm_points'])

# 6) 점 (화소마다 광축이 가장 가까운 뷰 하나)
P, Cc, dist = [], [], []
for i in range(S):
    X = pts(i, SC[i] * ABS)
    dn = X / np.linalg.norm(X, axis=-1, keepdims=True)
    own = np.argmax(dn.reshape(-1, 3) @ AX.T, axis=1).reshape(H, W) == i
    m = VAL[i] & own
    Xm = X[m]; P.append(Xm @ Rp.T + Cp); Cc.append(V[i][m]); dist.append(np.linalg.norm(Xm, axis=1))
P = np.concatenate(P).astype(np.float32); Cc = np.concatenate(Cc).astype(np.uint8); dist = np.concatenate(dist)
# 5나) 네이버 3D 메시 (가까운 다른 날짜 파노라마)
mp = os.path.join(R0, 'work', 'panos_all', MESHP, 'model.npz')
Rm5, Cm5, _ = pano_pose(MESHP)
if os.path.exists(mp) and Rm5 is not None:
    import open3d as o3d
    mz = np.load(mp); Vm = mz['vertices'].astype(np.float64); Fm = mz['faces']
    Vp = np.stack([-Vm[:, 0], Vm[:, 2], Vm[:, 1]], 1)                                        # 메시 (−x 오른쪽 · y 위 · z 앞) → 틀 (x 오른쪽 · y 앞 · z 위)
    Vw = Vp @ Rm5.T + Cm5
    sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
    tm.vertex.positions = o3d.core.Tensor(Vw.astype(np.float32)); tm.triangle.indices = o3d.core.Tensor(Fm.astype(np.int32)); sc.add_triangles(tm)
    sel = (dist > 2) & (dist < 25)
    dm = sc.compute_distance(o3d.core.Tensor(P[sel][::5])).numpy()
    chk['naver_mesh'] = dict(pano=MESHP, center_gap_m=round(float(np.linalg.norm(Cm5 - Cp)), 2), n=int(len(dm)),
                             dist_median_m=round(float(np.median(dm)), 3), within_0_5m=round(float((dm < 0.5).mean()), 3), within_1m=round(float((dm < 1.0).mean()), 3))
    print('DA3 점 (2–25 m) → 네이버 메시 거리:', chk['naver_mesh'])
np.savez_compressed(outp, P=P, C=Cc)
st = dict(pano=PID, views=S, res=W, pairs=len(pairs), pair_scale_logdiff_median=float(np.median(pair_med)), view_scale_range=[float(np.exp(s.min())), float(np.exp(s.max()))],
          pixel_logratio_median_before=float(np.median(before)), pixel_logratio_median_after=float(np.median(after)),
          pixel_logratio_p90_before=float(np.percentile(before, 90)), pixel_logratio_p90_after=float(np.percentile(after, 90)),
          ground_plane=dict(inliers=bn, n=int(len(G)), h_pred=float(h_pred), abs_scale=float(ABS), tilt_deg=float(tilt)),
          pose=dict(center_v5=Cp.tolist(), face_rot_spread_deg=float(sp)), points=int(len(P)),
          ignored_share=float(IGN.mean()), sky_share=float(SKY.mean()), checks=chk)
json.dump(st, open(outp[:-4] + '.json', 'w'), ensure_ascii=False, indent=1)
print(f'점 {len(P):,}개 → {outp}')
