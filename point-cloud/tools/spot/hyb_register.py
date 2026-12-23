"""[14절 hyb_register.py] tools/spot_register.py 를 고치지 않고 복사해 고친 것 (2026-12-05). 바뀐 곳은 '# [14절]' 로 표시했다.
- 남김 규칙의 '표본 ≥ 3' 을 --min-n (기본 1) 로 바꾼다. 섞은 판 (12–13절) 의 면 화소 표본은 1–3 이기 때문이다. 나머지는 원래 도구와 같다.
- cube.py 는 runs/streetview-recon/tools 에서 읽는다.
원래 설명: 15-10절: VGGT-Ω 자세로 여러 파노라마의 DA3 면 깊이 점을 한 틀에 모으고, 정합을 잰다 (내부 전용: 사진 색 점).
사용자 "VGGT-omega로 자세 맞추고 DA3로 복원한 점을 정합해봐".
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/spot_register.py <spot 폴더 (work/spot_vo)> [--ref-full work/vggt_omega_full/views_world.npz]
      [--colmap work/spot_SXE/colmap/sparse/0] [--naver-up work/spot_SXE/naver_up.json] [--step 4] [--icp-rounds 3] [--only-load] [--add-var G]
--add-var: 앞서 poses.json 에 더해 둔 판 (tools/ground_align.py 의 G) 을 그대로 읽어 같은 잣대로 잰다 (그 판은 다시 풀지 않는다).
입력 (<spot>/): ids.txt · index.csv, vo/views_world.npz · vo/fused_graph.npz (VGGT-Ω 국소 그래프, vggt_graph.py), faces/<pid>/ (depth_to_faces.py)
방법 [규칙]
1. 틀 · 축척: 국소 그래프는 짧은 거리 (약 30 m) 의 GPS 로 축척을 정한다. 날짜마다 GPS 가 1–3 m 어긋나 축척이 틀릴 수 있다.
   그래서 전체 실행 VGGT-Ω (365곳, 메시 거리 비 1.000) 과 겹치는 파노라마로 닮음 변환해 그 틀 (v5) 로 옮긴다.
   회전은 파노라마 회전의 평균이다. 축척 · 이동은 그 회전을 고정한 최소제곱이다. 카메라 중심이 거의 한 줄이라 중심만으로는 길 축 둘레 회전이 정해지지 않는다.
2. 파노라마마다 DA3 축척 (DA3 단위 → m)
   - VGGT-Ω: 그 파노라마 뷰의 VGGT-Ω 점 (fused_graph, 신뢰도 분위 0.7) 거리 ÷ 같은 방향의 DA3 거리 (남긴 광선) 의 중앙값. 3–30 m 점만 쓴다.
   - 카메라 높이: depth_to_faces 의 땅 평면 축척 (카메라 높이 2.40 m) — 비교용.
3. 점: 면 화소 --step 간격, 남김 규칙 (가림판 0 · 퍼짐 ≤ 5 % · 표본 ≥ 3), 카메라에서 2–25 m.
4. 자세 판 (같은 DA3 점, 놓는 자세 · 축척만 다르다)
   - A: VGGT-Ω (1 의 틀) + VGGT-Ω 축척 (기본)
   - B: VGGT-Ω + 카메라 높이 축척
   - C: VGGT 없이: GPS 수평 + v5 땅 + 2.40 m 높이 + 네이버 방향 (pitch · roll 0) + 카메라 높이 축척
   - D: 15절 한 자리 COLMAP (46곳 SfM, 15-8 이 쓴 자세) 을 1 과 같은 방법으로 같은 틀에 옮김 + 카메라 높이 축척
   - F: GPS 수평 위치 + A 의 회전 · 높이 · 축척 (GPS 위치 오차만 따로 본다)
   - E: A 에서 시작해 점 → 면 ICP 로 다듬음 (파노라마마다 다른 모든 파노라마 점에, 축척 고정, 바퀴마다 짝 거리 0.5 → 0.3 → 0.2 m). 평균 보정은 뺀다.
5. 잣대
   - 쌍 겹침 거리: 카메라 15 m 안 파노라마 쌍마다 i 의 점 (2–20 m) 에서 j 의 점 (2–20 m) 까지 가장 가까운 거리. 1 m 안이면 겹침으로 본다.
     겹침 점의 중앙값과 0.1 · 0.2 m 안 비율을 i→j · j→i 평균으로 낸다. 이 값은 어긋날수록 짝이 줄어 치우칠 수 있다 (두 곳 시험: GPS 위치 판이 메시로는 나쁜데 이 값은 작았다).
   - 쌍 깊이 일치 (주 잣대): i 의 점 (2–20 m) 을 j 의 자리에서 본 거리와 j 의 DA3 거리 (같은 방향, 남긴 광선) 의 비가 3 · 5 % 안인 비율.
     가려진 점 · j 앞의 빈 곳에 뜬 점도 분모에 넣는다. 그래서 어긋날수록 값이 줄어든다. 5 % 안 점의 로그 차 중앙도 낸다.
   - 네이버 메시 거리: 메시가 있는 파노라마 k 의 메시를 같은 판의 자세로 놓는다. 다른 파노라마 점 (메시 카메라 3–25 m 안) 의 메시 거리 중앙 · 0.5 m 안 비율을 낸다.
     같은 파노라마 점과 그 메시의 거리 (자세와 무관, DA3 형상 · 축척만) 도 낸다.
     메시가 있는 파노라마는 자기 DA3 거리 ÷ 메시 거리 (같은 광선, 로그 차 0.3 안) 의 중앙을 올려본각 띠 (아래 −15° 밑 · 수평 ±15° · 위 15° 위) 별로 낸다.
     자세와 무관하게 축척과 '땅 대 벽' 형상 치우침을 본다.
   - ICP 보정량 (E − A): 파노라마마다 이동 · 회전.
6. 연직: 네이버 메시 벽 연직 (naver_up.json, 15-9) 을 파노라마 틀로 옮겨 두고, 판마다 메시 파노라마의 자세로 세계 틀에 옮긴 평균을 낸다 (위에서 본 뷰가 쓴다).
   다른 곳들의 평균에서 6° 넘게 벗어난 파노라마는 하나씩 뺀다 (19곳: 8Jv2 가 11° 벗어나 빠짐). --up-only 면 poses.json 의 모든 판으로 연직만 다시 낸다.
나오는 것 (<spot>/register/): register.json, poses.json (판마다 파노라마 회전 (파노라마 틀 → 세계) · 중심 · 축척), fused_A.npz · fused_E.npz (P, C 색, pano)
"""
import csv, json, math, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))   # [14절] cube.py 자리
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
import open3d as o3d
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
SP = sys.argv[1]
MINN = arg('--min-n', 1)   # [14절]
REF = arg('--ref-full', 'work/vggt_omega_full/views_world.npz'); COLMAP = arg('--colmap', 'work/spot_SXE/colmap/sparse/0')
NUP = arg('--naver-up', 'work/spot_SXE/naver_up.json'); STEP = arg('--step', 4); ROUNDS = arg('--icp-rounds', 3)
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..', '..', '..')   # [14절] work/spot_lab/tools → runs/streetview-recon
OUT = os.path.join(SP, 'register'); os.makedirs(OUT, exist_ok=True)
ADD = tuple(v for v in arg('--add-var', '').split(',') if v)              # 앞서 poses.json 에 더해 둔 판 (예: ground_align.py 의 G) 도 잰다
OLD = json.load(open(os.path.join(OUT, 'poses.json'))) if ADD else {}
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}
t0 = time.time()
rng = np.random.default_rng(0)


def ang(M):
    return float(np.degrees(np.arccos(np.clip((np.trace(M) - 1) / 2, -1, 1))))


def proj_rot(M):
    U, _, Vt = np.linalg.svd(M); D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(U @ Vt)); return U @ D @ Vt


def frame_fit(RA, CA, RB, CB):
    """A 틀 → B 틀 닮음: 회전 = mean(R_B R_Aᵀ) (파노라마 → 세계 회전끼리), 축척 · 이동 = 회전 고정 최소제곱. 반환 (s, R, t, 회전 차 °, 중심 차 m)."""
    Rr = proj_rot(sum(rb @ ra.T for ra, rb in zip(RA, RB)))
    A = np.array([Rr @ c for c in CA]); B = np.array(CB); am, bm = A.mean(0), B.mean(0)
    s = float(((A - am) * (B - bm)).sum() / ((A - am) ** 2).sum()); t = bm - s * am
    return s, Rr, t, [ang(rb.T @ Rr @ ra) for ra, rb in zip(RA, RB)], np.linalg.norm(s * A + t - B, axis=1).tolist()


# --- 입력 ---
IDS = open(os.path.join(SP, 'ids.txt')).read().strip().split(',')
IDX = {r['pano_id']: r for r in csv.DictReader(open(os.path.join(SP, 'index.csv'), encoding='utf-8'))}
V = np.load(os.path.join(SP, 'vo', 'views_world.npz')); vp = list(V['pano_pids'])
F = np.load(REF); fp = list(F['pano_pids'])
Rl = {p: V['pano_R'][vp.index(p)].T for p in vp}; Cl = {p: V['pano_C'][vp.index(p)] for p in vp}          # 파노라마 틀 → 국소 세계
common = [p for p in vp if p in fp]                                                                       # 틀 맞춤은 국소 그래프의 모든 파노라마로
s_fix, R_fix, t_fix, e_fix, c_fix = frame_fit([Rl[p] for p in common], [Cl[p] for p in common],
                                               [F['pano_R'][fp.index(p)].T for p in common], [F['pano_C'][fp.index(p)] for p in common])
print(f'국소 VGGT-Ω → 전체 실행 틀: 공통 {len(common)}곳, 축척 {s_fix:.4f}, 틀 회전 {ang(R_fix):.2f}°, 파노라마 회전 차 중앙 {np.median(e_fix):.2f}°, '
      f'중심 차 중앙 {np.median(c_fix):.2f} m', flush=True)
POSE = {'A': {}, 'B': {}, 'C': {}, 'D': {}, 'F': {}}
for p in IDS:
    POSE['A'][p] = [R_fix @ Rl[p], s_fix * R_fix @ Cl[p] + t_fix]
POSE['B'] = POSE['A']                                                   # B 는 A 와 같은 자세, 축척만 카메라 높이

# 한 자리 COLMAP
FRc = FR


def read_colmap(path):
    L = [l for l in open(os.path.join(path, 'images.txt')) if not l.startswith('#')]; ims = []
    for k in range(0, len(L), 2):
        t = L[k].split()
        if len(t) < 10:
            continue
        qw, qx, qy, qz, tx, ty, tz = map(float, t[1:8])
        Rw = np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                       [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                       [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
        ims.append((t[9], Rw, np.array([tx, ty, tz])))
    pose = {}
    for p in set(nm.split('/')[1][:-4] for nm, _, _ in ims):
        Rs = [Rw.T @ FRc[nm.split('/')[0]] for nm, Rw, t in ims if nm.split('/')[1][:-4] == p]
        Cs = [-Rw.T @ t for nm, Rw, t in ims if nm.split('/')[1][:-4] == p]
        pose[p] = [proj_rot(np.sum(Rs, 0)), np.mean(Cs, 0)]
    return pose


CP = read_colmap(COLMAP)
cc = [p for p in common if p in CP]
s_c, R_c, t_c, e_c, c_c = frame_fit([CP[p][0] for p in cc], [CP[p][1] for p in cc],
                                    [F['pano_R'][fp.index(p)].T for p in cc], [F['pano_C'][fp.index(p)] for p in cc])
print(f'한 자리 COLMAP → 전체 실행 틀: 공통 {len(cc)}곳, 축척 {s_c:.4f}, 틀 회전 {ang(R_c):.2f}°, 회전 차 중앙 {np.median(e_c):.2f}°', flush=True)
for p in IDS:
    if p in CP:
        POSE['D'][p] = [R_c @ CP[p][0], s_c * R_c @ CP[p][1] + t_c]

# GPS + 네이버 방향 + v5 땅
z5 = np.load(os.path.join(R0, 'work', 'v5_scene.npz'))
sc5 = o3d.t.geometry.RaycastingScene(); m5 = o3d.t.geometry.TriangleMesh()
m5.vertex.positions = o3d.core.Tensor(z5['V']); m5.triangle.indices = o3d.core.Tensor(z5['F'][np.isin(z5['G'], (0, 1, 2, 3))]); sc5.add_triangles(m5)


def ground_z(xy):
    o = np.hstack([xy, np.full((len(xy), 1), 600.0)]).astype(np.float32); dd = np.tile(np.array([[0, 0, -1.0]], np.float32), (len(xy), 1))
    return 600.0 - sc5.cast_rays(o3d.core.Tensor(np.hstack([o, dd])))['t_hit'].numpy()


for p in IDS:
    r = IDX[p]; x, y = cube.local_xy(float(r['경도']), float(r['위도'])); h = math.radians(float(r['방향_deg']))
    Rh = np.array([[math.cos(h), math.sin(h), 0], [-math.sin(h), math.cos(h), 0], [0, 0, 1.0]])
    POSE['C'][p] = [Rh, np.array([float(x), float(y), float(ground_z(np.array([[float(x), float(y)]]))[0]) + 2.40])]
    POSE['F'][p] = [POSE['A'][p][0], np.array([float(x), float(y), POSE['A'][p][1][2]])]          # GPS 수평 위치만 (회전 · 높이 · 축척은 A)
del sc5, m5, z5

# --- DA3 면 점 (축척 없음, 파노라마 틀) ---
PTS, COLS, ABS, HPRED = {}, {}, {}, {}
for p in IDS:
    d0 = os.path.join(SP, 'faces', p)
    fj = json.load(open(os.path.join(d0, 'faces.json'))); a_ = float(fj['ground_plane']['abs_scale']); ABS[p] = a_; HPRED[p] = float(fj['ground_plane']['h_pred'])
    Xs, Cs = [], []
    for f in cube.FACES:
        d = np.load(os.path.join(d0, f'depth_{f}.npy')); FN = d.shape[0]
        m = np.asarray(Image.open(os.path.join(d0, f'mask_{f}.png'))); spd = np.load(os.path.join(d0, f'spread_{f}.npy')); n = np.load(os.path.join(d0, f'n_{f}.npy'))
        keep = (m == 0) & (spd <= 0.05) & (n >= MINN) & np.isfinite(d)   # [14절] 표본 규칙 --min-n
        sel = np.zeros_like(keep); sel[STEP // 2::STEP, STEP // 2::STEP] = True; keep &= sel
        ii, jj = np.nonzero(keep)
        ray = np.stack([(jj + 0.5 - FN / 2) / (FN / 2), (ii + 0.5 - FN / 2) / (FN / 2), np.ones(len(ii))], 1)
        Xs.append(((ray * d[ii, jj][:, None]) @ FR[f]) / a_)
        Cs.append(np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', p, f + '.jpg')).convert('RGB'))[ii, jj])
    PTS[p] = np.concatenate(Xs).astype(np.float32); COLS[p] = np.concatenate(Cs)
print(f'DA3 점 읽음: 파노라마 {len(PTS)}, 점 {sum(len(v) for v in PTS.values()):,} (면 화소 {STEP} 간격) · {time.time() - t0:.0f}초', flush=True)

# --- 파노라마마다 VGGT-Ω 축척 ---
G = np.load(os.path.join(SP, 'vo', 'fused_graph.npz')); gp = list(G['pids'])
SC = {'vo': {}, 'cam': dict(ABS)}
EQD = {}
sc_info = {}
for p in IDS:
    z = np.load(os.path.join(SP, 'faces', p, 'rgbd.npz')); er = z['depth'] / ABS[p]; ek = z['keep']; GH, GW = er.shape
    EQD[p] = (er[2::4, 2::4].astype(np.float32), ek[2::4, 2::4] & np.isfinite(er[2::4, 2::4]))          # 깊이 일치 잣대용 (2048 × 1024, 축척 없음)
    Pw = s_fix * G['P'][G['pano'] == gp.index(p)].astype(np.float64) @ R_fix.T + t_fix
    Rp, Cp = POSE['A'][p]; Xp = (Pw - Cp) @ Rp; dv = np.linalg.norm(Xp, axis=1); u = Xp / dv[:, None]
    yy = np.degrees(np.arctan2(u[:, 0], u[:, 1])); pp_ = np.degrees(np.arcsin(np.clip(u[:, 2], -1, 1)))
    cx = np.clip(((yy + 180) / 360 * GW).astype(int), 0, GW - 1); cy = np.clip(((90 - pp_) / 180 * GH).astype(int), 0, GH - 1)
    ok = ek[cy, cx] & np.isfinite(er[cy, cx]) & (dv > 3) & (dv < 30)
    rat = dv[ok] / er[cy, cx][ok]
    SC['vo'][p] = float(np.median(rat))
    q1, q3 = np.percentile(np.log(rat), [25, 75])
    sc_info[p] = dict(n=int(ok.sum()), scale_vo=round(SC['vo'][p], 4), log_iqr=round(float(q3 - q1), 3), scale_cam=round(ABS[p], 4),
                      vo_over_cam=round(SC['vo'][p] / ABS[p], 4), cam_height_implied_m=round(HPRED[p] * SC['vo'][p], 3),
                      date=IDX[p]['촬영일시_네이버값'][:10])
print('VGGT-Ω 축척 ÷ 카메라 높이 축척:', {p[:6]: sc_info[p]['vo_over_cam'] for p in IDS}, flush=True)
print('VGGT-Ω 축척이 뜻하는 카메라 높이 m:', {p[:6]: sc_info[p]['cam_height_implied_m'] for p in IDS}, flush=True)
SCALE = {'A': SC['vo'], 'B': SC['cam'], 'C': SC['cam'], 'D': SC['cam'], 'F': SC['vo']}
def robust_up(us, names, lim=6.0):
    """평균 연직. 다른 곳들의 평균에서 lim° 넘게 벗어난 파노라마는 하나씩 빼고 다시 낸다 [규칙] (8Jv2 는 15-9 표에서도 혼자 12.7° 였다)."""
    keep = list(range(len(us)))
    while len(keep) > 2:
        dev = []
        for i in keep:
            o = np.mean([us[j] for j in keep if j != i], 0); o /= np.linalg.norm(o); dev.append(math.degrees(math.acos(min(1, float(us[i] @ o)))))
        if max(dev) <= lim:
            break
        keep.pop(int(np.argmax(dev)))
    um = np.mean([us[i] for i in keep], 0); um /= np.linalg.norm(um)
    return um, [names[i] for i in range(len(us)) if i not in keep], max(math.degrees(math.acos(min(1, float(us[i] @ um)))) for i in keep)


def up_all(POSE_, variants):
    nu = json.load(open(NUP))
    UPP = {p: CP[p][0].T @ np.array(v['true_up_in_v5'], float) for p, v in nu['panos'].items() if p in CP}     # 파노라마 틀의 참 연직 (메시 벽)
    UPP = {p: u / np.linalg.norm(u) for p, u in UPP.items()}
    out = {}
    for var in variants:
        nm = [p for p in IDS if p in UPP and p in POSE_[var]]
        us = [POSE_[var][p][0] @ UPP[p] for p in nm]
        um, drop, spr = robust_up(us, nm)
        out[var] = dict(up=np.round(um, 5).tolist(), n=len(us) - len(drop), excluded=drop, tilt_from_z_deg=round(math.degrees(math.acos(um[2])), 2),
                        tilt_azimuth_deg=round(math.degrees(math.atan2(um[0], um[1])), 1), spread_max_deg=round(spr, 2))
    return out


if '--up-only' in sys.argv:                                             # poses.json 의 모든 판으로 연직만 다시 내어 register.json 의 up_world 를 바꾼다
    OLDP = json.load(open(os.path.join(OUT, 'poses.json')))
    PZ_ = {v: {p: [np.array(e['R_pano_to_world'], float), np.array(e['C'], float)] for p, e in d.items()} for v, d in OLDP.items()}
    REGJ = json.load(open(os.path.join(OUT, 'register.json')))
    REGJ['up_world'] = up_all(PZ_, tuple(OLDP))
    json.dump(REGJ, open(os.path.join(OUT, 'register.json'), 'w'), ensure_ascii=False, indent=1)
    print('연직만 다시:', {v: (u['tilt_from_z_deg'], u['tilt_azimuth_deg'], u['spread_max_deg'], u['excluded']) for v, u in REGJ['up_world'].items()})
    sys.exit(0)
if '--only-load' in sys.argv:
    sys.exit(0)


def world(var, p, Rp=None, Cp=None):
    R_, C_ = POSE[var][p] if Rp is None else (Rp, Cp)
    X = PTS[p].astype(np.float64) * SCALE[var][p]
    r = np.linalg.norm(X, axis=1); k = (r > 2) & (r < 25)
    return X[k] @ R_.T + C_, r[k], np.flatnonzero(k)


# --- ICP (E) ---
def icp_refine():
    Rcur = {p: POSE['A'][p][0].copy() for p in IDS}; Ccur = {p: POSE['A'][p][1].copy() for p in IDS}
    loc = {}
    for p in IDS:                                                       # 파노라마 틀 점 (m, 5 cm 칸으로 줄임) — 자세만 바꿔 다시 놓는다
        X, _, _ = world('A', p)
        q = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(X)).voxel_down_sample(0.05)
        loc[p] = (np.asarray(q.points) - POSE['A'][p][1]) @ POSE['A'][p][0]
    hist = []
    for rd, md in zip(range(ROUNDS), (0.5, 0.3, 0.2, 0.2, 0.2)[:ROUNDS]):
        moves = []
        for p in IDS:
            tgt = np.concatenate([loc[q] @ Rcur[q].T + Ccur[q] for q in IDS if q != p and np.linalg.norm(Ccur[q] - Ccur[p]) < 20])
            tq = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(tgt)).voxel_down_sample(0.05)
            tq.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=0.25, max_nn=30))
            sq = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(loc[p] @ Rcur[p].T + Ccur[p]))
            res = o3d.pipelines.registration.registration_icp(sq, tq, md, np.eye(4), o3d.pipelines.registration.TransformationEstimationPointToPlane(),
                                                              o3d.pipelines.registration.ICPConvergenceCriteria(max_iteration=40))
            T = res.transformation; Rt, tt = T[:3, :3], T[:3, 3]
            Cold = Ccur[p].copy(); Rcur[p] = Rt @ Rcur[p]; Ccur[p] = Rt @ Cold + tt
            moves.append((float(np.linalg.norm(Ccur[p] - Cold)), ang(Rt), float(res.fitness), float(res.inlier_rmse)))
        hist.append(dict(round=rd + 1, max_corr_m=md, move_median_m=round(float(np.median([m[0] for m in moves])), 3),
                         rot_median_deg=round(float(np.median([m[1] for m in moves])), 3), fitness_median=round(float(np.median([m[2] for m in moves])), 3),
                         rmse_median_m=round(float(np.median([m[3] for m in moves])), 3)))
        print(f'ICP 바퀴 {rd + 1} (짝 {md} m): {hist[-1]} · {time.time() - t0:.0f}초', flush=True)
    # 평균 보정 빼기: 보정의 평균 회전 · 이동을 거꾸로 모두에 (게이지)
    Rm = proj_rot(sum(Rcur[p] @ POSE['A'][p][0].T for p in IDS)); cen_a = np.mean([POSE['A'][p][1] for p in IDS], 0)
    cen_e = np.mean([Rm.T @ Ccur[p] for p in IDS], 0)
    for p in IDS:
        Rcur[p] = Rm.T @ Rcur[p]; Ccur[p] = Rm.T @ Ccur[p] - cen_e + cen_a
    return {p: [Rcur[p], Ccur[p]] for p in IDS}, hist


POSE['E'], icp_hist = icp_refine()
SCALE['E'] = SC['vo']
for v in ADD:
    POSE[v] = {p: [np.array(OLD[v][p]['R_pano_to_world'], float), np.array(OLD[v][p]['C'], float)] for p in IDS}
    SCALE[v] = {p: float(OLD[v][p]['scale']) for p in IDS}
corr = {p: dict(move_m=round(float(np.linalg.norm(POSE['E'][p][1] - POSE['A'][p][1])), 3),
                move_xyz_m=np.round(POSE['E'][p][1] - POSE['A'][p][1], 3).tolist(),
                rot_deg=round(ang(POSE['E'][p][0] @ POSE['A'][p][0].T), 3)) for p in IDS}
print('ICP 보정 (E − A):', {p[:6]: (corr[p]['move_m'], corr[p]['rot_deg']) for p in IDS}, flush=True)


# --- 잣대 ---
def pair_metric(var, pairs):
    W = {p: world(var, p) for p in IDS if p in POSE[var]}
    trees = {}
    out = []
    for i, j in pairs:
        if i not in W or j not in W:
            continue
        vals = []
        for a, b in ((i, j), (j, i)):
            Xa, ra, _ = W[a]; Xb, rb, _ = W[b]
            ka = np.flatnonzero(ra < 20); kb = rb < 20
            if b not in trees:
                trees[b] = cKDTree(Xb[kb])
            sa = rng.choice(ka, min(20000, len(ka)), replace=False)
            dd, _ = trees[b].query(Xa[sa], distance_upper_bound=1.0)
            ov = np.isfinite(dd); nr = ra[sa] < 8
            md = lambda k: float(np.median(dd[k])) if k.any() else np.nan
            # 깊이 일치: a 의 점을 b 의 자리에서 본 거리 ÷ b 의 DA3 거리 (같은 방향). 가려진 점 · 빈 곳도 분모에 넣어 어긋날수록 줄어든다
            Rb, Cb = POSE[var][b]; Xq = (Xa[sa] - Cb) @ Rb; dq = np.linalg.norm(Xq, axis=1); uq = Xq / dq[:, None]
            eb, kb_ = EQD[b]; gh, gw = eb.shape
            cx = np.clip(((np.degrees(np.arctan2(uq[:, 0], uq[:, 1])) + 180) / 360 * gw).astype(int), 0, gw - 1)
            cy = np.clip(((90 - np.degrees(np.arcsin(np.clip(uq[:, 2], -1, 1)))) / 180 * gh).astype(int), 0, gh - 1)
            vk = kb_[cy, cx] & (dq > 2); lr = np.abs(np.log(dq[vk] / (eb[cy, cx][vk] * SCALE[var][b])))
            vals.append((float(ov.mean()), md(ov), float((dd[ov] < 0.1).mean()) if ov.any() else np.nan,
                         float((dd[ov] < 0.2).mean()) if ov.any() else np.nan, md(ov & nr), md(ov & ~nr),
                         float((lr < 0.03).mean()) if len(lr) else np.nan, float((lr < 0.05).mean()) if len(lr) else np.nan,
                         float(np.median(lr[lr < 0.3])) if (lr < 0.3).any() else np.nan))
        v = np.nanmean(np.array(vals), axis=0)
        out.append(dict(i=i, j=j, overlap=round(v[0], 3), median_m=round(v[1], 3), within_0_1=round(v[2], 3), within_0_2=round(v[3], 3),
                        near_2_8m_median_m=round(v[4], 3), far_8_20m_median_m=round(v[5], 3),
                        depth_within_3pct=round(v[6], 3), depth_within_5pct=round(v[7], 3), depth_logdiff_median=round(v[8], 4)))
    return out


CEN = {p: POSE['A'][p][1] for p in IDS}
pairs = [(IDS[a], IDS[b]) for a in range(len(IDS)) for b in range(a + 1, len(IDS)) if np.linalg.norm(CEN[IDS[a]] - CEN[IDS[b]]) < 15]
date = {p: IDX[p]['촬영일시_네이버값'][:10] for p in IDS}
MET = {}
for var in ('A', 'B', 'C', 'D', 'E', 'F') + ADD:
    pm = pair_metric(var, pairs)
    same = [m for m in pm if date[m['i']] == date[m['j']]]; diff = [m for m in pm if date[m['i']] != date[m['j']]]
    summ = lambda L, k: round(float(np.nanmedian([m[k] for m in L])), 3) if L else None
    MET[var] = dict(pairs=len(pm), median_m=summ(pm, 'median_m'), within_0_1=summ(pm, 'within_0_1'), within_0_2=summ(pm, 'within_0_2'), overlap=summ(pm, 'overlap'),
                    near_2_8m_median_m=summ(pm, 'near_2_8m_median_m'), far_8_20m_median_m=summ(pm, 'far_8_20m_median_m'),
                    depth_within_3pct=summ(pm, 'depth_within_3pct'), depth_within_5pct=summ(pm, 'depth_within_5pct'), depth_logdiff_median=summ(pm, 'depth_logdiff_median'),
                    same_date=dict(pairs=len(same), median_m=summ(same, 'median_m'), within_0_2=summ(same, 'within_0_2'), depth_within_5pct=summ(same, 'depth_within_5pct')),
                    cross_date=dict(pairs=len(diff), median_m=summ(diff, 'median_m'), within_0_2=summ(diff, 'within_0_2'), depth_within_5pct=summ(diff, 'depth_within_5pct')),
                    per_pair=pm)
    print(f'판 {var}: 쌍 {len(pm)}, 겹침 거리 중앙 {MET[var]["median_m"]} m (2–8 m 점 {MET[var]["near_2_8m_median_m"]} · 8–20 m 점 {MET[var]["far_8_20m_median_m"]}), '
          f'0.1 m 안 {MET[var]["within_0_1"]}, 0.2 m 안 {MET[var]["within_0_2"]}, 깊이 일치 3 % · 5 % 안 {MET[var]["depth_within_3pct"]} · {MET[var]["depth_within_5pct"]}, '
          f'겹침 {MET[var]["overlap"]} (같은 날 {MET[var]["same_date"]["median_m"]} · 다른 날 {MET[var]["cross_date"]["median_m"]}) · {time.time() - t0:.0f}초', flush=True)

# 네이버 메시
MESH = [p for p in IDS if os.path.exists(os.path.join(R0, 'work', 'panos_all', p, 'model.npz'))]
MV = {}
for p in MESH:
    mz = np.load(os.path.join(R0, 'work', 'panos_all', p, 'model.npz')); Vm = mz['vertices'].astype(np.float64)
    MV[p] = (np.stack([-Vm[:, 0], Vm[:, 2], Vm[:, 1]], 1), mz['faces'].astype(np.int32))          # 파노라마 틀 (오른쪽 · 앞 · 위), m


def mesh_metric(var):
    res = {}
    for k in MESH:
        if k not in POSE[var]:
            continue
        Rk, Ck = POSE[var][k]
        sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
        tm.vertex.positions = o3d.core.Tensor((MV[k][0] @ Rk.T + Ck).astype(np.float32)); tm.triangle.indices = o3d.core.Tensor(MV[k][1]); sc.add_triangles(tm)
        own, oth = [], []
        for p in IDS:
            if p not in POSE[var]:
                continue
            X, _, _ = world(var, p)
            dk = np.linalg.norm(X - Ck, axis=1); X = X[(dk > 3) & (dk < 25)]
            if not len(X):
                continue
            X = X[rng.choice(len(X), min(30000, len(X)), replace=False)]
            dm = sc.compute_distance(o3d.core.Tensor(X.astype(np.float32))).numpy()
            (own if p == k else oth).append(dm)
            if p == k:                                                  # 자세와 무관: 같은 파노라마의 DA3 거리 ÷ 메시 거리 (같은 광선), 올려본각 띠별
                v_ = X - Ck; rr_ = np.linalg.norm(v_, axis=1); u_ = v_ / rr_[:, None]
                th = sc.cast_rays(o3d.core.Tensor(np.hstack([np.repeat(Ck[None], len(u_), 0), u_]).astype(np.float32)))['t_hit'].numpy()
                el = np.degrees(np.arcsin(np.clip(u_ @ (Rk @ np.array([0, 0, 1.0])), -1, 1)))      # 파노라마 틀 위 기준
                okr = np.isfinite(th) & (th > 1)
                band = {}
                for nm_, lo_, hi_ in (('down_below_-15', -90, -15), ('level_-15_15', -15, 15), ('up_above_15', 15, 90)):
                    kk = okr & (el >= lo_) & (el < hi_) & (np.abs(np.log(rr_ / np.where(okr, th, 1))) < 0.3)
                    band[nm_] = dict(n=int(kk.sum()), range_ratio_median=round(float(np.median(rr_[kk] / th[kk])), 4) if kk.sum() > 50 else None)
        own = np.concatenate(own) if own else np.zeros(0); oth = np.concatenate(oth) if oth else np.zeros(0)
        res[k] = dict(own_median_m=round(float(np.median(own)), 3) if len(own) else None, own_within_0_5=round(float((own < 0.5).mean()), 3) if len(own) else None,
                      others_median_m=round(float(np.median(oth)), 3) if len(oth) else None, others_within_0_5=round(float((oth < 0.5).mean()), 3) if len(oth) else None,
                      others_n=int(len(oth)), own_range_ratio_by_elevation=band if len(own) else None)
    vals = lambda key: round(float(np.median([v[key] for v in res.values() if v[key] is not None])), 3)
    return dict(meshes=len(res), own_median_m=vals('own_median_m'), own_within_0_5=vals('own_within_0_5'), others_median_m=vals('others_median_m'),
                others_within_0_5=vals('others_within_0_5'), per_mesh=res)


for var in ('A', 'B', 'C', 'D', 'E', 'F') + ADD:
    MET[var]['naver_mesh'] = mesh_metric(var)
    mm = MET[var]['naver_mesh']
    print(f'판 {var} 네이버 메시 ({mm["meshes"]}개): 다른 파노라마 점 중앙 {mm["others_median_m"]} m · 0.5 m 안 {mm["others_within_0_5"]}, '
          f'같은 파노라마 {mm["own_median_m"]} m · {mm["own_within_0_5"]} · {time.time() - t0:.0f}초', flush=True)

# 연직 (네이버 메시 벽, 15-9)
up_world = up_all(POSE, ('A', 'B', 'C', 'D', 'E', 'F') + ADD)
print('연직 (메시 벽, 세계 틀):', up_world, flush=True)

# --- 저장 ---
json.dump({v: {p: dict(R_pano_to_world=np.round(POSE[v][p][0], 7).tolist(), C=np.round(POSE[v][p][1], 4).tolist(), scale=round(SCALE[v][p], 5),
                       faces=os.path.join(SP, 'faces', p)) for p in IDS if p in POSE[v]} for v in POSE},
          open(os.path.join(OUT, 'poses.json'), 'w'), indent=0)
for var in ('A', 'E') + ADD:
    Ps, Cs, Ns = [], [], []
    for n_, p in enumerate(IDS):
        X, _, k = world(var, p); Ps.append(X.astype(np.float32)); Cs.append(COLS[p][k]); Ns.append(np.full(len(X), n_, np.int16))
    np.savez_compressed(os.path.join(OUT, f'fused_{var}.npz'), P=np.concatenate(Ps), C=np.concatenate(Cs), pano=np.concatenate(Ns), pids=np.array(IDS))
rep = dict(spot=SP, panos=IDS, dates=date, step=STEP,
           frame_fix=dict(common=common, scale=round(s_fix, 5), rot_deg=round(ang(R_fix), 3), pano_rot_diff_deg=np.round(e_fix, 3).tolist(),
                          center_diff_m=np.round(c_fix, 3).tolist()),
           colmap_fix=dict(common=cc, scale=round(s_c, 5), rot_deg=round(ang(R_c), 3), pano_rot_diff_deg=np.round(e_c, 3).tolist()),
           scales=sc_info, icp=dict(history=icp_hist, correction=corr,
                                    move_median_m=round(float(np.median([c['move_m'] for c in corr.values()])), 3),
                                    move_max_m=round(float(np.max([c['move_m'] for c in corr.values()])), 3),
                                    rot_median_deg=round(float(np.median([c['rot_deg'] for c in corr.values()])), 3),
                                    rot_max_deg=round(float(np.max([c['rot_deg'] for c in corr.values()])), 3)),
           metrics={v: {k: x for k, x in m.items()} for v, m in MET.items()}, up_world=up_world, seconds=round(time.time() - t0, 1))
json.dump(rep, open(os.path.join(OUT, 'register.json'), 'w'), ensure_ascii=False, indent=1)
print(f'끝 → {OUT} · {time.time() - t0:.0f}초')
