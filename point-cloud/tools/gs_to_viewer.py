"""3DGS 표준 PLY → viser 용 npz (v5 좌표). 사용: ~/apt-recon/venv/bin/python -I gs_to_viewer.py <point_cloud.ply> <eval_0.json> <out.npz> [--max 1500000]
- 좌표 변환: 모델 0 맞춤 (점 = M p + T, M = 축척 × 회전) → 공분산도 M Σ Mᵀ.
- 색 = 0.5 + C0 · f_dc (SH 0차만), 불투명도 = sigmoid. 불투명도 0.05 미만 · 축 길이 5 m 넘는 가우시안은 뺀다 [규칙].
"""
import json, sys
import numpy as np
from plyfile import PlyData
C0 = 0.28209479177387814
ply, evp, outp = sys.argv[1:4]
mx = int(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv else 1_500_000
v = PlyData.read(ply)['vertex'].data
xyz = np.stack([v['x'], v['y'], v['z']], 1).astype(np.float64)
dc = np.stack([v['f_dc_0'], v['f_dc_1'], v['f_dc_2']], 1)
op = 1 / (1 + np.exp(-v['opacity'].astype(np.float64)))
sc = np.exp(np.stack([v['scale_0'], v['scale_1'], v['scale_2']], 1).astype(np.float64))
q = np.stack([v['rot_0'], v['rot_1'], v['rot_2'], v['rot_3']], 1).astype(np.float64); q /= np.linalg.norm(q, axis=1, keepdims=True)
w, x, y, z = q.T
R = np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], -1),
              np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], -1),
              np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1)], 1)
ev = json.load(open(evp)); M = np.array(ev['transform']['M']); T = np.array(ev['transform']['T']); s = np.cbrt(np.linalg.det(M))
RS = R * sc[:, None, :]
cov = RS @ RS.transpose(0, 2, 1)
cov_w = M[None] @ cov @ M.T[None]
cen = xyz @ M.T + T
keep = (op >= 0.05) & (sc.max(1) * s < 5.0)
idx = np.where(keep)[0]
if len(idx) > mx:
    idx = idx[np.argsort(-op[idx])[:mx]]
rgb = np.clip(0.5 + C0 * dc, 0, 1)
np.savez_compressed(outp, centers=cen[idx].astype(np.float32), covs=cov_w[idx].astype(np.float32), rgbs=rgb[idx].astype(np.float32), opacities=op[idx, None].astype(np.float32))
print(f'가우시안 {len(xyz):,} → {len(idx):,} (축척 {s:.3f})')
