"""14절 그림: 땅 사진 덮임 (1 m 칸 비율) 과 동 바닥 높이 차 (사진 틀 − v5). 사진 색은 쓰지 않는다 (덮임 · 숫자만).
사용: ~/apt-recon/venv/bin/python -I tools/fig_tex_ground.py <tex_ground 출력 폴더> <out png>
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import figstyle as S
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.colors import Normalize

src, outp = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, '..', 'work')
st = json.load(open(os.path.join(src, 'stats.json')))
X0, X1 = st['region']['x']; Y0, Y1 = st['region']['y']; NX, NY = st['region']['px']
cov = np.asarray(Image.open(os.path.join(src, 'cover.png'))) == 255
RT = int(round(1.0 / st['texel_m']))
frac = cov.reshape(NY // RT, RT, NX // RT, RT).mean(axis=(1, 3))
OL = json.load(open(os.path.join(WORK, 'vworld_outlines.json')))['towers']
v5 = json.load(open('/home/doohbu/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json'))
parts = [np.asarray(p, float)[:, :2] for p in v5['info']['boundary_parts']]
tow = st['towers']

S.setup()
fig, axs = plt.subplots(1, 2, figsize=(13.5, 6.4), constrained_layout=True)
ax = axs[0]
im = ax.imshow(np.ma.masked_less_equal(frac, 0), extent=(X0, X1, Y0, Y1), origin='upper', cmap=S.SEQ, vmin=0, vmax=1, interpolation='nearest')
ax.set_title(f"땅 사진 덮임: 단지 안 땅의 {st['inside']['covered'] * 100:.0f} % · 촬영 길 10 m 안 {st['inside_by_camera_distance']['0–10 m']['covered'] * 100:.0f} %", fontsize=11)
cb = fig.colorbar(im, ax=ax, shrink=0.72, pad=0.01); cb.set_label('1 m 칸에서 사진이 든 0.1 m 화소 비율')
ax2 = axs[1]
ax2.imshow(np.ma.masked_less_equal(frac, 0) * 0 + 1, extent=(X0, X1, Y0, Y1), origin='upper', cmap=plt.matplotlib.colors.ListedColormap([S.GRID]), interpolation='nearest')
norm = Normalize(-9, 9)
for k, t in tow.items():
    r = np.asarray(OL[k]['rings'][0], float)[:, :2]
    v = t.get('minus_v5')
    if v is None:
        continue
    est = 'estimated_from' in t
    ax2.add_patch(Polygon(r, closed=True, facecolor=S.DIV(norm(v)), edgecolor=S.INK, lw=0.6, hatch='////' if est else None))
    c = r.mean(0)
    ax2.text(c[0], c[1] + 9, f'{k}\n{v:+.1f}', fontsize=6.5, ha='center', va='bottom', color=S.INK,
             bbox=dict(boxstyle='round,pad=0.12', fc=S.SURFACE, ec='none', alpha=0.85))
sm = plt.cm.ScalarMappable(norm=norm, cmap=S.DIV)
cb2 = fig.colorbar(sm, ax=ax2, shrink=0.72, pad=0.01); cb2.set_label('동 바닥: 사진 틀 − v5 (m)')
nm_ = sum(1 for t in tow.values() if 'estimated_from' not in t and t.get('base') is not None)
ax2.set_title(f'동 바닥 높이 차: 잰 동 {nm_}개 (빗금 = 이웃 동에서 섞어 잡음) · 회색 = 사진 든 땅', fontsize=11)
for a in axs:
    for p in parts:
        a.plot(np.r_[p[:, 0], p[0, 0]], np.r_[p[:, 1], p[0, 1]], color=S.INK2, lw=0.8, ls='--')
    for k in tow:
        r = np.asarray(OL[k]['rings'][0], float)[:, :2]
        a.plot(np.r_[r[:, 0], r[0, 0]], np.r_[r[:, 1], r[0, 1]], color=S.INK, lw=0.6)
    a.set_xlim(X0, X1); a.set_ylim(Y0, Y1); a.set_aspect('equal')
    a.set_xlabel('x (동, m)'); a.set_ylabel('y (북, m)')
fig.savefig(outp, dpi=130, facecolor=S.SURFACE)
print('→', outp)
