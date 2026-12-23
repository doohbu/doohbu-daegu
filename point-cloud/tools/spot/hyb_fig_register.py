"""[14절 hyb_fig_register.py] tools/fig_register.py 를 고치지 않고 복사해, 남김 규칙의 '표본 ≥ 3' 만 --min-n (기본 1) 로 바꾼 것 (섞은 판 면 화소 표본 1–3).
원래 설명: 15-10절 그림: 여러 파노라마 DA3 점의 수평 단면 (땅 위 0.8–2.0 m) 을 위에서 본다. 자세 판마다 한 칸, 점 색은 촬영 시기 (형상만, 사진 색 없음).
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/fig_register.py <register 폴더> <out.png> [--vars C,A,E] [--half 20] [--step 4] [--center SXE-8TBCNqMLn0QonR2xRg]
- 점: poses.json 의 판마다 면 화소 --step 간격, 남김 규칙 (가림판 0 · 퍼짐 ≤ 5 % · 표본 ≥ 3), 카메라에서 2–20 m.
- 땅: 그 판 점의 0.5 m 칸 10 분위 → 3×3 중앙값 (빈 칸은 가까운 값). 단면은 땅 위 0.8–2.0 m.
- 정합이 맞으면 같은 벽 · 기둥 · 담이 시기와 상관없이 한 선으로 겹친다. 어긋나면 시기별로 두 겹이 된다.
- 촬영 시기 넷 (범주 색 고정 순서): 2025-01 · 2025-09 · 2026-01 · 2026-06–07.
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))   # [14절] figstyle · cube 자리
import numpy as np
from PIL import Image
from scipy import ndimage
import figstyle as S
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
RD, outp = sys.argv[1], sys.argv[2]
MINN = arg('--min-n', 1)   # [14절]
VARS = arg('--vars', 'C,A,E').split(','); HALF = arg('--half', 20.0); STEP = arg('--step', 4); CEN = arg('--center', 'SXE-8TBCNqMLn0QonR2xRg')
POS = json.load(open(os.path.join(RD, 'poses.json'))); REG = json.load(open(os.path.join(RD, 'register.json')))
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}
GROUPS = [('2025-01', '2025년 1월'), ('2025-09', '2025년 9월'), ('2026-01', '2026년 1월'), ('2026-0', '2026년 6–7월')]
grp = {p: next(i for i, (k, _) in enumerate(GROUPS) if REG['dates'][p].startswith(k)) for p in REG['panos']}
TITLE = {'A': '섞은 판 · VGGT-Ω 자세 + VGGT-Ω 축척', 'B': '섞은 판 · VGGT-Ω 자세 + Depth Pro 2 미터', 'C': 'VGGT 없이 (GPS · 네이버 방향)',   # [14절] 섞은 판의 B 는 면 깊이 축척 그대로 = Depth Pro 2 미터
         'D': '한 자리 COLMAP 자세', 'E': 'VGGT-Ω 자세 + 점 → 면 ICP', 'F': 'GPS 위치 + VGGT-Ω 회전', 'G': '섞은 판 · B + 땅 표시 맞춤'}
LOC = {}
for p in REG['panos']:
    e = POS['A'][p]; absc = json.load(open(os.path.join(e['faces'], 'faces.json')))['ground_plane']['abs_scale']
    Xs = []
    for f in cube.FACES:
        d = np.load(os.path.join(e['faces'], f'depth_{f}.npy')); FN = d.shape[0]
        m = np.asarray(Image.open(os.path.join(e['faces'], f'mask_{f}.png')))
        keep = (m == 0) & (np.load(os.path.join(e['faces'], f'spread_{f}.npy')) <= 0.05) & (np.load(os.path.join(e['faces'], f'n_{f}.npy')) >= MINN) & np.isfinite(d)
        sel = np.zeros_like(keep); sel[STEP // 2::STEP, STEP // 2::STEP] = True; keep &= sel
        ii, jj = np.nonzero(keep)
        ray = np.stack([(jj + 0.5 - FN / 2) / (FN / 2), (ii + 0.5 - FN / 2) / (FN / 2), np.ones(len(ii))], 1)
        Xs.append(((ray * d[ii, jj][:, None]) @ FR[f]) / absc)
    LOC[p] = np.concatenate(Xs)
S.setup()
nc = 2 if len(VARS) == 4 else len(VARS); nr = 2 if len(VARS) == 4 else 1
fig, axs = plt.subplots(nr, nc, figsize=(4.6 * nc, 4.9 * nr + 0.4), constrained_layout=True)
axs = np.atleast_1d(axs).ravel()
c0 = np.array(POS['A'][CEN]['C'], float)
info = {}
for ax, v in zip(axs, VARS):
    P, G_ = [], []
    for p in REG['panos']:
        if p not in POS[v]:
            continue
        e = POS[v][p]; X = LOC[p] * e['scale']; r = np.linalg.norm(X, axis=1); k = (r > 2) & (r < 20)
        P.append(X[k] @ np.array(e['R_pano_to_world']).T + np.array(e['C'])); G_.append(np.full(k.sum(), grp[p], np.int8))
    P = np.concatenate(P); G_ = np.concatenate(G_)
    cv = np.array(POS[v][CEN]['C'], float)
    rel = P[:, :2] - cv[:2]; inb = (np.abs(rel) < HALF + 1).all(1); P, G_, rel = P[inb], G_[inb], rel[inb]
    B = 0.5; nb = int(2 * (HALF + 1) / B)
    bi = np.clip(((rel + HALF + 1) / B).astype(int), 0, nb - 1); cell = bi[:, 1] * nb + bi[:, 0]
    o = np.lexsort((P[:, 2], cell)); cs = cell[o]; zs = P[o, 2]
    st = np.flatnonzero(np.r_[True, cs[1:] != cs[:-1]]); cnt = np.diff(np.r_[st, len(cs)])
    gz = np.full(nb * nb, np.nan); gz[cs[st]] = zs[st + (cnt * 0.1).astype(int)]
    gz = gz.reshape(nb, nb); gz = ndimage.generic_filter(gz, np.nanmedian, size=3, mode='nearest')
    if np.isnan(gz).any():
        idx = ndimage.distance_transform_edt(np.isnan(gz), return_distances=False, return_indices=True); gz = gz[tuple(idx)]
    hag = P[:, 2] - gz[bi[:, 1], bi[:, 0]]
    sl = (hag > 0.8) & (hag < 2.0)
    order = np.random.default_rng(0).permutation(np.flatnonzero(sl))
    ax.scatter(rel[order, 0], rel[order, 1], s=0.15, c=[S.CAT[g] for g in G_[order]], linewidths=0, rasterized=True)
    cams = np.array([np.array(POS[v][p]['C'])[:2] - cv[:2] for p in REG['panos'] if p in POS[v]])
    ax.scatter(cams[:, 0], cams[:, 1], s=14, facecolors='none', edgecolors=S.INK, linewidths=0.8, zorder=3)
    ax.set_xlim(-HALF, HALF); ax.set_ylim(-HALF, HALF); ax.set_aspect('equal')
    met = REG['metrics'][v]
    ax.set_title(f'{TITLE[v]}\n깊이 일치 5 % 안 {met["depth_within_5pct"] * 100:.0f} % · 다른 파노라마 메시 거리 {met["naver_mesh"]["others_median_m"]:.2f} m', fontsize=9)
    ax.set_xlabel('동 (m)'); ax.set_ylabel('북 (m)')
    info[v] = int(sl.sum())
hd = [Line2D([0], [0], marker='o', color='none', markerfacecolor=S.CAT[i], markersize=6, label=lab) for i, (_, lab) in enumerate(GROUPS)]
hd.append(Line2D([0], [0], marker='o', color='none', markeredgecolor=S.INK, markerfacecolor='none', markersize=6, label='카메라'))
fig.legend(handles=hd, loc='outside lower center', ncol=len(hd), fontsize=8.5)
fig.savefig(outp, dpi=170)
print(f'{outp}: 단면 점 {info}')
