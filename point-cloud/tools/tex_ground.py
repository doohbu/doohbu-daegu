"""사진 입힌 땅 (14절): 거리뷰 사진을 땅 면에 투영해 위에서 본 땅 텍스처를 만든다 → 텍스처 GLB. 내부 전용 (사진에서 나온 텍스처다).
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/tex_ground.py <cams npz,…> <sparse npz,…> <out 폴더> [--texel 0.1] [--range 30]
      [--k 6] [--block 2.0] [--inlier 30] [--workers 10] [--margin 40] [--tile 2048] [--fill-area 12] [--bbox x0,y0,x1,y1] [--jpeg 88]
      [--near 15] [--mask-dir <dir>]

입력
- cams npz: tools/tex_cams.py 가 만든 카메라 (13절과 같다). 깊이 지도 · 사진은 그 MVS 작업 폴더의 것을 읽는다.
- sparse npz: tools/tex_sparse.py 가 내보낸 희소 SfM 점 (v5 좌표). 땅 높이를 잰다. cams npz 와 같은 순서 (같은 조각) 로 준다.
- 범위: v5 단지 경계 (scene.json info.boundary_parts) 를 감싼 상자에 --margin m 를 더한다. --bbox 를 주면 그 상자를 쓴다 (시험용).
- 동 윤곽: work/vworld_outlines.json 의 v5 동 26개. 동 자리에는 땅 화소를 두지 않는다.

까닭: 12절 MVS 깊이 지도에는 길바닥이 거의 없다 (큐브 옆면 아래 1/3 의 유효 깊이 0 %). 그래서 깊이로 땅 점을 되돌리지 않고,
땅 면을 따로 세운 뒤 사진을 거꾸로 투영한다. 깊이는 가림을 찾는 데만 쓴다.

방법 [규칙]
1. 땅 높이 G (1 m 칸)
   - 카메라 높이: 카메라 자리마다 수평 2.5–12 m 안 · 카메라보다 1.0–3.5 m 낮은 희소 점 (재투영 오차 2 px 미만 · 트랙 3 이상) 에
     기울기 14 ° 안의 평면을 RANSAC (0.08 m) 으로 맞춘다. 평면 점 40개 이상 · 비율 0.2 이상 · 높이 1.9–2.9 m 면 그 높이를 쓴다.
     못 잡은 자리는 30 m 안에서 잡은 자리의 중앙값, 그것도 없으면 그 조각의 중앙값을 쓴다.
   - 길잡이 면 Gc: 카메라 자리 높이 − 카메라 높이를 가우스 (σ 3 m) 정규화 합성곱으로 편다. 카메라에서 먼 칸은 가까운 칸 값이다.
   - 희소 점 가운데 재투영 오차 2 px 미만 · 트랙 3 이상 · Gc − 0.8 m – Gc + 0.5 m 안 · 카메라에서 30 m 안인 점을 쓴다.
   - 칸마다 그 높이의 25 분위 (점 3개 이상) → 3×3 중앙값 → 5 m 열기 (차 지붕 같은 좁은 혹 깎기) 로 Gs 를 잡는다.
   - G = (Gs 가우스 σ 1.5 m 합 + 0.02 × Gc) / (Gs 무게 합 + 0.02) 다. 희소 점이 있는 곳은 Gs, 없는 곳은 Gc 로 간다.
   - 카메라에서 15 m 넘게 먼 칸은 15 m 안 칸의 G 를 가우스 (σ 20 m) 로 편 면으로 옮겨 간다 (35 m 에서 다 옮김).
     가까운 칸 값으로 채우면 길마다 높이가 달라 먼 땅에 낭떠러지가 생긴다. 먼 땅은 사진이 없는 회색이다.
2. 사진마다 (병렬): 카메라에서 수평 --range m 안 · 동 윤곽 밖의 땅 화소 (--texel m) 를 사진에 투영한다.
   - 화소가 사진 안 (가장자리 8 px 안쪽) 에 들고, 카메라보다 0.3 m 넘게 낮아야 한다.
   - --near m 보다 먼 화소는 희소 점이 잰 칸 (1 m 칸에서 2칸 안) 이고 내려다본 각이 5° 이상일 때만 받는다.
     내려다본 각이 얕으면 땅 높이 오차가 수평으로 커진다 (오차 × 거리 / 카메라 높이).
   - 가림: 그 자리 깊이가 있으면, 화소 깊이보다 1.0 m + 깊이의 3 % 넘게 가까우면 가림이다. 넘게 멀면 땅 높이가 틀린 것으로 보고 뺀다.
     - 깊이가 없으면 8×8 칸 중앙 깊이 (유효 25 % 이상) 로 같은 가림 검사를 한다. 칸도 비면 받는다 (길바닥은 대개 깊이가 없다).
   - 점수 = cos²(시선과 연직 사이 각) / 거리 다. 깊이가 맞은 화소는 1, 깊이 없이 받은 화소는 0.7 을 곱한다.
   - --mask-dir 를 주면 그 폴더의 <면>/<pano>.png (tools/sam3_cars.py, SAM 3 '차' · '탈것') 의 흰 화소에 드는 땅 화소는 그 사진에서 받지 않는다.
     촬영 차 덮개 · 세운 차 · 버스가 땅에 찍히지 않게 한다. 가림판이 없는 사진은 가리지 않고 쓴다 (수를 센다).
3. 칸마다 점수 상위 --k 장을 남긴다. 고르는 규칙은 벽 (13절) 과 같다.
   - 후보 3장 이상이면 가운데 색에서 --inlier 넘게 벗어난 사진을 뺀다 (지나가는 차 · 사람처럼 사진마다 다른 것).
   - 남은 후보 중 점수 1등을 고른다. --block m 칸마다 가장 많이 고른 사진이 후보에 있으면 그 사진 색을 쓴다.
4. 빈 칸: 넓이 --fill-area m² 이하인 구멍 (차 밑 · 기둥 뒤) 은 OpenCV Telea 로 메운다. 나머지는 회색 (170) 이다.
5. 땅 메시: 약 1 m 격자, 높이 G. 동 자리도 남긴다 (덩어리 바닥이 땅보다 높을 때 뒤가 비어 보이지 않게). 텍스처는 --tile 화소마다 한 장 (JPEG) 이다.
6. CPU 가 90 °C 이상이면 새 사진을 넘기지 않고, 75 °C 아래로 식으면 잇는다.

나오는 것 (<out>/)
- ground.glb: 땅 타일 (사진 텍스처). v5 좌표 그대로 (x 동 · y 북 · z 위).
- tex/ground_r<행>c<열>.jpg, cover.png (흰 = 사진, 회색 = 메운 구멍, 검정 = 빈 칸), overview.jpg (1/8 크기).
- ground_height.npz: G, Gc, Gs (희소 점 칸), 격자 원점.
- bases.json: 동마다 사진 틀의 바닥 높이 {동: z} (tools/tex_massing.py --bases 에 준다).
  - 윤곽 밖 1–5 m 띠 가운데 카메라 자리 15 m 안 1 m 칸이 10개 이상이면 그 칸 G 의 중앙값이다 (잰 동).
  - 아니면 잰 동 4개의 (잰 바닥 − v5 바닥) 을 거리 제곱 역수로 섞어 v5 바닥에 더한다 [추정].
- stats.json: 덮임 (단지 안 · 밖, 카메라 거리별), 두 사진 이상 본 비율, 1 · 2등 색 차, 고른 화소의 거리,
  희소 점으로 잰 카메라 높이, 동 바닥 (사진 틀) ↔ v5 바닥, 수직 뷰 사진 면 비율.
"""
import json, math, os, sys, threading, time
import multiprocessing as mp
import numpy as np
from PIL import Image, ImageDraw
import cv2
import trimesh
import trimesh.exchange.gltf as tgl
from scipy import ndimage
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.abspath(os.path.join(HERE, '..', 'work'))
V5 = '/home/doohbu/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json'
arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
camp, sparsep, out = sys.argv[1], sys.argv[2], sys.argv[3]
TEX = arg('--texel', 0.1); RNG = arg('--range', 30.0); KTOP = arg('--k', 6); BLK = arg('--block', 2.0); INL = arg('--inlier', 30.0)
NW = arg('--workers', 10); MARG = arg('--margin', 40.0); TILE = arg('--tile', 2048); FILLA = arg('--fill-area', 12.0); JQ = arg('--jpeg', 88)
NEAR = arg('--near', 15.0)
MASKD = arg('--mask-dir', '')
GS, GRAY, MARGIN_PX = 1.0, 170, 8
RT = int(round(GS / TEX))
os.makedirs(os.path.join(out, 'tex'), exist_ok=True)
T_START = time.time()


def log(*a):
    print(f'[{time.time() - T_START:6.0f}초]', *a, flush=True)


def read_depth(p):
    with open(p, 'rb') as f:
        hdr, n = b'', 0
        while n < 3:
            ch = f.read(1); hdr += ch; n += ch == b'&'
        wd, ht, nc = (int(x) for x in hdr.decode().strip('&').split('&'))
        D = np.fromfile(f, np.float32)
    return D.reshape(nc, ht, wd)[0]


def coarse_depth(D, b=8):
    """가림 검사용: b×b 칸마다 (유효 깊이 중앙값, 유효 비율)."""
    h, w = D.shape[0] // b, D.shape[1] // b
    blk = D[:h * b, :w * b].reshape(h, b, w, b).transpose(0, 2, 1, 3).reshape(h, w, b * b)
    ok = blk > 0
    return np.nanmedian(np.where(ok, blk, np.nan), axis=2), ok.mean(2)


def bilinear(img, x, y):
    x0 = np.clip(np.floor(x).astype(np.int32), 0, img.shape[1] - 2); y0 = np.clip(np.floor(y).astype(np.int32), 0, img.shape[0] - 2)
    fx = np.clip(x - x0, 0, 1).astype(np.float32)[:, None]; fy = np.clip(y - y0, 0, 1).astype(np.float32)[:, None]
    a = img[y0, x0].astype(np.float32); b = img[y0, x0 + 1].astype(np.float32)
    c = img[y0 + 1, x0].astype(np.float32); d = img[y0 + 1, x0 + 1].astype(np.float32)
    return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy


def nanmed(A, s=3):
    h = s // 2; pad = np.pad(A, h, constant_values=np.nan)
    stk = np.stack([pad[i:i + A.shape[0], j:j + A.shape[1]] for i in range(s) for j in range(s)])
    return np.where(np.isfinite(A), np.nanmedian(stk, 0), np.nan)


# 0) 범위 · 격자 (텍스처 칸 = 1 m 칸을 RT×RT 로 나눈 것, 0행 = 북쪽)
v5 = json.load(open(V5)); info = {t['name']: t for t in v5['info']['towers']}
parts = [np.asarray(p, float)[:, :2] for p in v5['info']['boundary_parts']]
if '--bbox' in sys.argv:
    bx0, by0, bx1, by1 = (float(v) for v in sys.argv[sys.argv.index('--bbox') + 1].split(','))
else:
    allb = np.concatenate(parts); (bx0, by0), (bx1, by1) = allb.min(0) - MARG, allb.max(0) + MARG
X0, Y1 = math.floor(bx0), math.ceil(by1)
NXg, NYg = int(math.ceil(bx1 - X0)), int(math.ceil(Y1 - by0))
NX, NY = NXg * RT, NYg * RT
log(f'범위 x {X0} – {X0 + NXg} · y {Y1 - NYg} – {Y1} m, 텍스처 {NX} × {NY} ({TEX} m)')


def cell1(x, y):
    return np.clip(((Y1 - y) // GS).astype(np.int64), 0, NYg - 1), np.clip(((x - X0) // GS).astype(np.int64), 0, NXg - 1)


def glook(A, x, y):
    fx = (x - X0) / GS - 0.5; fy = (Y1 - y) / GS - 0.5
    j0 = np.clip(np.floor(fx).astype(np.int64), 0, A.shape[1] - 2); i0 = np.clip(np.floor(fy).astype(np.int64), 0, A.shape[0] - 2)
    ax = np.clip(fx - j0, 0, 1); ay = np.clip(fy - i0, 0, 1)
    return A[i0, j0] * (1 - ax) * (1 - ay) + A[i0, j0 + 1] * ax * (1 - ay) + A[i0 + 1, j0] * (1 - ax) * ay + A[i0 + 1, j0 + 1] * ax * ay


# 1) 카메라
SETS = []
for p_ in camp.split(','):
    f_ = np.load(p_); SETS.append({k: f_[k] for k in f_.files})
JOBS = [(si, ci) for si, cs in enumerate(SETS) for ci in range(len(cs['name']))
        if X0 - RNG <= cs['C'][ci][0] <= X0 + NXg + RNG and Y1 - NYg - RNG <= cs['C'][ci][1] <= Y1 + RNG]

# 2) 땅 높이: 카메라 높이 (희소 점 평면) → 길잡이 면 Gc → 희소 점 Gs → G
SPS = [np.load(p_) for p_ in sparsep.split(',')]
assert len(SPS) == len(SETS), 'sparse npz 는 cams npz 와 같은 수 · 같은 순서로 준다'
_rng = np.random.default_rng(0)


def road_plane(Q, it=300, tol=0.08):
    best, bn = None, 0
    for _ in range(it):
        s3 = Q[_rng.choice(len(Q), 3, replace=False)]
        nv_ = np.cross(s3[1] - s3[0], s3[2] - s3[0]); nn = np.linalg.norm(nv_)
        if nn < 1e-6:
            continue
        nv_ /= nn
        if abs(nv_[2]) < 0.97:
            continue
        inl = np.abs((Q - s3[0]) @ nv_) < tol; c_ = int(inl.sum())
        if c_ > bn:
            bn, best = c_, inl
    return best, bn


CU, HU, HOK = [], [], []
for si, (cs, sp) in enumerate(zip(SETS, SPS)):
    Pq = sp['P'].astype(np.float64)[(sp['err'] < 2.0) & (sp['tlen'] >= 3)]
    tr = cKDTree(Pq[:, :2])
    Cu = np.unique(np.round(cs['C'], 3), axis=0)
    h = np.full(len(Cu), np.nan)
    for i, cc in enumerate(Cu):
        idx = tr.query_ball_point(cc[:2], 12.0)
        if len(idx) < 40:
            continue
        q = Pq[idx]; hd_ = np.hypot(q[:, 0] - cc[0], q[:, 1] - cc[1]); dz_ = cc[2] - q[:, 2]
        q = q[(hd_ > 2.5) & (dz_ > 1.0) & (dz_ < 3.5)]
        if len(q) < 40:
            continue
        inl, bn = road_plane(q)
        if inl is None or bn < 40 or bn / len(q) < 0.2:
            continue
        A_ = np.c_[q[inl, 0] - cc[0], q[inl, 1] - cc[1], np.ones(bn)]
        coef = np.linalg.lstsq(A_, q[inl, 2], rcond=None)[0]
        if 1.9 <= cc[2] - coef[2] <= 2.9:
            h[i] = cc[2] - coef[2]
    ok_ = np.isfinite(h)
    HOK.append(dict(set=si, positions=len(Cu), measured=int(ok_.sum()), median=round(float(np.median(h[ok_])), 3) if ok_.any() else None,
                    iqr=[round(float(np.percentile(h[ok_], 25)), 3), round(float(np.percentile(h[ok_], 75)), 3)] if ok_.any() else None))
    if ok_.any():
        trc = cKDTree(Cu[ok_, :2]); med_all = float(np.median(h[ok_]))
        for i in np.flatnonzero(~ok_):
            nb = trc.query_ball_point(Cu[i, :2], 30.0)
            h[i] = float(np.median(h[ok_][nb])) if nb else med_all
    else:
        h[:] = 2.38
    CU.append(Cu); HU.append(h)
CU, HU = np.concatenate(CU), np.concatenate(HU)
log('카메라 높이 (희소 점 길 평면):', HOK)
ci_, cj_ = cell1(CU[:, 0], CU[:, 1])
inb = (CU[:, 0] >= X0) & (CU[:, 0] < X0 + NXg) & (CU[:, 1] <= Y1) & (CU[:, 1] > Y1 - NYg)
num = np.zeros((NYg, NXg)); den = np.zeros((NYg, NXg))
np.add.at(num, (ci_[inb], cj_[inb]), CU[inb, 2] - HU[inb]); np.add.at(den, (ci_[inb], cj_[inb]), 1.0)
numf, denf = ndimage.gaussian_filter(num, 3.0), ndimage.gaussian_filter(den, 3.0)
Gc = np.where(denf > 1e-3, numf / np.maximum(denf, 1e-12), np.nan)
Gc = Gc[tuple(ndimage.distance_transform_edt(~np.isfinite(Gc), return_distances=False, return_indices=True))]
camg = np.zeros((NYg, NXg), bool); camg[ci_[inb], cj_[inb]] = True
DCAM = ndimage.distance_transform_edt(~camg) * GS      # 1 m 칸에서 가장 가까운 카메라 자리까지 (m)
SP = np.concatenate([np.load(p_)['P'] for p_ in sparsep.split(',')]).astype(np.float64)
ER = np.concatenate([np.load(p_)['err'] for p_ in sparsep.split(',')]); TL = np.concatenate([np.load(p_)['tlen'] for p_ in sparsep.split(',')])
k = (ER < 2.0) & (TL >= 3) & (SP[:, 0] >= X0) & (SP[:, 0] < X0 + NXg) & (SP[:, 1] <= Y1) & (SP[:, 1] > Y1 - NYg)
SP = SP[k]
si_, sj_ = cell1(SP[:, 0], SP[:, 1])
dzc = SP[:, 2] - Gc[si_, sj_]
k = (dzc > -0.8) & (dzc < 0.5) & (DCAM[si_, sj_] <= 30)
SP, si_, sj_ = SP[k], si_[k], sj_[k]
gcode = si_ * NXg + sj_
o = np.lexsort((SP[:, 2], gcode)); gs_, zs = gcode[o], SP[o, 2]
st = np.flatnonzero(np.r_[True, gs_[1:] != gs_[:-1]]); n = np.diff(np.r_[st, len(gs_)]); ok = n >= 3
Gs0 = np.full(NYg * NXg, np.nan); Gs0[gs_[st[ok]]] = zs[st[ok] + (0.25 * (n[ok] - 1)).astype(np.int64)]
Gs0 = Gs0.reshape(NYg, NXg)
Gs1 = nanmed(Gs0)
val = np.isfinite(Gs1)
er = ndimage.minimum_filter(np.where(val, Gs1, np.inf), size=5, mode='nearest')
op = ndimage.maximum_filter(np.where(np.isfinite(er), er, -np.inf), size=5, mode='nearest')
Gs = np.where(val & np.isfinite(op), np.minimum(Gs1, op), np.nan)
SMEAS = np.isfinite(Gs)
ws_ = ndimage.gaussian_filter(SMEAS.astype(float), 1.5); vs_ = ndimage.gaussian_filter(np.where(SMEAS, Gs, 0.0), 1.5)
G = (vs_ + 0.02 * Gc) / (ws_ + 0.02)
NEARM = DCAM <= 15
_num, _den = ndimage.gaussian_filter(np.where(NEARM, G, 0.0), 20.0), ndimage.gaussian_filter(NEARM.astype(float), 20.0)
Gfar = np.where(_den > 1e-6, _num / np.maximum(_den, 1e-12), np.nan)
Gfar = Gfar[tuple(ndimage.distance_transform_edt(~np.isfinite(Gfar), return_distances=False, return_indices=True))]
_w = np.clip((DCAM - 15.0) / 20.0, 0, 1)
G = (1 - _w) * G + _w * Gfar
SUP = ndimage.binary_dilation(SMEAS, iterations=2)    # 먼 화소를 받는 칸 (희소 점이 잰 칸에서 2칸 안)
log(f'땅 높이: 희소 점 {len(SP):,}개, 잰 1 m 칸 {SMEAS.sum():,}개 (카메라 30 m 안 칸의 {SMEAS.sum() / max(1, (DCAM <= 30).sum()) * 100:.0f} %), '
    f'G − Gc 중앙 {np.median((G - Gc)[DCAM <= 30]):.2f} m')
del SP, gcode, o, gs_, zs

# 3) 동 윤곽 · 단지 경계 (텍스처 칸 해상도)
OL = json.load(open(os.path.join(WORK, 'vworld_outlines.json')))['towers']
TW = sorted(k_ for k_ in OL if k_ in info)


def raster(polys):
    im = Image.new('L', (NX, NY), 0); dr = ImageDraw.Draw(im)
    for ring, fillv in polys:
        pts = [((x - X0) / TEX, (Y1 - y) / TEX) for x, y in np.asarray(ring, float)[:, :2]]
        if len(pts) >= 3:
            dr.polygon(pts, fill=fillv)
    return np.asarray(im) > 0


FP = raster([(r, 255 if i == 0 else 0) for k_ in TW for i, r in enumerate(OL[k_]['rings'])])
INSIDE = raster([(p, 255) for p in parts])

# 4) 사진마다 땅 화소 투영 (병렬)
RUN = mp.Event(); RUN.set()
RPX = int(math.ceil(RNG / TEX))


def splat(g):
    si, ci = JOBS[g]
    nmask, miss = 0, 0
    while not RUN.is_set():
        time.sleep(1.0)
    cs = SETS[si]
    C = cs['C'][ci]; fx, fy, cx, cy, Wd, Ht = cs['K'][ci]; R, t = cs['R'][ci], cs['t'][ci]; M, T, Minv = cs['M'], cs['T'], cs['Minv']
    sM = abs(np.linalg.det(M)) ** (1 / 3)
    ax_ = (M @ (R.T @ np.array([0.0, 0.0, 1.0])))[:2]; ax_ /= max(1e-9, np.linalg.norm(ax_))
    ic, jc = int((Y1 - C[1]) / TEX), int((C[0] - X0) / TEX)
    r0, r1, q0, q1 = max(0, ic - RPX), min(NY, ic + RPX + 1), max(0, jc - RPX), min(NX, jc + RPX + 1)
    if r0 >= r1 or q0 >= q1:
        return g, None, (nmask, miss)
    rr, qq = np.mgrid[r0:r1, q0:q1]
    rr, qq = rr.ravel(), qq.ravel()
    x = X0 + (qq + 0.5) * TEX; y = Y1 - (rr + 0.5) * TEX
    dx, dy = x - C[0], y - C[1]; hd = np.hypot(dx, dy)
    k = (hd < RNG) & (hd > 0.3) & ((dx * ax_[0] + dy * ax_[1]) > 0.55 * hd) & ~FP[rr, qq]
    if not k.any():
        return g, None, (nmask, miss)
    rr, qq, x, y, hd = rr[k], qq[k], x[k], y[k], hd[k]
    z = glook(G, x, y)
    k = (C[2] - z) > 0.3
    far = hd > NEAR
    if far.any():
        k &= ~far | (SUP[rr // RT, qq // RT] & ((C[2] - z) > 0.0875 * hd))
    rr, qq, x, y, z, hd = rr[k], qq[k], x[k], y[k], z[k], hd[k]
    X = np.c_[x, y, z]
    xc = ((X - T) @ Minv.T) @ R.T + t
    zc = xc[:, 2]; k = zc > 0.5
    zs_ = np.where(k, zc, 1.0)
    u = fx * xc[:, 0] / zs_ + cx; v = fy * xc[:, 1] / zs_ + cy
    k &= (u >= MARGIN_PX) & (u <= Wd - MARGIN_PX) & (v >= MARGIN_PX) & (v <= Ht - MARGIN_PX)
    if not k.any():
        return g, None, (nmask, miss)
    rr, qq, X, zc, u, v, hd = rr[k], qq[k], X[k], zc[k], u[k], v[k], hd[k]
    ws = str(cs['ws_dirs'][cs['ws'][ci]]); nm = str(cs['name'][ci])
    nmask, miss = 0, 0
    if MASKD:
        mp_ = os.path.join(MASKD, nm[:-4] + '.png')
        if os.path.exists(mp_):
            mk = np.asarray(Image.open(mp_)) > 0
            s_ = mk.shape[1] / Wd
            bad = mk[np.clip((v * s_).astype(np.int32), 0, mk.shape[0] - 1), np.clip((u * s_).astype(np.int32), 0, mk.shape[1] - 1)]
            nmask = int(bad.sum())
            if nmask:
                keep = ~bad
                rr, qq, X, zc, u, v, hd = rr[keep], qq[keep], X[keep], zc[keep], u[keep], v[keep], hd[keep]
                if not len(rr):
                    return g, None, (nmask, miss)
        else:
            miss = 1
    D = read_depth(os.path.join(ws, 'stereo', 'depth_maps', nm + '.geometric.bin'))
    sd = D.shape[1] / Wd
    ri = np.clip((v * sd).astype(np.int32), 0, D.shape[0] - 1); qi = np.clip((u * sd).astype(np.int32), 0, D.shape[1] - 1)
    d = D[ri, qi]
    tol = (1.0 + 0.03 * zc * sM) / sM
    tier = np.zeros(len(d), np.int8)
    has = d > 0
    tier[has & (np.abs(d - zc) < tol)] = 1
    hole = ~has
    if hole.any():
        dc, fr = coarse_depth(D)
        bi = np.clip(ri // 8, 0, dc.shape[0] - 1); bq = np.clip(qi // 8, 0, dc.shape[1] - 1)
        dcv, frv = dc[bi, bq], fr[bi, bq]
        occl = (frv >= 0.25) & np.isfinite(dcv) & (np.nan_to_num(dcv, nan=1e9) < zc - tol)
        tier[hole & ~occl] = 2
    sel = tier > 0
    if not sel.any():
        return g, None, (nmask, miss)
    rr, qq, X, u, v, tier = rr[sel], qq[sel], X[sel], u[sel], v[sel], tier[sel]
    img = np.asarray(Image.open(os.path.join(ws, 'images', nm)).convert('RGB'))
    col = np.clip(bilinear(img, u - 0.5, v - 0.5) + 0.5, 0, 255).astype(np.uint8)
    dv = X - C; dist = np.linalg.norm(dv, axis=1)
    cosv = np.clip(-dv[:, 2] / dist, 0, 1)
    sc = (cosv * cosv / dist * np.where(tier == 1, 1.0, 0.7)).astype(np.float32)
    return g, (rr.astype(np.int64) * NX + qq, col, sc, dist.astype(np.float16), int((tier == 1).sum())), (nmask, miss)


TMAX, DONE = [0.0], [False]


def thermo():
    z = next((zz for zz in (f'/sys/class/thermal/{d}' for d in os.listdir('/sys/class/thermal') if d.startswith('thermal_zone'))
              if open(zz + '/type').read().strip() == 'x86_pkg_temp'), None)
    while z and not DONE[0]:
        tc = int(open(z + '/temp').read()) / 1000; TMAX[0] = max(TMAX[0], tc)
        if tc >= 90 and RUN.is_set():
            RUN.clear(); log(f'CPU {tc:.0f} °C — 멈춤')
        elif tc <= 75 and not RUN.is_set():
            RUN.set(); log(f'CPU {tc:.0f} °C — 이어감')
        time.sleep(5)


if __name__ == '__main__':
    NC = NX * NY
    log(f'카메라 {len(JOBS)}장 (범위 안), 일꾼 {NW}')
    with mp.get_context('fork').Pool(NW) as pool:
        threading.Thread(target=thermo, daemon=True).start()   # 일꾼을 띄운 뒤에 시작한다 (fork 때 실 잠금이 넘어가지 않게)
        S = np.full((NC, KTOP), -1.0, np.float32); CI = np.full((NC, KTOP), -1, np.int32)
        COL = np.zeros((NC, KTOP, 3), np.uint8); DM = np.zeros((NC, KTOP), np.float16)
        used, nrec, ntier1, nmasked, nmiss = 0, 0, 0, 0, 0
        for n_, (g, rec, ms) in enumerate(pool.imap_unordered(splat, range(len(JOBS)), chunksize=4)):
            nmasked += ms[0]; nmiss += ms[1]
            if rec is not None:
                cell, rgb, scm, dm, t1 = rec
                Sc = S[cell]; j = np.argmin(Sc, axis=1); upd = scm > Sc[np.arange(len(cell)), j]
                c_, j_ = cell[upd], j[upd]
                S[c_, j_] = scm[upd]; CI[c_, j_] = g; COL[c_, j_] = rgb[upd]; DM[c_, j_] = dm[upd]
                used += 1; nrec += len(cell); ntier1 += t1
            if n_ % 300 == 299:
                log(f'사진 {n_ + 1}/{len(JOBS)} · 땅을 본 사진 {used} · 화소 기록 {nrec:,} · CPU 최고 {TMAX[0]:.0f} °C')
    t_proj = time.time() - T_START
    log(f'투영 끝: 땅을 본 사진 {used}/{len(JOBS)}장, 화소 기록 {nrec:,} (깊이가 맞은 화소 {ntier1:,})'
        + (f', 가림판이 뺀 화소 {nmasked:,} (가림판 없는 사진 {nmiss}장)' if MASKD else ''))

    # 5) 칸마다 고르기 (줄 묶음마다)
    INLM = np.zeros((NC, KTOP), bool); c1 = np.zeros((NC, 3), np.uint8); cam1 = np.full(NC, -1, np.int32)
    d1 = np.full(NC, np.nan, np.float32)
    diffs, two_n = [], 0
    CH = 256 * NX
    for s0 in range(0, NC, CH):
        sl = slice(s0, min(NC, s0 + CH))
        s, col = S[sl], COL[sl]
        valid = s > 0; nval = valid.sum(1); cv = nval > 0
        if not cv.any():
            continue
        colf = col.astype(np.float32)
        med = np.nanmedian(np.where(valid[..., None], colf, np.nan), axis=1)
        dev = np.abs(colf - np.nan_to_num(med)[:, None, :]).mean(2)
        inl = valid & ((nval[:, None] < 3) | (dev < INL))
        bad = cv & ~inl.any(1); inl[bad] = valid[bad]
        sr = np.where(inl, s, -1.0)
        order = np.argsort(-sr, axis=1); j1 = order[:, 0]; j2 = order[:, 1]
        ar = np.arange(len(sr))
        INLM[sl] = inl
        c1[sl] = col[ar, j1]; cam1[sl] = np.where(cv, CI[sl][ar, j1], -1)
        d1[sl] = np.where(cv, DM[sl][ar, j1].astype(np.float32), np.nan)
        two = cv & (sr[ar, j2] > 0); two_n += int(two.sum())
        if two.any():
            dd = np.abs(col[ar, j1].astype(np.int16) - col[ar, j2].astype(np.int16)).mean(1)[two]
            diffs.append(dd[:: max(1, len(dd) // 20000)])
    cov = cam1 >= 0
    log(f'고르기 끝: 덮인 칸 {cov.sum():,}')
    # --block m 칸마다 가장 많이 고른 사진
    bs = max(1, int(round(BLK / TEX))); NBX = (NX + bs - 1) // bs
    cidx = np.flatnonzero(cov)
    blk = (cidx // NX // bs) * NBX + (cidx % NX) // bs
    key = blk.astype(np.int64) * (len(JOBS) + 1) + cam1[cidx]
    uk, cnt = np.unique(key, return_counts=True)
    ub, ucam = uk // (len(JOBS) + 1), (uk % (len(JOBS) + 1)).astype(np.int32)
    o = np.lexsort((-cnt, ub)); first = np.r_[True, ub[o][1:] != ub[o][:-1]]
    bcam = np.full(((NY + bs - 1) // bs) * NBX, -1, np.int32); bcam[ub[o][first]] = ucam[o][first]
    bc = bcam[blk]
    hit = (CI[cidx] == bc[:, None]) & INLM[cidx]
    has = hit.any(1)
    cm = COL[cidx, np.argmax(hit, 1)]
    final = c1.copy(); final[cidx[has]] = cm[has]
    del S, DM, INLM, hit, cm
    tex = final.reshape(NY, NX, 3); covm = cov.reshape(NY, NX)
    tex[~covm] = GRAY

    # 6) 작은 구멍 메우기 (동 자리는 구멍으로 치지 않는다)
    lab, nl = ndimage.label(~covm & ~FP)
    sizes = np.bincount(lab.ravel())
    small = sizes <= FILLA / (TEX * TEX); small[0] = False
    fillm = small[lab]
    log(f'구멍 {nl:,}개 가운데 {FILLA} m² 이하 {int(small.sum()):,}개 ({fillm.sum() * TEX * TEX:,.0f} m²) 메움')
    if fillm.any():
        tex = cv2.inpaint(np.ascontiguousarray(tex), fillm.astype(np.uint8), 5, cv2.INPAINT_TELEA)
    filled = covm | fillm

    # 7) 메시 (타일마다 텍스처 한 장, JPEG 그대로 GLB 에 넣는다)
    scene = trimesh.Scene()
    _orig_append = tgl._append_image

    def _append_jpeg_bytes(img, tree, buffer_items, extension_webp):
        fn = getattr(img, 'filename', '')
        if getattr(img, 'format', None) == 'JPEG' and fn and os.path.exists(fn):
            index = tgl._buffer_append(buffer_items, open(fn, 'rb').read())
            tree['images'].append({'bufferView': index, 'mimeType': 'image/jpeg'})
            return len(tree['images']) - 1
        return _orig_append(img, tree, buffer_items, extension_webp)
    tgl._append_image = _append_jpeg_bytes
    tiles = []
    for r0 in range(0, NY, TILE):
        for q0 in range(0, NX, TILE):
            r1, q1 = min(NY, r0 + TILE), min(NX, q0 + TILE)
            if not filled[r0:r1, q0:q1].any():
                continue
            nm = f'ground_r{r0 // TILE}c{q0 // TILE}'
            fn = os.path.join(out, 'tex', nm + '.jpg')
            Image.fromarray(tex[r0:r1, q0:q1]).save(fn, quality=JQ)
            xa, xb = X0 + q0 * TEX, X0 + q1 * TEX; ya, yb = Y1 - r1 * TEX, Y1 - r0 * TEX
            nxv, nyv = int(math.ceil(xb - xa)) + 1, int(math.ceil(yb - ya)) + 1
            XX, YY = np.meshgrid(np.linspace(xa, xb, nxv), np.linspace(ya, yb, nyv))
            V = np.c_[XX.ravel(), YY.ravel(), glook(G, XX.ravel(), YY.ravel())]
            UV = np.c_[(XX.ravel() - xa) / (xb - xa), (YY.ravel() - ya) / (yb - ya)]
            a_ = (np.arange(nyv - 1)[:, None] * nxv + np.arange(nxv - 1)[None, :]).ravel()
            F = np.r_[np.c_[a_, a_ + 1, a_ + nxv + 1], np.c_[a_, a_ + nxv + 1, a_ + nxv]]
            mat = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.open(fn), metallicFactor=0.0, roughnessFactor=1.0, doubleSided=True)
            m = trimesh.Trimesh(V, F, visual=trimesh.visual.TextureVisuals(uv=UV, material=mat), process=False)
            scene.add_geometry(m, node_name=nm, geom_name=nm)
            tiles.append(dict(name=nm, x=[round(xa, 1), round(xb, 1)], y=[round(ya, 1), round(yb, 1)], px=[q1 - q0, r1 - r0], faces=int(len(F)),
                              jpeg_mb=round(os.path.getsize(fn) / 1e6, 2)))
    glb = scene.export(file_type='glb')
    open(os.path.join(out, 'ground.glb'), 'wb').write(glb)
    tgl._append_image = _orig_append
    cimg = np.zeros((NY, NX), np.uint8); cimg[fillm] = 110; cimg[covm] = 255
    Image.fromarray(cimg).save(os.path.join(out, 'cover.png'))
    Image.fromarray(tex[::8, ::8]).save(os.path.join(out, 'overview.jpg'), quality=85)
    np.savez_compressed(os.path.join(out, 'ground_height.npz'), G=G.astype(np.float32), Gc=Gc.astype(np.float32), Gs=Gs.astype(np.float32),
                        X0=X0, Y1=Y1, GS=GS)

    # 8) 통계
    DONE[0] = True
    gin = INSIDE & ~FP; gout = ~INSIDE
    dcam = np.repeat(np.repeat(DCAM, RT, 0), RT, 1)
    by_dist = {}
    for lo, hi in [(0, 10), (10, 20), (20, 30), (30, 1e9)]:
        mk = gin & (dcam >= lo) & (dcam < hi)
        by_dist[f'{lo}–{hi if hi < 1e9 else "∞"} m'] = dict(area_m2=round(float(mk.sum() * TEX * TEX)), covered=round(float(covm[mk].mean()), 3) if mk.any() else None)
    dd = np.concatenate(diffs) if diffs else np.zeros(0)
    d1v = d1[cov]
    roof_area = float(FP[INSIDE].sum() * TEX * TEX); gin_area = float(gin.sum() * TEX * TEX)
    # 동 바닥 (사진 틀): 윤곽 밖 1–5 m 띠의 카메라 15 m 안 칸 G 중앙값. 못 잰 동은 잰 동의 (바닥 − v5 바닥) 을 거리 제곱 역수로 섞는다.
    FP1 = FP.reshape(NYg, RT, NXg, RT).any(axis=(1, 3))
    tow, cen = {}, {}
    for k_ in TW:
        one = raster([(r, 255 if i == 0 else 0) for i, r in enumerate(OL[k_]['rings'])]).reshape(NYg, RT, NXg, RT).any(axis=(1, 3))
        if not one.any():
            continue
        cen[k_] = np.asarray(OL[k_]['rings'][0], float)[:, :2].mean(0)
        dist1 = ndimage.distance_transform_edt(~one) * GS
        ring = (dist1 >= 1) & (dist1 <= 5) & ~FP1
        near = ring & (DCAM <= 15)
        tow[k_] = dict(v5_base_z=round(float(info[k_]['base_z']), 2), near_cells=int(near.sum()),
                       base=round(float(np.median(G[near])), 2) if near.sum() >= 10 else None,
                       near_p10_p90=[round(float(np.percentile(G[near], 10)), 2), round(float(np.percentile(G[near], 90)), 2)] if near.sum() >= 10 else None)
    meas = [k_ for k_ in tow if tow[k_]['base'] is not None]
    for k_ in tow:
        if tow[k_]['base'] is None and meas:
            dk = np.array([np.linalg.norm(cen[k_] - cen[m_]) for m_ in meas]); o4 = np.argsort(dk)[:4]
            w = 1.0 / np.maximum(dk[o4], 1.0) ** 2
            off = float(np.sum(w * np.array([tow[meas[i]]['base'] - tow[meas[i]]['v5_base_z'] for i in o4])) / w.sum())
            tow[k_].update(base=round(tow[k_]['v5_base_z'] + off, 2), estimated_from=[meas[i] for i in o4])
        if tow[k_]['base'] is not None:
            tow[k_]['minus_v5'] = round(tow[k_]['base'] - tow[k_]['v5_base_z'], 2)
    json.dump({k_: v_['base'] for k_, v_ in tow.items() if v_['base'] is not None}, open(os.path.join(out, 'bases.json'), 'w'), ensure_ascii=False, indent=1)
    stats = dict(texel_m=TEX, range_m=RNG, near_m=NEAR, k=KTOP, block_m=BLK, inlier=INL, fill_area_m2=FILLA, cam_h=HOK,
                 region=dict(x=[X0, X0 + NXg], y=[Y1 - NYg, Y1], px=[NX, NY]), cameras=len(JOBS), cameras_used=used, records=nrec, records_depth_ok=ntier1,
                 mask_dir=MASKD or None, masked_records=nmasked, mask_missing=nmiss,
                 ground=dict(sparse_cells=int(SMEAS.sum()), sparse_share_within_30m=round(float(SMEAS.sum() / max(1, (DCAM <= 30).sum())), 3),
                             G_minus_Gc_median=round(float(np.median((G - Gc)[DCAM <= 30])), 3),
                             G_minus_Gc_abs_p90=round(float(np.percentile(np.abs(G - Gc)[DCAM <= 30], 90)), 3)),
                 inside=dict(ground_area_m2=round(gin_area), covered=round(float(covm[gin].mean()), 3), covered_or_filled=round(float(filled[gin].mean()), 3),
                             roof_area_m2=round(roof_area),
                             top_view_photo_share=round(float(filled[gin].sum() * TEX * TEX / (gin_area + roof_area)), 3)),
                 outside=dict(area_m2=round(float(gout.sum() * TEX * TEX)), covered=round(float(covm[gout].mean()), 3),
                              covered_or_filled=round(float(filled[gout].mean()), 3)),
                 inside_by_camera_distance=by_dist,
                 two_views_of_covered=round(two_n / max(1, int(cov.sum())), 3), diff_top2_median=round(float(np.median(dd)), 1) if len(dd) else None,
                 chosen_distance_m=dict(median=round(float(np.median(d1v)), 1), p90=round(float(np.percentile(d1v, 90)), 1)) if len(d1v) else None,
                 towers=tow, tiles=tiles, glb_mb=round(len(glb) / 1e6, 1), time_s=dict(projection=round(t_proj), total=round(time.time() - T_START)),
                 cpu_max_c=TMAX[0])
    json.dump(stats, open(os.path.join(out, 'stats.json'), 'w'), ensure_ascii=False, indent=1)
    log(f'GLB {len(glb) / 1e6:.1f} MB (타일 {len(tiles)}장) → {out}/ground.glb')
    log('단지 안 땅:', stats['inside'], '· 밖:', stats['outside'])
    log('카메라 거리별 (단지 안):', {k_: v_['covered'] for k_, v_ in by_dist.items()})
    log('두 사진 이상:', stats['two_views_of_covered'], '· 1 · 2등 색 차 중앙:', stats['diff_top2_median'], '· 고른 화소 거리:', stats['chosen_distance_m'])
    log('땅 높이:', stats['ground'])
    log('동 바닥 (사진 틀) − v5 바닥:', {k_: (v_.get('minus_v5'), '잼' if 'estimated_from' not in v_ else '섞음') for k_, v_ in tow.items()})
