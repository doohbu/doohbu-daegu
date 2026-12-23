"""[12절 hybrid_faces.py] tools/depth_to_faces.py 를 고치지 않고 복사해 고친 것 (2026-12-05). 바뀐 곳은 '# [12절]' 로 표시했다.
- 더한 인자: --da3-faces <DA3 합친 면 폴더 (s75ref)> --e-low -75 --e-high 40 --band 10 --blend 5 · [13절] --abs camh|metric (metric 이면 땅 평면 맞춤 없이 축척 1)
- [12절] 1) 뷰 깊이 가운데 광선 올려본각이 [e-low, e-high] 밖인 화소를 지운다 (Depth Pro 2 를 그 범위에서만 쓴다).
- [12절] 2') 면 화소를 모은 뒤, 범위 밖 · Depth Pro 2 표본 없는 화소를 DA3 면 깊이로 채운다. DA3 축척은 아래 · 위 쪽에 따로 한 번씩,
  전환선 안쪽 --band 도 띠에서 '로그 Depth Pro 2 거리 − 로그 DA3 거리' 의 중앙으로 맞춘다 (하늘 · 차 · 사람 뺌). 전환선 안쪽 --blend 도는 로그 깊이를 선형으로 섞는다.
- 나머지 (뷰 축척 맞추기 · 땅 평면 절대 축척 · 저장 · 점검) 는 원래 도구와 같다.
원래 설명: 15-8절: 회전 뷰 깊이 (depthpro_spot.py · da3_spot.py 의 da3.npz) 를 원래 큐브 면 화소마다 모아, 사진과 같은 해상도의 깊이 지도로 만든다 (내부 전용).
사용자 "사진과 같은 해상도로 depth를 얻었으면 좋겠어".
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/depth_to_faces.py <뷰 깊이 폴더> <한 자리 colmap 텍스트 모델> <out 폴더>
      [--mask-root work/spot_SXE] [--cam-h 2.40] [--pair-max-deg 40] [--spread 0.05] [--min-n 3] [--eq-w 8192] [--point-step 4]
      [--mesh-pano 5_zHRfaM17xovyoDA4qsuw] [--ref <넓은 화각 판 rgbd.npz> --ref-blocks 16]
- --pose-npz <views_world.npz>: 파노라마 자세를 colmap 모델 대신 VGGT-Ω 그래프 결과 (vggt_graph.py) 에서 읽는다 (15-10절). 이때 모델 자리에는 - 를 쓰고 SfM 점 점검은 건너뛴다.
  pano_R 은 세계 → 파노라마 틀 회전이라 그 전치를 쓴다. 메시 점검의 --mesh-pano 자세도 같은 파일에서 읽는다.
- --ref: 1 대신 쓴다. 뷰마다 기준 판 (넓은 화각 뷰로 합친 이 도구의 rgbd.npz, 남긴 광선만) 과의 로그 거리 비를 --ref-blocks × --ref-blocks 칸 중앙값으로 재고,
  빈 칸을 이웃 평균으로 메운 뒤 쌍선형으로 늘려 그 뷰 깊이에 곱한다. 큰 모양은 기준 판을, 칸보다 작은 모양 · 경계는 그 뷰를 따른다 (사진 화소 각도의 좁은 뷰용).
방법 [규칙]
1. 뷰마다 축척: 광축이 --pair-max-deg 안인 두 뷰마다 한 뷰의 점을 다른 뷰에 투영해 깊이 비의 로그 중앙을 잰다 → 최소제곱 (평균 0).
   하늘 · 차 · 사람 (큐브 면 SAM 3 가림판) 화소는 축척 맞추기에 쓰지 않는다.
2. 면 화소 (원래 사진 크기, 2048×2048) 마다 그 광선을 본 모든 뷰의 (축척 고친) 거리를 모은다. 뷰 깊이는 가장 가까운 화소 값을 읽는다 (경계에서 앞 · 뒤를 섞지 않는다).
   값은 로그 거리의 중앙 (아래 중앙), 퍼짐은 그 중앙에서의 중앙 절대 편차, 표본 수도 남긴다.
3. 하늘 화소는 깊이를 비운다 (NaN). 차 · 사람은 사진에 실제로 찍힌 것이라 깊이를 남기고 가림판 칸에 2 로 적는다.
4. 절대 축척: 카메라 아래 땅 평면까지 거리를 --cam-h 로 맞춘다. 한 자리 SfM 의 그 파노라마 면 회전 평균 · 면 중심으로 v5 에 놓는다.
5. 남김 규칙 (점검 · 뷰어 점): 가림판 0 이고 퍼짐 ≤ --spread 이고 표본 ≥ --min-n 인 화소 (da3_spot_rays.py 와 같다).
나오는 것 (<out>/)
- depth_<면>.npy: float32, 그 면 카메라의 z 깊이 (m). 사진 <면>.jpg 화소와 1:1. 하늘 · 표본 없음은 NaN.
- spread_<면>.npy (float16, 로그 거리 퍼짐) · n_<면>.npy (uint8, 표본 수) · mask_<면>.png (0 깊이 있음, 1 하늘, 2 차 · 사람, 3 표본 없음).
- rgbd.npz: 등장방형 --eq-w × --eq-w/2 (8192 면 화소당 0.044°, 사진 면 가운데와 같다) 의 거리 · 색 · 퍼짐 · 표본 수 · 남김. da3_spot_compare.py · da3_spot_split.py 가 읽는다.
- points.npz (남긴 화소를 --point-step 화소 간격으로, v5 좌표, 뷰어용) · faces.json (수치 · 점검) · da3_info.json (pano, 비교 도구용).
"""
import json, math, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))   # [12절] cube.py 는 runs/streetview-recon/tools 에 있다
import numpy as np
from PIL import Image
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
dd, model, out = sys.argv[1], sys.argv[2], sys.argv[3]
MROOT = arg('--mask-root', 'work/spot_SXE'); CAMH = arg('--cam-h', 2.40); PMAX = arg('--pair-max-deg', 40.0); MESHP = arg('--mesh-pano', '5_zHRfaM17xovyoDA4qsuw')
SPREAD = arg('--spread', 0.05); MINN = arg('--min-n', 3); EQW = arg('--eq-w', 8192); PSTEP = arg('--point-step', 4)
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..', '..', '..')   # [12절] work/spot_lab/tools → runs/streetview-recon
os.makedirs(out, exist_ok=True)
t0 = time.time()
a = np.load(os.path.join(dd, 'da3.npz')); D, RV, K = a['depth'].astype(np.float32), a['R_view'], a['K']
S, H, W = D.shape
# [12절] 전환 올려본각 밖의 뷰 화소를 지운다
DA3F = arg('--da3-faces', ''); ELO = arg('--e-low', -75.0); EHI = arg('--e-high', 40.0); BAND = arg('--band', 10.0); BLEND = arg('--blend', 5.0)
_jj, _ii = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
_ray = np.stack([(_jj - K[0, 2]) / K[0, 0], (_ii - K[1, 2]) / K[1, 1], np.ones_like(_jj)], -1)
_nr = np.linalg.norm(_ray, axis=-1)
_cut = []
for _i in range(S):
    _el = np.degrees(np.arcsin(np.clip((_ray @ RV[_i][:, 2]) / _nr, -1, 1)))
    _out = (_el < ELO) | (_el > EHI)
    _cut.append(float((_out & (D[_i] > 0)).mean())); D[_i][_out] = 0
del _jj, _ii, _ray, _nr
print(f'[12절] 올려본각 {ELO}–{EHI}° 밖 뷰 화소 지움: 뷰마다 {np.round(_cut, 3).tolist()}', flush=True)
INFO = json.load(open(os.path.join(dd, 'da3_info.json'))); PID = INFO['pano']
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}
PHOTO = {f: os.path.join(R0, 'work', 'panos_all', PID, f + '.jpg') for f in cube.FACES}
FN = Image.open(PHOTO['front']).size[0]                              # 사진 면 크기 (2048)
MASK = {kind: {f: np.asarray(Image.open(os.path.join(MROOT, kind, f, PID + '.png')).resize((FN, FN), Image.NEAREST)) > 0 for f in cube.FACES}
        for kind in ('cube_mask_ignore', 'cube_mask_sky')}
print(f'뷰 깊이 {S}장 ({W}×{H}, 화각 {INFO.get("fov_deg", 90)}°) 읽음 {time.time() - t0:.0f}초 · 사진 면 {FN}×{FN}', flush=True)


def face_lookup(dirs, imgs):
    res = np.zeros(len(dirs), bool); done = np.zeros(len(dirs), bool)
    for f in cube.FACES:
        d = dirs @ FR[f].T
        ok = ~done & (d[:, 2] > 1e-6) & (np.abs(d[:, 0]) <= d[:, 2] * 1.0001) & (np.abs(d[:, 1]) <= d[:, 2] * 1.0001)
        img = imgs[f]; Hh, Ww = img.shape
        u = np.clip(((Ww / 2) * d[ok, 0] / d[ok, 2] + Ww / 2).astype(int), 0, Ww - 1); v = np.clip(((Hh / 2) * d[ok, 1] / d[ok, 2] + Hh / 2).astype(int), 0, Hh - 1)
        res[ok] = img[v, u]; done |= ok
    return res


jj, ii = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
RAY = np.stack([(jj - K[0, 2]) / K[0, 0], (ii - K[1, 2]) / K[1, 1], np.ones_like(jj)], -1).reshape(-1, 3)
AX = RV[:, 2, :]
REF = arg('--ref', ''); BLK = arg('--ref-blocks', 16)
if REF:
    # 1') 기준 판 (넓은 화각으로 합친 rgbd.npz 의 남긴 광선) 에 뷰마다 저주파만 맞춘다: 로그 거리 비를 BLK×BLK 칸 중앙값 → 빈 칸 메움 → 쌍선형으로 늘려 곱한다.
    #     칸 (1008 px 에 16 칸이면 63 px) 보다 작은 모양 · 경계는 그 뷰의 것이 남는다.
    from scipy import ndimage
    z_ = np.load(REF); er_ = z_['depth']; GHr, GWr = er_.shape; refr = np.where(z_['keep'], er_, np.nan).astype(np.float32); del z_, er_
    nrm_v = np.linalg.norm(RAY, axis=1); bs = H / BLK
    gy_, gx_ = np.mgrid[0:H, 0:W]; cy_ = (gy_ + 0.5) / bs - 0.5; cx_ = (gx_ + 0.5) / bs - 0.5
    lab = (np.minimum((gy_ / bs).astype(int), BLK - 1) * BLK + np.minimum((gx_ / bs).astype(int), BLK - 1)).reshape(-1)
    bef, aft, vblk = [], [], []
    for i in range(S):
        dp = RAY @ RV[i]; dp /= np.linalg.norm(dp, axis=1, keepdims=True)
        yy = np.degrees(np.arctan2(dp[:, 0], dp[:, 1])); pp = np.degrees(np.arcsin(np.clip(dp[:, 2], -1, 1)))
        rr = refr[np.clip(((90 - pp) / 180 * GHr).astype(int), 0, GHr - 1), np.clip(((yy + 180) / 360 * GWr).astype(int), 0, GWr - 1)]
        ri = D[i].reshape(-1) * nrm_v
        Lr = np.where(np.isfinite(rr) & (ri > 0), np.log(np.maximum(rr, 1e-6)) - np.log(np.maximum(ri, 1e-6)), np.nan)
        okL = np.isfinite(Lr); grid = np.full(BLK * BLK, np.nan)
        if okL.sum() > 0:
            o_ = np.argsort(lab[okL], kind='stable'); lb = lab[okL][o_]; lv = Lr[okL][o_]
            st_ = np.flatnonzero(np.r_[True, lb[1:] != lb[:-1]]); cn = np.diff(np.r_[st_, len(lb)])
            for s0, c0 in zip(st_, cn):
                if c0 >= 0.1 * bs * bs:
                    grid[lb[s0]] = np.median(lv[s0:s0 + c0])
        grid = grid.reshape(BLK, BLK); vblk.append(float(np.isfinite(grid).mean()))
        gmed = float(np.nanmedian(Lr)) if okL.any() else 0.0
        for _ in range(BLK):                                           # 빈 칸: 이웃 평균으로 메움
            nanm = ~np.isfinite(grid)
            if not nanm.any():
                break
            g0 = np.where(nanm, 0, grid); w0 = (~nanm).astype(float)
            sm = ndimage.uniform_filter(g0, 3, mode='nearest'); sw = ndimage.uniform_filter(w0, 3, mode='nearest')
            grid = np.where(nanm & (sw > 0), sm / np.maximum(sw, 1e-9), grid)
        grid = np.where(np.isfinite(grid), grid, gmed)
        field = ndimage.map_coordinates(grid, [cy_.reshape(-1), cx_.reshape(-1)], order=1, mode='nearest')
        if okL.any():
            bef.append(float(np.median(np.abs(Lr[okL] - gmed)))); aft.append(float(np.median(np.abs(Lr[okL] - field[okL]))))
        D[i] = (ri * np.exp(field) / nrm_v).reshape(H, W).astype(np.float32)
    SC = np.ones(S); eqs = []; s_ = np.zeros(S)
    before, after = float(np.median(bef)), float(np.median(aft))
    print(f'기준 판 {REF} 에 뷰마다 저주파 맞춤 ({BLK}×{BLK} 칸, 칸 {bs:.0f} px): 기준과의 |로그 비| 중앙 (뷰 축척 하나 뺀 뒤) {before:.4f} → {after:.4f} · 칸 채움 중앙 {np.median(vblk):.2f} · {time.time() - t0:.0f}초', flush=True)
ST = max(6, W // 84); sub = np.zeros((H, W), bool); sub[::ST, ::ST] = True; subi = np.flatnonzero(sub.reshape(-1))
if not REF:
    VALS = []
    for i in range(S):
        dp = RAY[subi] @ RV[i]; dp /= np.linalg.norm(dp, axis=1, keepdims=True)
        VALS.append(~face_lookup(dp, MASK['cube_mask_ignore']) & ~face_lookup(dp, MASK['cube_mask_sky']) & (D[i].reshape(-1)[subi] > 0))
    cosmax = math.cos(math.radians(PMAX)); eqs = []
    for i in range(S):
        X = (RAY[subi][VALS[i]] * D[i].reshape(-1)[subi][VALS[i]][:, None]) @ RV[i]
        for j in range(S):
            if i == j or AX[i] @ AX[j] < cosmax:
                continue
            x = X @ RV[j].T; z = x[:, 2]; ok = z > 1e-3
            u = K[0, 0] * x[:, 0] / np.where(ok, z, 1) + K[0, 2]; v = K[1, 1] * x[:, 1] / np.where(ok, z, 1) + K[1, 2]
            ok &= (u >= 0) & (u < W) & (v >= 0) & (v < H)
            if ok.sum() < 100:
                continue
            dj = D[j][v[ok].astype(int), u[ok].astype(int)]
            g = dj > 0
            if g.sum() < 100:
                continue
            eqs.append((i, j, float(np.median(np.log(dj[g] / z[ok][g]))), int(g.sum())))
    A = np.zeros((len(eqs) + 1, S)); b = np.zeros(len(eqs) + 1); w = np.ones(len(eqs) + 1)
    for k, (i, j, m_, n) in enumerate(eqs):
        A[k, j] = 1; A[k, i] = -1; b[k] = -m_; w[k] = math.sqrt(n)
    A[-1, :] = 1; w[-1] = 100.0
    s_ = np.linalg.lstsq(A * w[:, None], b * w, rcond=None)[0]; SC = np.exp(s_)
    before = float(np.median([abs(e[2]) for e in eqs])); after = float(np.median([abs(e[2] + s_[e[1]] - s_[e[0]]) for e in eqs]))
    print(f'겹친 짝 {len(eqs)} · 짝별 축척 차 |로그| 중앙 {before:.4f} → {after:.4f} · 뷰 축척 {SC.min():.3f}–{SC.max():.3f} · {time.time() - t0:.0f}초', flush=True)
del RAY, jj, ii

# 2) 면 화소마다 모으기 (면 하나씩, 화소 × 표본 칸)
fj, fi = np.meshgrid(np.arange(FN) + 0.5, np.arange(FN) + 0.5)
FRAY = np.stack([(fj - FN / 2) / (FN / 2), (fi - FN / 2) / (FN / 2), np.ones_like(fj)], -1).reshape(-1, 3)
NRM = np.linalg.norm(FRAY, axis=1); CAMZ = (1.0 / NRM).astype(np.float32)             # 단위 광선의 그 면 카메라 z
del fj, fi
cos_half = math.cos(math.atan(math.hypot(W / 2 / K[0, 0], H / 2 / K[1, 1])) + 0.02)
KMAX = 64; NP = FN * FN; ar = np.arange(NP)
FO, stats_f = {}, {}
for f in cube.FACES:
    dun = (FRAY @ FR[f]) / NRM[:, None]
    buf = np.full((NP, KMAX), np.nan, np.float32); cnt = np.zeros(NP, np.int16); over = 0
    for i in range(S):
        sel = np.flatnonzero(dun @ AX[i] > cos_half)
        if not len(sel):
            continue
        dv = dun[sel] @ RV[i].T
        u = K[0, 0] * dv[:, 0] / dv[:, 2] + K[0, 2]; v = K[1, 1] * dv[:, 1] / dv[:, 2] + K[1, 2]
        ok = (u >= 0) & (u < W) & (v >= 0) & (v < H)
        sel, dvz = sel[ok], dv[ok, 2]
        dz = D[i][v[ok].astype(np.int32), u[ok].astype(np.int32)]
        g = dz > 0
        sel, val = sel[g], np.log(dz[g] * SC[i] / dvz[g]).astype(np.float32)
        slot = cnt[sel]; room = slot < KMAX; over += int((~room).sum())
        buf[sel[room], slot[room]] = val[room]; cnt[sel[room]] += 1
    km = int(cnt.max()); buf = np.sort(buf[:, :km], axis=1)            # NaN 은 뒤로
    has = cnt > 0; mi = np.maximum(cnt.astype(np.int64) - 1, 0) // 2
    med = buf[ar, mi]; med[~has] = np.nan
    dev = np.sort(np.abs(buf - med[:, None]), axis=1); mad = dev[ar, mi]; mad[~has] = np.nan
    del buf, dev
    FO[f] = dict(logr=med.astype(np.float32), spread=mad.astype(np.float16), n=np.minimum(cnt, 255).astype(np.uint8), dun=dun)
    stats_f[f] = dict(samples=int(cnt.sum()), samples_per_pixel_median=int(np.median(cnt[has])), samples_max=km, over_kmax=over,
                      spread_median=float(np.nanmedian(mad)))
    print(f'  {f}: 표본 {int(cnt.sum()):,} · 화소당 중앙 {int(np.median(cnt[has]))} (최대 {km}) · 퍼짐 중앙 {np.nanmedian(mad):.4f} · {time.time() - t0:.0f}초', flush=True)
# [12절] 2') DA3 면 깊이로 범위 밖 · 표본 없는 화소를 채운다 (아래 · 위 쪽 따로 축척 맞춤, 전환선 안쪽은 로그 선형 섞기)
EL = {f: np.degrees(np.arcsin(np.clip(FO[f]['dun'][:, 2], -1, 1))).astype(np.float32) for f in cube.FACES}
DA = {}
for f in cube.FACES:
    dz = np.load(os.path.join(DA3F, f'depth_{f}.npy')).reshape(-1).astype(np.float32)
    DA[f] = np.where(np.isfinite(dz) & (dz > 0), np.log(np.maximum(dz, 1e-6) * NRM), np.nan).astype(np.float32)
    DA[f + '_spread'] = np.load(os.path.join(DA3F, f'spread_{f}.npy')).reshape(-1); DA[f + '_n'] = np.load(os.path.join(DA3F, f'n_{f}.npy')).reshape(-1)
def _band_offset(lo, hi):
    vals = []
    for f in cube.FACES:
        ok = (EL[f] >= lo) & (EL[f] < hi) & np.isfinite(FO[f]['logr']) & np.isfinite(DA[f]) & ~MASK['cube_mask_sky'][f].reshape(-1) & ~MASK['cube_mask_ignore'][f].reshape(-1)
        vals.append(FO[f]['logr'][ok] - DA[f][ok])
    v = np.concatenate(vals)
    return (float(np.median(v)), int(len(v))) if len(v) >= 500 else (0.0, int(len(v)))
K_LO, N_LO = _band_offset(ELO, ELO + BAND); K_HI, N_HI = _band_offset(EHI - BAND, EHI)
fill = {}
for f in cube.FACES:
    e, dp, da = EL[f], FO[f]['logr'], DA[f]
    k = np.where(e < 0, K_LO, K_HI).astype(np.float32); da_k = da + k
    w = np.ones_like(e)                                                     # Depth Pro 2 무게
    w = np.where(e < ELO, 0.0, w); w = np.where(e > EHI, 0.0, w)
    w = np.where((e >= ELO) & (e < ELO + BLEND), (e - ELO) / BLEND, w); w = np.where((e <= EHI) & (e > EHI - BLEND), (EHI - e) / BLEND, w)
    w = np.where(~np.isfinite(dp), 0.0, w); w = np.where(~np.isfinite(da_k), np.where(np.isfinite(dp), 1.0, 0.0), w)
    newl = np.where(w >= 1, dp, np.where(w <= 0, da_k, (1 - w) * da_k + w * np.where(np.isfinite(dp), dp, 0)))   # (out 은 출력 폴더 이름이라 쓰지 않는다)
    use_da = (w <= 0) & np.isfinite(da_k)
    fill[f] = dict(da3_only=round(float(use_da.mean()), 4), blended=round(float(((w > 0) & (w < 1)).mean()), 4), dp2_only=round(float((w >= 1).mean()), 4))
    FO[f]['logr'] = newl.astype(np.float32)
    FO[f]['spread'] = np.where(use_da, DA[f + '_spread'], FO[f]['spread']).astype(np.float16)
    FO[f]['n'] = np.where(use_da, DA[f + '_n'], FO[f]['n']).astype(np.uint8)
print(f'[12절] DA3 채움: 아래 축척 exp({K_LO:+.4f}) (띠 화소 {N_LO:,}) · 위 축척 exp({K_HI:+.4f}) (띠 화소 {N_HI:,}) · 면별 {fill}', flush=True)
del DA, FRAY

# 3) 절대 축척 (땅 평면, 옆면 · 바닥 면의 깊이 있는 화소)
G = []
for f in ('front', 'right', 'back', 'left', 'bottom'):
    fo = FO[f]
    k = np.isfinite(fo['logr']) & ~MASK['cube_mask_sky'][f].reshape(-1) & ~MASK['cube_mask_ignore'][f].reshape(-1)
    X = fo['dun'][k] * np.exp(fo['logr'][k])[:, None]
    hd = np.hypot(X[:, 0], X[:, 1])
    G.append(X[(X[:, 2] < -0.3 * hd) & (hd < 12) & (hd > 1.0)][::8])
G = np.concatenate(G); rng = np.random.default_rng(0); best, bn = None, 0; thr = 0.05 * np.median(np.abs(G[:, 2]))
for _ in range(500):
    q = G[rng.choice(len(G), 3, replace=False)]
    nv = np.cross(q[1] - q[0], q[2] - q[0]); nn = np.linalg.norm(nv)
    if nn < 1e-9:
        continue
    nv /= nn
    if abs(nv[2]) < 0.95:
        continue
    inl = np.abs((G - q[0]) @ nv) < thr
    if inl.sum() > bn:
        bn, best = int(inl.sum()), inl
Gi = G[best]; c_ = Gi.mean(0); nv = np.linalg.svd(Gi - c_, full_matrices=False)[2][-1]; nv = nv if nv[2] > 0 else -nv
h_pred = float(abs(c_ @ nv)); ABS = CAMH / h_pred
ABSMODE = arg('--abs', 'camh')                                       # [13절] metric 이면 땅 평면 맞춤 없이 축척 1 (예측 카메라 높이는 기록만)
if ABSMODE == 'metric':
    print(f'[13절] 절대 축척: 카메라 높이 맞춤 ({ABS:.3f}) 대신 Depth Pro 2 미터 그대로 (1.000)', flush=True); ABS = 1.0
print(f'땅 평면 점 {bn:,}/{len(G):,} · 예측 카메라 높이 {h_pred:.3f} → 축척 {ABS:.3f}', flush=True)

ims = {}
POSE = arg('--pose-npz', '')
PZ = np.load(POSE) if POSE else None
L = []
if not POSE:
    with open(os.path.join(model, 'images.txt')) as fh:
        L = [l for l in fh if not l.startswith('#')]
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
    if PZ is not None:          # VGGT-Ω views_world.npz: pano_R 은 세계 → 파노라마 틀, pano_C 는 파노라마 중심
        w = np.where(PZ['pano_pids'] == pid)[0]
        return (PZ['pano_R'][w[0]].T, PZ['pano_C'][w[0]]) if len(w) else (None, None)
    Rs, Cs = [], []
    for nm, Rw, t in ims.values():
        face, p = nm.split('/')
        if p[:-4] == pid:
            Rs.append(Rw.T @ FR[face]); Cs.append(-Rw.T @ t)
    if not Rs:
        return None, None
    U, _, Vt = np.linalg.svd(np.sum(Rs, 0)); return U @ Vt, np.mean(Cs, 0)


Rp, Cp = pano_pose(PID)
# 4) 면마다 저장 + 뷰어 점
Pts, Cols, PH = [], [], {}
for f in cube.FACES:
    fo = FO[f]
    skyf = MASK['cube_mask_sky'][f].reshape(-1); ign = MASK['cube_mask_ignore'][f].reshape(-1)
    r = np.exp(fo['logr']) * ABS
    depth = (r * CAMZ).astype(np.float32); depth[skyf] = np.nan
    m = np.zeros(NP, np.uint8); m[~np.isfinite(fo['logr'])] = 3; m[ign] = 2; m[skyf] = 1
    keep = (m == 0) & (fo['spread'] <= SPREAD) & (fo['n'] >= MINN)
    fo.update(r=r.astype(np.float32), m=m, keep=keep)
    np.save(os.path.join(out, f'depth_{f}.npy'), depth.reshape(FN, FN)); np.save(os.path.join(out, f'spread_{f}.npy'), fo['spread'].reshape(FN, FN))
    np.save(os.path.join(out, f'n_{f}.npy'), fo['n'].reshape(FN, FN)); Image.fromarray(m.reshape(FN, FN)).save(os.path.join(out, f'mask_{f}.png'))
    stats_f[f].update(valid=round(float((m == 0).mean()), 4), sky=round(float((m == 1).mean()), 4), car_person=round(float((m == 2).mean()), 4),
                      no_samples=round(float((m == 3).mean()), 4), kept=round(float(keep.mean()), 4), kept_of_valid=round(float(keep.sum() / max(1, (m == 0).sum())), 4),
                      depth_median_m=round(float(np.nanmedian(depth[m == 0])), 2) if (m == 0).any() else None)
    PH[f] = np.asarray(Image.open(PHOTO[f]).convert('RGB')).reshape(-1, 3)
    pk = np.zeros((FN, FN), bool); pk[::PSTEP, ::PSTEP] = True; pk = pk.reshape(-1) & keep
    Pts.append((fo['dun'][pk] * r[pk][:, None]) @ Rp.T + Cp); Cols.append(PH[f][pk])
P = np.concatenate(Pts).astype(np.float32); C = np.concatenate(Cols)
np.savez_compressed(os.path.join(out, 'points.npz'), P=P, C=C)
print(f'면 깊이 저장 · 뷰어 점 {len(P):,} · {time.time() - t0:.0f}초', flush=True)

# 5) 등장방형 (줄 묶음씩): 면 화소에서 가장 가까운 값을 읽는다
GW, GH = EQW, EQW // 2
eq_r = np.full((GH, GW), np.nan, np.float32); eq_sp = np.full((GH, GW), np.nan, np.float16); eq_n = np.zeros((GH, GW), np.uint8)
eq_k = np.zeros((GH, GW), bool); eq_c = np.zeros((GH, GW, 3), np.uint8)
yawc = np.radians((np.arange(GW) + 0.5) / GW * 360.0 - 180.0)
for r0 in range(0, GH, 256):
    rows = np.arange(r0, min(GH, r0 + 256))
    pit = np.radians(90.0 - (rows + 0.5) / GH * 180.0)
    YY, PP = np.meshgrid(yawc, pit)
    Gd = np.stack([np.sin(YY) * np.cos(PP), np.cos(YY) * np.cos(PP), np.sin(PP)], -1).reshape(-1, 3)
    fidx = np.full(len(Gd), -1, np.int8); pix = np.zeros(len(Gd), np.int64)
    for kf, f in enumerate(cube.FACES):
        d = Gd @ FR[f].T
        ok = (fidx < 0) & (d[:, 2] > 1e-6) & (np.abs(d[:, 0]) <= d[:, 2] * 1.0001) & (np.abs(d[:, 1]) <= d[:, 2] * 1.0001)
        u = np.clip(((FN / 2) * d[ok, 0] / d[ok, 2] + FN / 2).astype(int), 0, FN - 1); v = np.clip(((FN / 2) * d[ok, 1] / d[ok, 2] + FN / 2).astype(int), 0, FN - 1)
        pix[ok] = v * FN + u; fidx[ok] = kf
    R_, SP_, N_, K_, C_ = (np.full(len(Gd), np.nan, np.float32), np.full(len(Gd), np.nan, np.float16), np.zeros(len(Gd), np.uint8),
                           np.zeros(len(Gd), bool), np.zeros((len(Gd), 3), np.uint8))
    for kf, f in enumerate(cube.FACES):
        s = fidx == kf; px = pix[s]; fo = FO[f]
        rr = fo['r'][px].copy(); rr[fo['m'][px] != 0] = np.nan
        R_[s] = rr; SP_[s] = fo['spread'][px]; N_[s] = fo['n'][px]; K_[s] = fo['keep'][px]; C_[s] = PH[f][px]
    nr = len(rows)
    eq_r[rows] = R_.reshape(nr, GW); eq_sp[rows] = SP_.reshape(nr, GW); eq_n[rows] = N_.reshape(nr, GW); eq_k[rows] = K_.reshape(nr, GW); eq_c[rows] = C_.reshape(nr, GW, 3)
np.savez_compressed(os.path.join(out, 'rgbd.npz'), depth=eq_r, spread=eq_sp, n=eq_n, keep=eq_k, color=eq_c, Rp=Rp, Cp=Cp, abs_scale=ABS, grid=np.array([GW, GH]))
json.dump(dict(pano=PID, source=os.path.abspath(dd), abs_scale=ABS), open(os.path.join(out, 'da3_info.json'), 'w'))   # 비교 도구가 pano 를 읽는다
print(f'등장방형 {GW}×{GH} 저장 · {time.time() - t0:.0f}초', flush=True)

# 6) 점검 (이전 판과 같게: 4096×2048 격자의 남긴 광선, 그리고 깊이 있는 모든 광선)
sstep = max(1, GW // 4096)
er = eq_r[::sstep, ::sstep]; ek = eq_k[::sstep, ::sstep]
gy, gx = np.mgrid[0:GH:sstep, 0:GW:sstep]
yaw_ = np.radians((gx + 0.5) / GW * 360.0 - 180.0); pit_ = np.radians(90.0 - (gy + 0.5) / GH * 180.0)
DIRS = np.stack([np.sin(yaw_) * np.cos(pit_), np.cos(yaw_) * np.cos(pit_), np.sin(pit_)], -1)
chk = {}
mine = {iid for iid, (nm, _, _) in ims.items() if PID in nm}
P3 = []
if not POSE:
    with open(os.path.join(model, 'points3D.txt')) as fh:
        for l in fh:
            if l.startswith('#'):
                continue
            t = l.split()
            if mine & set(map(int, t[8:][0::2])):
                P3.append([float(x) for x in t[1:4]])
if P3:
    Xs = (np.array(P3) - Cp) @ Rp; ds = np.linalg.norm(Xs, axis=1); us = Xs / ds[:, None]
    yy = np.degrees(np.arctan2(us[:, 0], us[:, 1])); pp = np.degrees(np.arcsin(np.clip(us[:, 2], -1, 1)))
    cx = np.clip(((yy + 180) / 360 * GW).astype(int), 0, GW - 1); cy = np.clip(((90 - pp) / 180 * GH).astype(int), 0, GH - 1)
    for nm_, okk in (('kept', eq_k[cy, cx]), ('all_valid', np.isfinite(eq_r[cy, cx]))):
        rat = ds[okk] / eq_r[cy, cx][okk]; near = ds[okk] < 30
        chk[f'sfm_points_{nm_}'] = dict(n=int(okk.sum()), ratio_median=round(float(np.median(rat)), 3) if len(rat) else None,
                                         ratio_within_30m_median=round(float(np.median(rat[near])), 3) if near.any() else None, within_30m=int(near.sum()))
mp = os.path.join(R0, 'work', 'panos_all', MESHP, 'model.npz')
Rm5, Cm5 = pano_pose(MESHP)
if os.path.exists(mp) and Rm5 is not None:
    import open3d as o3d
    mz = np.load(mp); Vm = mz['vertices'].astype(np.float64)
    Vw = np.stack([-Vm[:, 0], Vm[:, 2], Vm[:, 1]], 1) @ Rm5.T + Cm5
    sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
    tm.vertex.positions = o3d.core.Tensor(Vw.astype(np.float32)); tm.triangle.indices = o3d.core.Tensor(mz['faces'].astype(np.int32)); sc.add_triangles(tm)
    for nm_, sel0 in (('kept', ek), ('all_valid', np.isfinite(er))):
        X = DIRS[sel0] * er[sel0][:, None]; dist = np.linalg.norm(X, axis=1); Pw = X @ Rp.T + Cp
        sel = (dist > 2) & (dist < 25)
        dm = sc.compute_distance(o3d.core.Tensor(Pw[sel][::3].astype(np.float32))).numpy()
        chk[f'naver_mesh_{nm_}'] = dict(pano=MESHP, n=int(len(dm)), dist_median_m=round(float(np.median(dm)), 3),
                                        within_0_5m=round(float((dm < 0.5).mean()), 3), within_1m=round(float((dm < 1.0).mean()), 3))
print('점검:', json.dumps(chk, ensure_ascii=False), flush=True)
json.dump(dict(pano=PID, source=os.path.abspath(dd), views=S, view_res=W, view_fov_deg=INFO.get('fov_deg'), face_res=FN, pairs=len(eqs),
               pair_logdiff_median=[before, after], view_scale_range=[float(SC.min()), float(SC.max())],
               ground_plane=dict(inliers=bn, h_pred=h_pred, abs_scale=float(ABS), abs_mode=ABSMODE, camh_abs_scale=float(CAMH / h_pred)), keep_rule=dict(spread_max=SPREAD, min_n=MINN),
               hybrid=dict(da3_faces=os.path.abspath(DA3F), e_low=ELO, e_high=EHI, band=BAND, blend=BLEND, k_low=K_LO, n_low=N_LO, k_high=K_HI, n_high=N_HI, fill=fill, view_cut=_cut),
               eq_grid=[GW, GH], faces=stats_f, points_for_viewer=int(len(P)), checks=chk, seconds=round(time.time() - t0, 1)),
          open(os.path.join(out, 'faces.json'), 'w'), ensure_ascii=False, indent=1)
print(f'끝: 면마다 {FN}×{FN} 깊이 → {out} · {time.time() - t0:.0f}초')
