"""보고서 그림: 120동 중간 높이 단면 (바닥 + 15–25 m) 에서 TRELLIS.2 생성 메시 · 잰 점 (MVS · VGGT) · V-World 윤곽. 형상만 (사진 · 텍스처 없음).
사용: ~/apt-recon/venv/bin/python -I tools/fig_trellis.py figs/fig_trellis_120.png
- 좌표: 윤곽 주축을 가로 (m), 짧은 축 중 입력 카메라 쪽 (북동) 을 위로.
"""
import json, os, sys
import numpy as np, trimesh
from scipy.spatial.transform import Rotation
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); D = os.path.join(HERE, '..')
import figstyle as fs
import matplotlib.pyplot as plt
out = sys.argv[1]
vw = json.load(open(f'{D}/work/vworld_outlines.json'))
sc = json.load(open('/home/doohbu/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json'))
t = {x['name']: x for x in sc['info']['towers']}['120']; z0 = t['base_z']; ZL, ZH = z0 + 15, z0 + 25
ring = np.asarray(vw['towers']['120']['rings'][0], float)
ring = ring[:-1] if np.allclose(ring[0], ring[-1]) else ring
cam = np.asarray(json.load(open(f'{D}/work/trellis/input_120.json'))['C'])
co = ring.mean(0); w, e = np.linalg.eigh(np.cov((ring - co).T)); ao = e[:, np.argmax(w)]; ns = np.array([-ao[1], ao[0]])
if (cam[:2] - co) @ ns < 0:
    ns = -ns
ax = np.array([ns[1], -ns[0]])                                  # 가로축 (ns 를 시계 방향 90°)
uv = lambda P: np.stack([(P[:, :2] - co) @ ax, (P[:, :2] - co) @ ns], 1)
A, B = ring, np.roll(ring, -1, 0); E = B - A; L2 = np.sum(E ** 2, 1)


def near(P, r=6.0):
    lo, hi = ring.min(0) - r, ring.max(0) + r
    P = P[np.all((P[:, :2] >= lo) & (P[:, :2] <= hi), 1) & (P[:, 2] > ZL) & (P[:, 2] < ZH)]
    q = P[:, None, :2] - A[None]; s = np.clip(np.einsum('nmk,mk->nm', q, E) / L2[None], 0, 1)
    return P[np.linalg.norm(q - s[..., None] * E[None], axis=2).min(1) < r]


fit = json.load(open(f'{D}/work/viewer/trellis_120.json'))
m = trimesh.load(f'{D}/work/trellis/out_120.glb', force='mesh')
R = Rotation.from_quat([*fit['wxyz'][1:], fit['wxyz'][0]]).as_matrix()
m.vertices = np.asarray(fit['position']) + (m.vertices * np.asarray(fit['scale'])) @ R.T
Pt, _ = trimesh.sample.sample_surface(m, 3_000_000, seed=0); Pt = Pt[(Pt[:, 2] > ZL) & (Pt[:, 2] < ZH)]
rng = np.random.default_rng(0)
sub = lambda P, n: P[rng.choice(len(P), min(n, len(P)), replace=False)]
Pm = sub(near(np.load(f'{D}/work/viewer/mvs_test.npz')['P'].astype(np.float64)), 30000)
Pv = sub(near(np.load(f'{D}/work/viewer/vggt.npz')['P'].astype(np.float64)), 30000)
dist = json.load(open(f'{D}/work/trellis/dist_120.json'))['sets']

fs.setup()
fig, a = plt.subplots(figsize=(9.0, 5.0))
r = uv(np.vstack([ring, ring[:1]]))
for P, c, s, lab in ((sub(Pt, 60000), fs.NEUTRAL, 0.4, 'TRELLIS.2 생성 메시 (축마다 늘려 맞춤)'),
                     (Pv, fs.CAT[1], 0.8, 'VGGT 점 (단지 전체 복원)'), (Pm, fs.CAT[0], 0.8, 'MVS 밀집 점 (시험 구역)')):
    q = uv(P); a.scatter(q[:, 0], q[:, 1], s=s, c=c, lw=0, label=lab, rasterized=True)
a.plot(r[:, 0], r[:, 1], color=fs.INK, lw=1.2, label='V-World 윤곽 (v5 상자 벽 자리)')
a.set_aspect('equal'); a.set_xlabel('윤곽 긴 축 (m)'); a.set_ylabel('짧은 축 (m), 위 = 북동')
yl = a.get_ylim(); a.set_ylim(yl[0] - 3, yl[1] + 5)
ne, sw = dist['vggt']['NE'], dist['mvs']['SW']
a.text(0.01, 0.97, f"북동 면 = 입력 사진에 보인 면 · VGGT 점까지 중앙값: 생성 {ne['trellis']['median']:.1f} m · v5 {ne['v5']['median']:.1f} m",
       transform=a.transAxes, va='top', fontsize=8.5, color=fs.INK2)
a.text(0.01, 0.03, f"남서 면 = 안 보인 면 (123동 쪽 길) · MVS 점까지 중앙값: 생성 {sw['trellis']['median']:.1f} m · v5 {sw['v5']['median']:.1f} m",
       transform=a.transAxes, va='bottom', fontsize=8.5, color=fs.INK2)
a.set_title('120동 중간 높이 단면 (바닥 + 15–25 m) — 생성 메시 · 잰 점 · 윤곽', loc='left')
lg = a.legend(loc='upper center', bbox_to_anchor=(0.5, -0.13), ncol=4, markerscale=12, fontsize=8)
plt.tight_layout(); plt.savefig(out, dpi=140); print('저장', out, '생성', len(Pt), 'MVS', len(Pm), 'VGGT', len(Pv))
