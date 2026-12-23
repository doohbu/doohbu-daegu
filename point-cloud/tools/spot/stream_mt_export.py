"""9절: MetricTrail (ViPE) 결과를 stream_eval.py 형식으로 옮긴다 (내부 전용).
사용: venv-vipe/bin/python -I work/spot_lab/tools/stream_mt_export.py <vipe 결과 폴더> <이름> <출력 폴더>
- pose/<이름>.npz (OpenCV 카메라 → 세계 4×4) → poses.npy, depth/<이름>.zip (EXR, z 깊이 m, float16) → depth.npy (N,H,W float32),
  intrinsics/<이름>.npz → intrinsics.npy. 프레임 번호 (inds) 가 0..N−1 로 모두 있는지 확인한다.
"""
import json, os, sys
import numpy as np
sys.path.insert(0, '/home/doohbu/lightlab/runs/streetview-recon/third_party/vipe')
from pathlib import Path
from vipe.utils.io import read_depth_artifacts

SRC, NAME, OUT = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
p = np.load(SRC / 'pose' / f'{NAME}.npz'); inds = p['inds']
assert (inds == np.arange(len(inds))).all(), inds
np.save(os.path.join(OUT, 'poses.npy'), p['data'].astype(np.float64))
k = np.load(SRC / 'intrinsics' / f'{NAME}.npz'); np.save(os.path.join(OUT, 'intrinsics.npy'), k['data'])
ds = {int(i): d.float().cpu().numpy() if hasattr(d, 'cpu') else np.asarray(d, np.float32) for i, d in read_depth_artifacts(SRC / 'depth' / f'{NAME}.zip')}
D = np.stack([ds[i] for i in range(len(inds))]).astype(np.float32)
np.save(os.path.join(OUT, 'depth.npy'), D)
rep = dict(frames=int(len(inds)), depth_shape=list(D.shape), depth_finite=round(float(np.isfinite(D).mean()), 4),
           intrinsics_first=[round(float(x), 3) for x in k['data'][0]], intrinsics_spread=[round(float(x), 4) for x in k['data'].std(0)])
json.dump(rep, open(os.path.join(OUT, 'export.json'), 'w'), indent=1); print(rep)
