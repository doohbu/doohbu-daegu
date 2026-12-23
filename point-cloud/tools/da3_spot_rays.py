"""15-4절: 회전 뷰 (예: 5° 간격 216장) 의 DA3 깊이를 광선마다 모아 합친다 → 점 (v5 좌표) · 점검 수치. 내부 전용 (사진 색 점).
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/da3_spot_rays.py <da3 폴더> <한 자리 colmap 텍스트 모델> <out npz>
      [--mask-root work/spot_SXE] [--cam-h 2.40] [--grid 2048] [--pair-max-deg 45] [--spread 0.05] [--min-n 3] [--mesh-pano 5_zHRfaM17xovyoDA4qsuw]
방법 [규칙]
1. 쓰는 화소: 큐브 면 SAM 3 가림판 (<mask-root>/cube_mask_ignore · cube_mask_sky, 면마다) 을 뷰 광선으로 옮겨 그 밖이고 깊이 > 0 인 화소.
2. 뷰마다 축척: 광축이 --pair-max-deg 안인 두 뷰마다 한 뷰의 점을 다른 뷰에 투영해 '그 뷰 깊이 ÷ 점 깊이' 의 로그 중앙을 잰다.
   뷰마다 로그 축척을 최소제곱으로 푼다 (평균 0). 광축 각 차 묶음별 화소 |로그 비| 중앙을 고치기 전 · 뒤로 남긴다.
3. 광선 격자 (등장방형 --grid × --grid/2): 격자 광선을 보는 뷰마다 그 뷰의 (축척 고친) 거리를 모은다.
   광선마다 거리의 중앙값과 퍼짐 (로그 거리의 중앙 절대 편차) 을 구한다. 표본이 --min-n 개 미만이거나 퍼짐이 --spread 넘으면 뺀다.
   뷰마다 다르게 본 곳 (깊이가 끊기는 가장자리의 떠 있는 점 · 움직인 것) 을 빼려는 것이다.
4. 절대 축척: 카메라 아래 땅 평면까지 거리를 --cam-h 로 맞춘다. 놓기: 한 자리 SfM 의 그 파노라마 면 회전 평균 · 면 중심.
5. 점검: 다른 날짜 파노라마 (--mesh-pano) 의 네이버 3D 메시까지 거리, 그 파노라마가 본 SfM 희소 점까지 거리 비.
6. 색은 큐브맵 원본에서 그 광선 방향으로 읽는다.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
dd, model, outp = sys.argv[1], sys.argv[2], sys.argv[3]
MROOT = arg('--mask-root', 'work/spot_SXE'); CAMH = arg('--cam-h', 2.40); GW = arg('--grid', 2048); PMAX = arg('--pair-max-deg', 45.0)
SPREAD = arg('--spread', 0.05); MINN = arg('--min-n', 3); MESHP = arg('--mesh-pano', '5_zHRfaM17xovyoDA4qsuw')
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
a = np.load(os.path.join(dd, 'da3.npz'))
D, RV, K = a['depth'].astype(np.float32), a['R_view'], a['K']
S, H, W = D.shape
PID = json.load(open(os.path.join(dd, 'da3_info.json')))['pano']
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}


def face_lookup(dirs, imgs, interp=False):
    """틀 방향 (N,3) → 면 그림 값 (면마다 imgs[f], 화소 모서리 기준)."""
    out = None
    done = np.zeros(len(dirs), bool)
    for f in cube.FACES:
        d = dirs @ FR[f].T
        ok = ~done & (d[:, 2] > 1e-6) & (np.abs(d[:, 0]) <= d[:, 2] * 1.0001) & (np.abs(d[:, 1]) <= d[:, 2] * 1.0001)
        if not ok.any():
            continue
        img = imgs[f]; Hh, Ww = img.shape[:2]
        u = (Ww / 2) * d[ok, 0] / d[ok, 2] + Ww / 2; v = (Hh / 2) * d[ok, 1] / d[ok, 2] + Hh / 2
        if out is None:
            out = np.zeros((len(dirs),) + img.shape[2:], img.dtype if not interp else np.float32)
        if interp:
            uu, vv = u - 0.5, v - 0.5
            x0 = np.clip(np.floor(uu).astype(int), 0, Ww - 2); y0 = np.clip(np.floor(vv).astype(int), 0, Hh - 2)
            ax = np.clip(uu - x0, 0, 1)[:, None]; ay = np.clip(vv - y0, 0, 1)[:, None]
            img = img.astype(np.float32)
            out[ok] = img[y0, x0] * (1 - ax) * (1 - ay) + img[y0, x0 + 1] * ax * (1 - ay) + img[y0 + 1, x0] * (1 - ax) * ay + img[y0 + 1, x0 + 1] * ax * ay
        else:
            out[ok] = img[np.clip(v.astype(int), 0, Hh - 1), np.clip(u.astype(int), 0, Ww - 1)]
        done |= ok
    return out


def load_masks(kind):
    return {f: (np.asarray(Image.open(os.path.join(MROOT, kind, f, PID + '.png'))) > 0) for f in cube.FACES}


IGN, SKY = load_masks('cube_mask_ignore'), load_masks('cube_mask_sky')
jj, ii = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
RAY = np.stack([(jj - K[0, 2]) / K[0, 0], (ii - K[1, 2]) / K[1, 1], np.ones_like(jj)], -1).reshape(-1, 3)
VAL = np.zeros((S, H, W), bool)
for i in range(S):
    dp = RAY @ RV[i]; dp /= np.linalg.norm(dp, axis=1, keepdims=True)
    VAL[i] = (~face_lookup(dp, IGN) & ~face_lookup(dp, SKY)).reshape(H, W) & (D[i] > 0)
AX = RV[:, 2, :]
print(f'뷰 {S}장 · 쓰는 화소 {VAL.mean() * 100:.1f} %', flush=True)


def project(j, X):
    x = X @ RV[j].T; z = x[:, 2]; ok = z > 1e-3; zs = np.where(ok, z, 1.0)
    u = K[0, 0] * x[:, 0] / zs + K[0, 2]; v = K[1, 1] * x[:, 1] / zs + K[1, 2]
    ok &= (u >= 0) & (u < W) & (v >= 0) & (v < H)
    return ok, u, v, z


# 2) 뷰마다 축척
cosmax = math.cos(math.radians(PMAX))
ST = max(6, W // 84); sub = np.zeros((H, W), bool); sub[::ST, ::ST] = True   # 504 px 는 6, 1008 px 는 12 화소 간격
eqs, bins = [], {}
for i in range(S):
    m = VAL[i] & sub
    X = (RAY.reshape(H, W, 3)[m] * D[i][m][:, None]) @ RV[i]
    for j in range(S):
        if i == j:
            continue
        cang = float(AX[i] @ AX[j])
        if cang < cosmax:
            continue
        ok, u, v, z = project(j, X)
        if ok.sum() < 100:
            continue
        uj, vj = u[ok].astype(int), v[ok].astype(int); g = VAL[j][vj, uj]
        if g.sum() < 100:
            continue
        lr = np.log(D[j][vj, uj][g] / z[ok][g])
        ang = math.degrees(math.acos(min(1.0, cang)))
        eqs.append((i, j, float(np.median(lr)), int(g.sum())))
        bins.setdefault(int(round(ang / 5.0)) * 5, []).append(lr[::4])
A = np.zeros((len(eqs) + 1, S)); b = np.zeros(len(eqs) + 1); w = np.ones(len(eqs) + 1)
for k, (i, j, m_, n) in enumerate(eqs):
    A[k, j] = 1; A[k, i] = -1; b[k] = -m_; w[k] = math.sqrt(n)
A[-1, :] = 1; w[-1] = 100.0
s = np.linalg.lstsq(A * w[:, None], b * w, rcond=None)[0]
SC = np.exp(s)
pair_abs = np.array([abs(e[2]) for e in eqs])
after_abs = np.array([abs(e[2] + s[e[1]] - s[e[0]]) for e in eqs])
by_angle = {}
for ang in sorted(bins):
    v_ = np.abs(np.concatenate(bins[ang]))
    by_angle[f'{ang}°'] = round(float(np.median(v_)), 4)
print(f'겹친 짝 {len(eqs)}개 · 짝별 축척 차 |로그| 중앙 {np.median(pair_abs):.4f} → 고친 뒤 {np.median(after_abs):.4f} · 뷰 축척 {SC.min():.3f} – {SC.max():.3f}', flush=True)
print('광축 각 차별 화소 |로그 비| 중앙 (고치기 전):', by_angle, flush=True)

# 3) 광선 격자에 모으기
GH = GW // 2
yaw = (np.arange(GW) + 0.5) / GW * 360.0 - 180.0; pit = 90.0 - (np.arange(GH) + 0.5) / GH * 180.0
YY, PP = np.meshgrid(np.radians(yaw), np.radians(pit))
G = np.stack([np.sin(YY) * np.cos(PP), np.cos(YY) * np.cos(PP), np.sin(PP)], -1).reshape(-1, 3)
ridx, rlog = [], []
cos_half = math.cos(math.radians(56.0))
for i in range(S):
    sel = np.flatnonzero(G @ AX[i] > cos_half)
    dv = G[sel] @ RV[i].T
    ok = dv[:, 2] > 1e-6
    u = K[0, 0] * dv[:, 0] / np.where(ok, dv[:, 2], 1) + K[0, 2]; v = K[1, 1] * dv[:, 1] / np.where(ok, dv[:, 2], 1) + K[1, 2]
    ok &= (u >= 0.5) & (u < W - 0.5) & (v >= 0.5) & (v < H - 0.5)
    sel, dv, u, v = sel[ok], dv[ok], u[ok], v[ok]
    ui, vi = u.astype(int), v.astype(int)
    g = VAL[i][vi, ui]
    sel, dv, ui, vi = sel[g], dv[g], ui[g], vi[g]
    r = D[i][vi, ui] * SC[i] / dv[:, 2]
    ridx.append(sel.astype(np.int32)); rlog.append(np.log(r).astype(np.float32))
ridx = np.concatenate(ridx); rlog = np.concatenate(rlog)
o = np.lexsort((rlog, ridx)); ridx, rlog = ridx[o], rlog[o]
st = np.flatnonzero(np.r_[True, ridx[1:] != ridx[:-1]]); n = np.diff(np.r_[st, len(ridx)])
med = rlog[st + (n - 1) // 2]
dev = np.abs(rlog - np.repeat(med, n))
o2 = np.lexsort((dev, np.repeat(np.arange(len(st)), n))); dev = dev[o2]
mad = dev[st + (n - 1) // 2]
rays = ridx[st]
keep = (n >= MINN) & (mad <= SPREAD)
print(f'광선 {GW}×{GH}: 표본 {len(rlog):,}개, 표본 있는 광선 {len(rays):,} (광선당 표본 중앙 {int(np.median(n))}), 퍼짐 중앙 {np.median(mad):.4f}, '
      f'남긴 광선 {int(keep.sum()):,} ({keep.mean() * 100:.1f} %)', flush=True)
Dir = G[rays[keep]]; R_ = np.exp(med[keep]); Np = n[keep]; Mp = mad[keep]

# 4) 절대 축척 (땅 평면)
X = Dir * R_[:, None]
hd = np.hypot(X[:, 0], X[:, 1])
cand = X[(X[:, 2] < -0.3 * hd) & (hd < 12) & (hd > 1.0)]
rng = np.random.default_rng(0); best, bn = None, 0
thr = 0.05 * np.median(np.abs(cand[:, 2]))
for _ in range(500):
    q = cand[rng.choice(len(cand), 3, replace=False)]
    nv = np.cross(q[1] - q[0], q[2] - q[0]); nn = np.linalg.norm(nv)
    if nn < 1e-9:
        continue
    nv /= nn
    if abs(nv[2]) < 0.95:
        continue
    inl = np.abs((cand - q[0]) @ nv) < thr
    if inl.sum() > bn:
        bn, best = int(inl.sum()), inl
Gi = cand[best]; c_ = Gi.mean(0); nv = np.linalg.svd(Gi - c_, full_matrices=False)[2][-1]; nv = nv if nv[2] > 0 else -nv
h_pred = abs(c_ @ nv); ABS = CAMH / h_pred
X *= ABS
dall = np.exp(med) * ABS
kept_by_dist = {}
for lo, hi in ((0, 10), (10, 25), (25, 50), (50, 1e9)):
    mk = (dall >= lo) & (dall < hi)
    kept_by_dist[f'{lo}–{hi if hi < 1e9 else "∞"} m'] = dict(rays=int(mk.sum()), kept=round(float(keep[mk].mean()), 3) if mk.any() else None,
                                                           spread_median=round(float(np.median(mad[mk])), 4) if mk.any() else None)
print('거리별 남긴 광선:', kept_by_dist, flush=True)
print(f'땅 평면 점 {bn:,}/{len(cand):,} · 예측 카메라 높이 {h_pred:.3f} → 축척 {ABS:.3f} · 기울기 {math.degrees(math.acos(abs(nv[2]))):.1f}°', flush=True)

# 5) 자세 (한 자리 SfM 텍스트 모델) · 점검
ims = {}
with open(os.path.join(model, 'images.txt')) as f:
    L = [l for l in f if not l.startswith('#')]
for k in range(0, len(L), 2):
    t = L[k].split()
    if len(t) < 10:
        continue
    qw, qx, qy, qz, tx, ty, tz = map(float, t[1:8])
    Rw = np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                   [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                   [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
    ims[int(t[0])] = (t[9], Rw, np.array([tx, ty, tz]))


def pano_pose(pid):
    Rs, Cs = [], []
    for nm, Rw, t in ims.values():
        face, p = nm.split('/')
        if p[:-4] == pid:
            Rs.append(Rw.T @ FR[face]); Cs.append(-Rw.T @ t)
    if not Rs:
        return None, None
    U, _, Vt = np.linalg.svd(np.sum(Rs, 0))
    return U @ Vt, np.mean(Cs, 0)


Rp, Cp = pano_pose(PID)
P = (X @ Rp.T + Cp).astype(np.float32)
faces = {f: np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', PID, f + '.jpg')).convert('RGB')) for f in cube.FACES}
Col = np.clip(face_lookup(Dir, faces, interp=True) + 0.5, 0, 255).astype(np.uint8)
dist = np.linalg.norm(X, axis=1)
chk = {}
mine = {iid for iid, (nm, _, _) in ims.items() if PID in nm}
P3 = []
with open(os.path.join(model, 'points3D.txt')) as f:
    for l in f:
        if l.startswith('#'):
            continue
        t = l.split()
        if mine & set(map(int, t[8:][0::2])):
            P3.append([float(x) for x in t[1:4]])
if P3:
    from scipy.spatial import cKDTree
    Xs = (np.array(P3) - Cp) @ Rp
    ds = np.linalg.norm(Xs, axis=1); us = Xs / ds[:, None]
    tr = cKDTree(Dir); dang, k_ = tr.query(us, k=1)
    okk = dang < 2 * math.radians(360.0 / GW)
    rat = ds[okk] / dist[k_[okk]]
    near = ds[okk] < 30
    chk['sfm_points'] = dict(n=int(okk.sum()), ratio_median=round(float(np.median(rat)), 3), ratio_within_30m_median=round(float(np.median(rat[near])), 3) if near.any() else None,
                             within_30m=int(near.sum()))
mp = os.path.join(R0, 'work', 'panos_all', MESHP, 'model.npz')
Rm5, Cm5 = pano_pose(MESHP)
if os.path.exists(mp) and Rm5 is not None:
    import open3d as o3d
    mz = np.load(mp); Vm = mz['vertices'].astype(np.float64)
    Vw = np.stack([-Vm[:, 0], Vm[:, 2], Vm[:, 1]], 1) @ Rm5.T + Cm5
    sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
    tm.vertex.positions = o3d.core.Tensor(Vw.astype(np.float32)); tm.triangle.indices = o3d.core.Tensor(mz['faces'].astype(np.int32)); sc.add_triangles(tm)
    sel = (dist > 2) & (dist < 25)
    dm = sc.compute_distance(o3d.core.Tensor(P[sel][::3])).numpy()
    chk['naver_mesh'] = dict(pano=MESHP, n=int(len(dm)), dist_median_m=round(float(np.median(dm)), 3),
                             within_0_5m=round(float((dm < 0.5).mean()), 3), within_1m=round(float((dm < 1.0).mean()), 3))
print('점검:', chk, flush=True)
np.savez_compressed(outp, P=P, C=Col)
# RGB-D (등장방형): 표본이 있는 모든 광선의 거리 (m) · 퍼짐 · 표본 수 · 남김 여부, 모든 광선의 색. 15-5절 비교용.
dep = np.full(GH * GW, np.nan, np.float32); dep[rays] = (np.exp(med) * ABS).astype(np.float32)
spr = np.full(GH * GW, np.nan, np.float32); spr[rays] = mad.astype(np.float32)
cnt = np.zeros(GH * GW, np.int16); cnt[rays] = np.minimum(n, 32767)
kp = np.zeros(GH * GW, bool); kp[rays[keep]] = True
colg = np.clip(face_lookup(G, faces, interp=True) + 0.5, 0, 255).astype(np.uint8)
np.savez_compressed(os.path.join(os.path.dirname(outp), 'rgbd.npz'), depth=dep.reshape(GH, GW), spread=spr.reshape(GH, GW), n=cnt.reshape(GH, GW),
                    keep=kp.reshape(GH, GW), color=colg.reshape(GH, GW, 3), Rp=Rp, Cp=Cp, abs_scale=ABS, grid=np.array([GW, GH]))
stats = dict(pano=PID, views=S, grid=[GW, GH], pairs=len(eqs), pair_logdiff_median_before=float(np.median(pair_abs)), pair_logdiff_median_after=float(np.median(after_abs)),
             view_scale_range=[float(SC.min()), float(SC.max())], pixel_logratio_by_axis_angle_before=by_angle,
             samples=int(len(rlog)), rays_with_samples=int(len(rays)), samples_per_ray_median=int(np.median(n)), spread_median=float(np.median(mad)),
             rays_kept=int(keep.sum()), rays_kept_share=float(keep.mean()), spread_max=SPREAD, min_n=MINN,
             ground_plane=dict(inliers=bn, h_pred=float(h_pred), abs_scale=float(ABS)), kept_by_distance=kept_by_dist, points=int(len(P)), checks=chk)
json.dump(stats, open(outp[:-4] + '.json', 'w'), ensure_ascii=False, indent=1)
print(f'점 {len(P):,}개 → {outp}')
