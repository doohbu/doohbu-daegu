"""15-10절: 정합한 여러 파노라마의 DA3 면 깊이로 위에서 본 정사 영상을 만든다 (내부 전용: 사진 색).
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/multi_topdown.py <register 폴더> <out 폴더> [--var E] [--center SXE-8TBCNqMLn0QonR2xRg]
      [--res 0.02] [--half 25] [--max-splat 4] [--step 2] [--keep] [--only a,b,…] [--max-range 60]
입력: spot_register.py 의 poses.json (판마다 파노라마 회전 · 중심 · 축척 · 면 깊이 폴더) 과 register.json (up_world).
방법 [규칙]
1. 연직: register.json 의 up_world[--var] (네이버 메시 벽 연직을 그 판 자세로 옮긴 평균, 15-9 와 같은 근거) 가 z 가 되도록,
   가운데 파노라마 (--center) 카메라 중심을 축으로 가장 작게 돌린다. 모든 파노라마에 같은 회전을 쓴다 (정합을 깨지 않는다).
2. 점: 파노라마마다 면 화소를 --step 간격으로 (가림판 0, --keep 이면 퍼짐 ≤ 5 % · 표본 ≥ 3), m = 면 깊이 ÷ 그 폴더의 카메라 높이 축척 × 판의 축척.
   카메라에서 --max-range m (기본 60) 넘는 점은 뺀다: SAM 3 하늘 가림판이 놓친 하늘에 DA3 가 유한한 깊이 (카메라보다 중앙 69 m 위) 를 주어
   위에서 본 판의 6 % 칸에 하늘이 찍혔다 (19곳 첫 판). 둘레 건물 (높이 약 44 m, 수평 25 m 안) 은 52 m 안이다.
   칸 크기는 15-9 와 같다: 오른쪽 · 아래 이웃 화소 (--step 간격) 와의 수평 간격 (깊이가 이어질 때만, 아니면 거리 ÷ 1024 × --step), 반지름 --max-splat 칸까지.
3. 칸 고르기: 파노라마마다 위에서 본 판 (칸의 가장 높은 점) · 땅 판 (가장 낮은 점) 을 만든다. 칸마다 그 칸을 본 파노라마 가운데
   카메라가 수평으로 가장 가까운 것의 값을 쓴다 (가까운 카메라가 땅을 더 가파르게 · 촘촘히 본다. 여러 파노라마의 최솟값을 고르면 정합 · 깊이 잡음의 아래 꼬리가 뽑힌다).
4. 겹침 높이 차: 칸마다 카메라 15 m 안 파노라마들의 땅 판 높이 표준편차 (2곳 이상 본 칸) — 정합의 높이 어긋남을 본다.
4b. 땅 판 밀림 (위에서 본 뷰의 정합 잣대): 파노라마마다 땅 판 밝기를 4 cm 로 줄여 두고 (ground_gray4.npz), 카메라 12 m 안 두 파노라마가
   함께 본 땅 (두 카메라에서 모두 2–10 m) 의 길 표시를 SIFT 로 짝지어 이동 RANSAC 으로 밀림을 잰다 (tools/ground_match.py).
   길 칠 · 턱 · 맨홀은 날짜와 상관없이 같은 자리에 찍혀야 하므로, 밀림은 위에서 본 뷰에서 바로 보이는 정합 오차다. 밀림을 길 방향 (카메라 중심의 주성분) 과 가로로 나눈다.
   (처음 판의 밝기 기울기 정규상관은 아스팔트 결 · 그늘 때문에 봉우리가 약해 (0.15) 버렸다.)
5. 땅 위 높이 · 덮임: 15-9 와 같다 (땅 판 0.5 m 칸 10 분위 → 3×3 중앙값).
나오는 것 (<out>/): top_rgb.png · ground_rgb.png (RGBA), top_z.npy · ground_z.npy · top_hag.npy, src_pano.npy (int8, −1 = 빈 칸), ground_std.npy, ground_n.npy,
  ground_gray4.npz (파노라마마다 땅 판 밝기 4 cm, 사진에서 나온 값이라 내부 전용), ground_z4.npz (파노라마마다 땅 판 높이 4 cm), meta.json
"""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
from scipy import ndimage
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
RD, out = sys.argv[1], sys.argv[2]
VAR = arg('--var', 'E'); CEN = arg('--center', 'SXE-8TBCNqMLn0QonR2xRg'); RES = arg('--res', 0.02); HALF = arg('--half', 25.0)
MAXR = arg('--max-splat', 4); STEP = arg('--step', 2); KEEP = '--keep' in sys.argv; ONLY = arg('--only', ''); MAXRANGE = arg('--max-range', 60.0)
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
os.makedirs(out, exist_ok=True)
t0 = time.time()
POS = json.load(open(os.path.join(RD, 'poses.json')))[VAR]; REG = json.load(open(os.path.join(RD, 'register.json')))
PIDS = [p for p in REG['panos'] if p in POS and (not ONLY or p in ONLY.split(','))]
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}

up = np.array(REG['up_world'][VAR]['up'], float); up /= np.linalg.norm(up)
ez = np.array([0, 0, 1.0]); ax = np.cross(up, ez); s_ = np.linalg.norm(ax); c_ = float(up @ ez)
if s_ < 1e-12:
    Rc = np.eye(3)
else:
    k_ = ax / s_; Kx = np.array([[0, -k_[2], k_[1]], [k_[2], 0, -k_[0]], [-k_[1], k_[0], 0]]); Rc = np.eye(3) + s_ * Kx + (1 - c_) * Kx @ Kx
C0 = np.array(POS[CEN]['C'], float)
level = lambda X: (X - C0) @ Rc.T + C0
NG = int(round(2 * HALF / RES)); x0 = C0[0] - HALF; y1 = C0[1] + HALF
print(f'판 {VAR}: 파노라마 {len(PIDS)}, 연직 기울기 {REG["up_world"][VAR]["tilt_from_z_deg"]}° (방위 {REG["up_world"][VAR]["tilt_azimuth_deg"]}°) 를 바로잡음, '
      f'칸 {RES} m × {NG}², 면 화소 {STEP} 간격', flush=True)

best_d = np.full(NG * NG, np.inf, np.float32); src = np.full(NG * NG, -1, np.int8)
GRAY = {}                                                               # 4b: 파노라마마다 땅 판 밝기 (4 cm, NaN = 빈 칸)
ZG4 = {}                                                                # 파노라마마다 땅 판 높이 (4 cm, 고른 틀, NaN = 빈 칸) — ground_align.py 의 높이 · 기울기 맞춤용
TZ = np.full(NG * NG, np.nan, np.float32); GZ = np.full(NG * NG, np.nan, np.float32)
TC = np.zeros((NG * NG, 4), np.uint8); GC = np.zeros((NG * NG, 4), np.uint8)
gn = np.zeros(NG * NG, np.uint8); gs = np.zeros(NG * NG, np.float64); gss = np.zeros(NG * NG, np.float64)
yy_, xx_ = np.mgrid[0:NG, 0:NG]
cx_ = (x0 + (xx_ + 0.5) * RES).reshape(-1).astype(np.float32); cy_ = (y1 - (yy_ + 0.5) * RES).reshape(-1).astype(np.float32)
cams, npts = {}, 0
for n_, p in enumerate(PIDS):
    e = POS[p]; Rp = np.array(e['R_pano_to_world'], float); Cp = np.array(e['C'], float)
    absc = json.load(open(os.path.join(e['faces'], 'faces.json')))['ground_plane']['abs_scale']; fac = e['scale'] / absc
    Cl = level(Cp); cams[p] = Cl.tolist()
    P, COL, RAD = [], [], []
    for f in cube.FACES:
        d = np.load(os.path.join(e['faces'], f'depth_{f}.npy'))[STEP // 2::STEP, STEP // 2::STEP] * fac
        m = np.asarray(Image.open(os.path.join(e['faces'], f'mask_{f}.png')))[STEP // 2::STEP, STEP // 2::STEP]; FN = d.shape[0] * STEP
        ok = (m == 0) & np.isfinite(d)
        if KEEP:
            ok &= (np.load(os.path.join(e['faces'], f'spread_{f}.npy'))[STEP // 2::STEP, STEP // 2::STEP] <= 0.05) & \
                  (np.load(os.path.join(e['faces'], f'n_{f}.npy'))[STEP // 2::STEP, STEP // 2::STEP] >= 3)
        dd = np.where(ok, d, np.nan)
        jj, ii = np.meshgrid(np.arange(STEP // 2, FN, STEP) + 0.5, np.arange(STEP // 2, FN, STEP) + 0.5)
        Xp = np.stack([(jj - FN / 2) / (FN / 2) * dd, (ii - FN / 2) / (FN / 2) * dd, dd], -1) @ FR[f]
        r = np.linalg.norm(Xp, axis=-1); ok &= r < MAXRANGE
        X = level(Xp @ Rp.T + Cp); ld = np.log(r)
        fx = np.full(ok.shape, np.nan); fy = np.full(ok.shape, np.nan)
        cr = ok[:, :-1] & ok[:, 1:] & (np.abs(ld[:, 1:] - ld[:, :-1]) < 0.03 * STEP)
        fx[:, :-1] = np.where(cr, np.linalg.norm(X[:, 1:, :2] - X[:, :-1, :2], axis=-1), np.nan)
        cd = ok[:-1] & ok[1:] & (np.abs(ld[1:] - ld[:-1]) < 0.03 * STEP)
        fy[:-1] = np.where(cd, np.linalg.norm(X[1:, :, :2] - X[:-1, :, :2], axis=-1), np.nan)
        foot = np.fmax(fx, fy); foot = np.where(np.isfinite(foot), foot, r / 1024.0 * STEP)
        rad = np.clip(np.ceil(foot / RES / 2 - 0.5), 0, MAXR).astype(np.int8)
        col = np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', p, f + '.jpg')).convert('RGB'))[STEP // 2::STEP, STEP // 2::STEP]
        P.append(X[ok]); COL.append(col[ok]); RAD.append(rad[ok])
    P = np.concatenate(P); COL = np.concatenate(COL); RAD = np.concatenate(RAD); npts += len(P)
    col_ = np.floor((P[:, 0] - x0) / RES).astype(np.int64); row_ = np.floor((y1 - P[:, 1]) / RES).astype(np.int64)
    cells, zs, pis = [], [], []
    inb0 = (col_ >= -MAXR) & (col_ < NG + MAXR) & (row_ >= -MAXR) & (row_ < NG + MAXR)
    for r in range(MAXR + 1):
        sel = np.flatnonzero(inb0 & (RAD == r))
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                rr = row_[sel] + dy; cc = col_[sel] + dx
                k = (rr >= 0) & (rr < NG) & (cc >= 0) & (cc < NG)
                cells.append(rr[k] * NG + cc[k]); zs.append(P[sel[k], 2].astype(np.float32)); pis.append(sel[k].astype(np.int64))
    cells = np.concatenate(cells); zs = np.concatenate(zs); pis = np.concatenate(pis)
    o = np.lexsort((zs, cells)); cells, zs, pis = cells[o], zs[o], pis[o]
    st = np.flatnonzero(np.r_[True, cells[1:] != cells[:-1]]); en = np.r_[st[1:], len(cells)] - 1; uc = cells[st]
    dcell = np.hypot(cx_[uc] - Cl[0], cy_[uc] - Cl[1])
    win = dcell < best_d[uc]; w = uc[win]
    best_d[w] = dcell[win]; src[w] = n_
    TZ[w] = zs[en][win]; GZ[w] = zs[st][win]
    TC[w, :3] = COL[pis[en][win]]; TC[w, 3] = 255; GC[w, :3] = COL[pis[st][win]]; GC[w, 3] = 255
    near = dcell < 15; un = uc[near]; gz = zs[st][near].astype(np.float64)
    gn[un] += 1; gs[un] += gz; gss[un] += gz * gz
    gimg = np.full(NG * NG, np.nan, np.float32); gimg[uc] = COL[pis[st]].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    h2 = NG // 2
    zimg = np.full(NG * NG, np.nan, np.float32); zimg[uc] = zs[st]
    with np.errstate(all='ignore'):
        GRAY[p] = np.nanmean(gimg.reshape(NG, NG)[:h2 * 2, :h2 * 2].reshape(h2, 2, h2, 2), axis=(1, 3))
        ZG4[p] = np.nanmedian(zimg.reshape(NG, NG)[:h2 * 2, :h2 * 2].reshape(h2, 2, h2, 2).reshape(h2, 2, h2, 2).transpose(0, 2, 1, 3).reshape(h2, h2, 4), axis=2)
    del cells, zs, pis, o
    print(f'  [{n_ + 1}/{len(PIDS)}] {p[:8]} 점 {len(P):,} · 본 칸 {len(uc) / NG / NG * 100:.1f} % · 이긴 칸 {win.sum() / NG / NG * 100:.1f} % · {time.time() - t0:.0f}초', flush=True)

def pair_shifts():
    """4b: 파노라마마다 땅 판 밝기 (4 cm) 의 길 표시를 SIFT 로 짝지어 밀림을 잰다 (tools/ground_match.py)."""
    import ground_match
    pairs, _ = ground_match.match_pairs(os.path.join(out, 'ground_gray4.npz'))
    return dict(ground_match.summary(pairs, [cams[p] for p in PIDS]), per_pair=pairs)


np.savez_compressed(os.path.join(out, 'ground_gray4.npz'), **{p: GRAY[p].astype(np.float16) for p in PIDS}, _cams=np.array([cams[p] for p in PIDS]), _pids=np.array(PIDS),
                    _x0=x0, _y1=y1, _res=RES * 2)
np.savez_compressed(os.path.join(out, 'ground_z4.npz'), **{p: ZG4[p].astype(np.float32) for p in PIDS}, _cams=np.array([cams[p] for p in PIDS]), _pids=np.array(PIDS),
                    _x0=x0, _y1=y1, _res=RES * 2)
PS = pair_shifts() if '--no-pair-shift' not in sys.argv else None
if PS:
    print('땅 판 밀림:', json.dumps({k: v for k, v in PS.items() if k != 'per_pair'}, ensure_ascii=False), flush=True)
with np.errstate(all='ignore'):
    gstd = np.where(gn >= 2, np.sqrt(np.maximum(gss / np.maximum(gn, 1) - (gs / np.maximum(gn, 1)) ** 2, 0)), np.nan).astype(np.float32)
# 땅 높이 (0.5 m 칸) · 땅 위 높이
B = max(1, int(round(0.5 / RES))); NB = NG // B
g = GZ.reshape(NG, NG)[:NB * B, :NB * B].reshape(NB, B, NB, B).transpose(0, 2, 1, 3).reshape(NB, NB, B * B)
with np.errstate(all='ignore'):
    G05 = np.nanpercentile(g, 10, axis=2)
G05 = ndimage.generic_filter(G05, np.nanmedian, size=3, mode='nearest')
Gpad = np.full((NG, NG), np.nan, np.float32); Gpad[:NB * B, :NB * B] = np.repeat(np.repeat(G05, B, 0), B, 1)
top_hag = TZ.reshape(NG, NG) - Gpad
dist = np.hypot(cx_ - C0[0], cy_ - C0[1]).reshape(NG, NG)
cover = {}
for a_, b_ in ((0, 5), (5, 10), (10, 15), (15, 25)):
    ring = (dist >= a_) & (dist < b_)
    cover[f'{a_}–{b_} m'] = dict(top=round(float(np.isfinite(TZ.reshape(NG, NG)[ring]).mean()), 3), ground=round(float(np.isfinite(GZ.reshape(NG, NG)[ring]).mean()), 3))
box = round(float(np.isfinite(GZ).mean()), 3)
gsv = gstd[np.isfinite(gstd)]
dcam = np.min(np.stack([np.hypot(cx_ - c[0], cy_ - c[1]) for c in cams.values()]), 0)
gstd_near = gstd[np.isfinite(gstd) & (dcam < 5)]
Image.fromarray(TC.reshape(NG, NG, 4)).save(os.path.join(out, 'top_rgb.png')); Image.fromarray(GC.reshape(NG, NG, 4)).save(os.path.join(out, 'ground_rgb.png'))
np.save(os.path.join(out, 'top_z.npy'), TZ.reshape(NG, NG)); np.save(os.path.join(out, 'ground_z.npy'), GZ.reshape(NG, NG)); np.save(os.path.join(out, 'top_hag.npy'), top_hag.astype(np.float32))
np.save(os.path.join(out, 'src_pano.npy'), src.reshape(NG, NG)); np.save(os.path.join(out, 'ground_std.npy'), gstd.reshape(NG, NG)); np.save(os.path.join(out, 'ground_n.npy'), gn.reshape(NG, NG))
meta = dict(source=os.path.abspath(RD), var=VAR, panos=PIDS, center=CEN, res_m=RES, half_m=HALF, grid=NG, max_range_m=MAXRANGE, x0=float(x0), y1=float(y1), cam=C0.tolist(), cams_level=cams,
            up=REG['up_world'][VAR], R_level=Rc.tolist(), step=STEP, keep_rule=dict(spread_max=0.05, min_n=3) if KEEP else None, points=int(npts),
            cover=cover, cover_box=box, src_share={p: round(float((src == i).mean()), 4) for i, p in enumerate(PIDS)},
            ground_shift=PS,
            ground_std=dict(cells=int(len(gsv)), median_m=round(float(np.median(gsv)), 3) if len(gsv) else None, p90_m=round(float(np.percentile(gsv, 90)), 3) if len(gsv) else None,
                            within_5m_of_a_camera_median_m=round(float(np.median(gstd_near)), 3) if len(gstd_near) else None),
            seconds=round(time.time() - t0, 1))
json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), ensure_ascii=False, indent=1)
print('덮임', json.dumps(cover, ensure_ascii=False), '상자', box); print('땅 높이 표준편차', json.dumps(meta['ground_std'], ensure_ascii=False))
print(f'끝 {time.time() - t0:.0f}초 → {out}')
