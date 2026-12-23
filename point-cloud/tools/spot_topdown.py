"""15-9절: 한 파노라마의 사진 화소 깊이 (depth_to_faces.py 출력) 로 위에서 본 정사 영상을 만든다 (내부 전용: 사진 색).
사용자 "네, 만들기" (위에서 본 뷰). 사용:
  ~/apt-recon/venv/bin/python -I -W ignore tools/spot_topdown.py <면 깊이 폴더> <out 폴더> [--res 0.02] [--half 25] [--up json:<naver_up.json>|walls|pano|v5] [--max-splat 4] [--keep --spread 0.05 --min-n 3]
방법 [규칙]
1. 연직: 네이버 파노라마의 위 (+z) 는 중력이 아니라 길 면의 법선이다 [추정, 15-9절: 내리막 · 오르막으로 달린 두 파노라마에서 벽 연직이 늘 오르막 쪽으로 5° 기운다].
   - --up json:<파일>: tools/naver_up.py --target 결과. 이웃 파노라마의 네이버 메시 (깊이 모델과 따로 만들어진 자료) 벽으로 잰 연직을 SfM 상대 회전으로 옮긴 평균이다 (15-9 기본).
   - --up walls: 이 깊이 자체의 벽으로 잰다. 단안 깊이는 벽을 사진의 위에 맞추려 해 기울기를 작게 잰다 [추정: SXE 에서 DA3 3.7°, Depth Pro 1.5°, 메시 6.4°].
     벽 · 기둥 같은 연직면의 법선은 수평이다. 면 깊이에서 4 화소 이웃으로 법선을 낸다 (4–30 m, 로그 깊이 차 0.03 안으로 이어진 곳).
     연직 후보와 6° 안으로 수평인 법선의 산포 행렬에서 가장 작은 고유벡터를 새 연직으로 쓴다. 파노라마 z 에서 시작해 문턱 25 → 15 → 10 → 6° 로 좁히고, 바뀜이 0.01° 아래가 될 때까지 6° 로 되풀이한다.
     옆면 넷을 따로 재어 퍼짐을 남긴다.
   - --up pano: 파노라마 z 를 연직으로 쓴다. --up v5: 한 자리 SfM 이 v5 에 놓은 그대로 쓴다 (비교용).
2. 틀: 파노라마 틀 점을 v5 로 옮긴 뒤 (rgbd.npz 의 Rp, Cp), 잰 연직이 v5 z 가 되도록 카메라 중심을 축으로 가장 작게 돌린다. 수평 방위는 되도록 그대로 둔다.
3. 점: 가림판 0 인 모든 면 화소 (하늘 · 차 · 사람 · 표본 없음은 뺀다). --keep 이면 뷰끼리 퍼짐 ≤ --spread · 표본 ≥ --min-n 인 화소만 쓴다 (먼 곳 방사형 번짐을 줄인다). 색은 사진 그 화소.
4. 그리기: --res m 칸, 카메라 중심 ±--half m, 북쪽이 위.
   - 점마다 오른쪽 · 아래 이웃 화소와의 수평 간격 (깊이가 이어질 때만, 아니면 거리 ÷ 1024) 만큼 네모로 찍는다. 반지름은 --max-splat 칸까지다. 그보다 성긴 먼 곳은 빈 칸으로 남는다.
   - 위에서 본 판 (top): 칸마다 가장 높은 점이 이긴다. 나무 · 지붕이 땅을 가린다 (항공 사진과 같다).
   - 땅 판 (ground): 칸마다 가장 낮은 점이 이긴다. 나무 밑 길이 보인다.
5. 땅 높이: 땅 판 높이를 0.5 m 칸의 10 분위로 모으고 3×3 중앙값으로 편다. 점마다 땅 위 높이 (hag) 를 낸다.
6. 윤곽 대조: 카메라에서 35 m 안 V-World 윤곽 (단지 동 · 둘레 건물) 의 변 (4 m 이상) 마다, 땅 위 2–25 m 점 가운데 변에 수직 3 m 안 · 변 안쪽 (양 끝 1 m 뺌) 점의
   부호 거리 (건물 밖 +) 히스토그램 (0.1 m 칸, 0.5 m 창) 꼭대기 = 벽 자리, 그 ±1 m 안 점의 중앙 절대 편차 = 위에서 본 벽 두께. 점 300 개 넘는 변만 센다.
나오는 것 (<out>/): top_rgb.png · ground_rgb.png (RGBA, 빈 칸 투명), top_z.npy · ground_z.npy · top_hag.npy (float32, NaN = 빈 칸), meta.json (틀 · 연직 · 덮임 · 윤곽 대조).
"""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
from scipy import ndimage
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
src, out = sys.argv[1], sys.argv[2]
RES = arg('--res', 0.02); HALF = arg('--half', 25.0); UPM = arg('--up', 'walls'); MAXR = arg('--max-splat', 4)
KEEP = '--keep' in sys.argv; SPREAD = arg('--spread', 0.05); MINN = arg('--min-n', 3)
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
os.makedirs(out, exist_ok=True)
t0 = time.time()
z_ = np.load(os.path.join(src, 'rgbd.npz')); Rp, Cp = z_['Rp'], z_['Cp']; del z_
PID = json.load(open(os.path.join(src, 'da3_info.json')))['pano']
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}

# 면마다 파노라마 틀 점 (화소 격자 그대로)
FX, FOK, FCOL = {}, {}, {}
for f in cube.FACES:
    d = np.load(os.path.join(src, f'depth_{f}.npy')); m = np.asarray(Image.open(os.path.join(src, f'mask_{f}.png'))); FN = d.shape[0]
    ok = (m == 0) & np.isfinite(d)
    if KEEP:                                                           # 15-4 · 15-8 의 남김 규칙 (뷰끼리 퍼짐 ≤ --spread · 표본 ≥ --min-n)
        ok &= (np.load(os.path.join(src, f'spread_{f}.npy')) <= SPREAD) & (np.load(os.path.join(src, f'n_{f}.npy')) >= MINN)
    dd = np.where(ok, d, np.nan)
    jj, ii = np.meshgrid(np.arange(FN) + 0.5, np.arange(FN) + 0.5)
    FX[f] = np.stack([(jj - FN / 2) / (FN / 2) * dd, (ii - FN / 2) / (FN / 2) * dd, dd], -1) @ FR[f]
    FOK[f] = ok
    FCOL[f] = np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', PID, f + '.jpg')).convert('RGB'))
print(f'면 점 읽음 {time.time() - t0:.0f}초', flush=True)


# 1) 연직
def wall_normals(faces, S=4):
    N = []
    for f in faces:
        X = FX[f]; r = np.linalg.norm(X, axis=-1); ld = np.log(r)
        a = X[S:-S, 2 * S:] - X[S:-S, :-2 * S]; b = X[2 * S:, S:-S] - X[:-2 * S, S:-S]
        n = np.cross(a, b); nn = np.linalg.norm(n, axis=-1)
        cont = (np.abs(ld[S:-S, 2 * S:] - ld[S:-S, :-2 * S]) < 0.03) & (np.abs(ld[2 * S:, S:-S] - ld[:-2 * S, S:-S]) < 0.03)
        rr = r[S:-S, S:-S]
        ok = np.isfinite(nn) & (nn > 0) & cont & (rr > 4) & (rr < 30)
        N.append((n[ok] / nn[ok][:, None])[::7])
    return np.concatenate(N)


def fit_up(N, up0):
    up = up0.copy(); hist = []
    for th in (25, 15, 10, 6) + (6,) * 20:
        w = np.abs(N @ up) < math.sin(math.radians(th))
        ev, V = np.linalg.eigh(N[w].T @ N[w]); new = V[:, 0] * np.sign(V[2, 0])
        ch = math.degrees(math.acos(min(1.0, abs(float(new @ up))))); up = new; hist.append((th, int(w.sum()), round(ch, 3)))
        if th == 6 and ch < 0.01 and len(hist) > 4:
            break
    return up, hist


upinfo = {'mode': UPM}
if UPM == 'walls':
    N = wall_normals(('front', 'right', 'back', 'left'))
    up_p, hist = fit_up(N, np.array([0, 0, 1.0]))
    per = {}
    for f in ('front', 'right', 'back', 'left'):
        uf, _ = fit_up(wall_normals((f,)), up_p)
        per[f] = round(math.degrees(math.acos(min(1.0, float(uf @ up_p)))), 2)
    upinfo.update(normals=int(len(N)), iterations=hist[-1:], per_face_angle_to_all_deg=per)
elif UPM.startswith('json:'):                                          # tools/naver_up.py --target 결과 (이웃 네이버 메시의 벽 연직)
    tj = json.load(open(UPM[5:]))['target']; assert tj['pano'] == PID, (tj['pano'], PID)
    up_p = np.array(tj['up_pano_frame'], float); up_p /= np.linalg.norm(up_p)
    upinfo.update(source=UPM[5:], neighbors=tj['neighbors'], neighbor_spread_max_deg=tj['neighbor_spread_max_deg'])
elif UPM == 'pano':
    up_p = np.array([0, 0, 1.0])
else:
    up_p = Rp.T @ np.array([0, 0, 1.0])
up_v5 = Rp @ up_p
ez = np.array([0, 0, 1.0]); ax = np.cross(up_v5, ez); s = np.linalg.norm(ax); c = float(up_v5 @ ez)
if s < 1e-12:
    Rc = np.eye(3)
else:
    k = ax / s; Kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    Rc = np.eye(3) + s * Kx + (1 - c) * Kx @ Kx
RT = Rc @ Rp                                                           # 파노라마 틀 → 고른 v5 틀
upinfo.update(up_pano_frame=np.round(up_p, 5).tolist(), angle_to_pano_z_deg=round(math.degrees(math.acos(min(1, up_p[2]))), 2),
              angle_to_v5_z_deg=round(math.degrees(math.acos(min(1, float(up_v5[2])))), 2),
              tilt_dir_in_pano_frame_deg=round(math.degrees(math.atan2(up_p[0], up_p[1])), 1), tilt_azimuth_in_v5_deg=round(math.degrees(math.atan2(up_v5[0], up_v5[1])), 1))
print('연직:', json.dumps(upinfo, ensure_ascii=False), flush=True)

# 2–3) 점 · 칸 크기
P, COL, RAD = [], [], []
for f in cube.FACES:
    X = FX[f] @ RT.T + Cp; ok = FOK[f]; r = np.linalg.norm(FX[f], axis=-1); ld = np.log(r)
    fx = np.full(ok.shape, np.nan); fy = np.full(ok.shape, np.nan)
    cr = ok[:, :-1] & ok[:, 1:] & (np.abs(ld[:, 1:] - ld[:, :-1]) < 0.03)
    fx[:, :-1] = np.where(cr, np.linalg.norm(X[:, 1:, :2] - X[:, :-1, :2], axis=-1), np.nan)
    cd = ok[:-1] & ok[1:] & (np.abs(ld[1:] - ld[:-1]) < 0.03)
    fy[:-1] = np.where(cd, np.linalg.norm(X[1:, :, :2] - X[:-1, :, :2], axis=-1), np.nan)
    foot = np.fmax(fx, fy); foot = np.where(np.isfinite(foot), foot, r / 1024.0)
    rad = np.clip(np.ceil(foot / RES / 2 - 0.5), 0, MAXR).astype(np.int8)
    P.append(X[ok]); COL.append(FCOL[f][ok]); RAD.append(rad[ok])
P = np.concatenate(P).astype(np.float64); COL = np.concatenate(COL); RAD = np.concatenate(RAD)
NG = int(round(2 * HALF / RES)); x0 = Cp[0] - HALF; y1 = Cp[1] + HALF
col_ = np.floor((P[:, 0] - x0) / RES).astype(np.int64); row_ = np.floor((y1 - P[:, 1]) / RES).astype(np.int64)
print(f'점 {len(P):,} · 칸 반지름 0/1/2/3/4: {[int((RAD == k).sum()) for k in range(MAXR + 1)]} · {time.time() - t0:.0f}초', flush=True)

# 4) 칸마다 가장 높은 · 가장 낮은 점
cells, zs, pis = [], [], []
inb0 = (col_ >= -MAXR) & (col_ < NG + MAXR) & (row_ >= -MAXR) & (row_ < NG + MAXR)
for r in range(MAXR + 1):
    sel = np.flatnonzero(inb0 & (RAD == r))
    if not len(sel):
        continue
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            rr = row_[sel] + dy; cc = col_[sel] + dx
            k = (rr >= 0) & (rr < NG) & (cc >= 0) & (cc < NG)
            cells.append(rr[k] * NG + cc[k]); zs.append(P[sel[k], 2].astype(np.float32)); pis.append(sel[k].astype(np.int64))
cells = np.concatenate(cells); zs = np.concatenate(zs); pis = np.concatenate(pis)
o = np.lexsort((zs, cells)); cells, zs, pis = cells[o], zs[o], pis[o]
st = np.flatnonzero(np.r_[True, cells[1:] != cells[:-1]]); en = np.r_[st[1:], len(cells)] - 1
uc = cells[st]
top_z = np.full(NG * NG, np.nan, np.float32); gr_z = np.full(NG * NG, np.nan, np.float32)
top_c = np.zeros((NG * NG, 4), np.uint8); gr_c = np.zeros((NG * NG, 4), np.uint8)
top_z[uc] = zs[en]; gr_z[uc] = zs[st]
top_c[uc, :3] = COL[pis[en]]; top_c[uc, 3] = 255; gr_c[uc, :3] = COL[pis[st]]; gr_c[uc, 3] = 255
del cells, zs, pis, o
print(f'칸 채움 {len(uc) / NG / NG * 100:.1f} % · {time.time() - t0:.0f}초', flush=True)

# 5) 땅 높이 (0.5 m 칸) · 땅 위 높이
B = max(1, int(round(0.5 / RES))); NB = NG // B
g = gr_z[:NB * B * NB * B].reshape(NG, NG)[:NB * B, :NB * B].reshape(NB, B, NB, B).transpose(0, 2, 1, 3).reshape(NB, NB, B * B)
with np.errstate(all='ignore'):
    G05 = np.nanpercentile(g, 10, axis=2)
G05 = ndimage.generic_filter(G05, np.nanmedian, size=3, mode='nearest')
Gfull = np.repeat(np.repeat(G05, B, 0), B, 1)
Gpad = np.full((NG, NG), np.nan, np.float32); Gpad[:NB * B, :NB * B] = Gfull
top_hag = top_z.reshape(NG, NG) - Gpad
br = np.clip(row_ // B, 0, NB - 1); bc = np.clip(col_ // B, 0, NB - 1)
hag = P[:, 2] - G05[br, bc]

# 덮임 (카메라에서 수평 거리 고리)
yy_, xx_ = np.mgrid[0:NG, 0:NG]
dist = np.hypot(x0 + (xx_ + 0.5) * RES - Cp[0], y1 - (yy_ + 0.5) * RES - Cp[1])
cover = {}
for a_, b_ in ((0, 5), (5, 10), (10, 15), (15, 25)):
    ring = (dist >= a_) & (dist < b_)
    cover[f'{a_}–{b_} m'] = dict(top=round(float(np.isfinite(top_z.reshape(NG, NG)[ring]).mean()), 3), ground=round(float(np.isfinite(gr_z.reshape(NG, NG)[ring]).mean()), 3))

# 6) 윤곽 대조
vw = json.load(open(os.path.join(R0, 'work', 'vworld_outlines.json')))
rings = [(k, np.asarray(r, float)[:, :2]) for k, v in vw['towers'].items() for r in v['rings']] + [(f"c{i}", np.asarray(c['xy'], float)[:, :2]) for i, c in enumerate(vw['context'])]
el = (hag > 2) & (hag < 25)
PE = P[el, :2]
edges = []
for name, ring in rings:
    if np.hypot(*(ring.mean(0) - Cp[:2])) > 120:
        continue
    area = 0.5 * np.sum(ring[:-1, 0] * ring[1:, 1] - ring[1:, 0] * ring[:-1, 1])
    for a, b in zip(ring[:-1], ring[1:]):
        ab = b - a; Lh = float(np.linalg.norm(ab))
        if Lh < 4:
            continue
        t_ = np.clip(((Cp[:2] - a) @ ab) / (Lh * Lh), 0, 1)
        if np.linalg.norm(a + t_ * ab - Cp[:2]) > 35:
            continue
        u = ab / Lh; nrm = np.array([u[1], -u[0]]) * (1 if area > 0 else -1)          # 반시계 고리면 오른쪽 법선이 밖
        rel = PE - a; along = rel @ u; sd = rel @ nrm
        k = (along > 1) & (along < Lh - 1) & (np.abs(sd) <= 3)
        if k.sum() < 300:
            continue
        h, e = np.histogram(sd[k], bins=60, range=(-3, 3)); hs = np.convolve(h, np.ones(5) / 5, mode='same')
        mode = float((e[np.argmax(hs)] + e[np.argmax(hs) + 1]) / 2)
        near = sd[k][np.abs(sd[k] - mode) <= 1]
        edges.append(dict(outline=name, length_m=round(Lh, 1), dist_m=round(float(np.linalg.norm(a + t_ * ab - Cp[:2])), 1), points=int(k.sum()),
                          wall_offset_m=round(mode, 2), wall_thickness_mad_m=round(float(np.median(np.abs(near - np.median(near)))), 3) if len(near) else None))
edges.sort(key=lambda e: e['dist_m'])

Image.fromarray(top_c.reshape(NG, NG, 4)).save(os.path.join(out, 'top_rgb.png'))
Image.fromarray(gr_c.reshape(NG, NG, 4)).save(os.path.join(out, 'ground_rgb.png'))
np.save(os.path.join(out, 'top_z.npy'), top_z.reshape(NG, NG)); np.save(os.path.join(out, 'ground_z.npy'), gr_z.reshape(NG, NG)); np.save(os.path.join(out, 'top_hag.npy'), top_hag.astype(np.float32))
meta = dict(pano=PID, source=os.path.abspath(src), keep_rule=dict(spread_max=SPREAD, min_n=MINN) if KEEP else None, res_m=RES, half_m=HALF, grid=NG, x0=x0, y1=y1, cam=Cp.tolist(), up=upinfo, R_level=RT.tolist(),
            points=int(len(P)), filled=round(len(uc) / NG / NG, 4), cover=cover, ground_z_at_cam=float(G05[NB // 2, NB // 2]) if NB else None,
            outline_edges=edges, outline_summary=dict(edges=len(edges), offset_abs_median_m=round(float(np.median([abs(e['wall_offset_m']) for e in edges])), 2) if edges else None,
                                                      thickness_median_m=round(float(np.median([e['wall_thickness_mad_m'] for e in edges])), 3) if edges else None),
            seconds=round(time.time() - t0, 1))
json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), ensure_ascii=False, indent=1)
print('덮임', json.dumps(cover, ensure_ascii=False)); print('윤곽 대조', json.dumps(meta['outline_summary'], ensure_ascii=False))
for e in edges[:8]:
    print('  ', e)
print(f'끝 {time.time() - t0:.0f}초 → {out}')
