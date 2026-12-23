"""파노라마마다 카메라 높이 z = v5 땅 (site · ground) + 카메라 높이 (set_prior_z.py 와 같은 규칙) → json.

사용: ~/apt-recon/venv/bin/python -I pano_ground_z.py <index.csv> <v5_scene.npz> <ids 파일 또는 a,b,...> <out.json> [--cam-h 2.15]
- xy 는 네이버 위경도 → v5 지역 좌표 (cube.local_xy). 땅은 위에서 내려 본 첫 site · ground 면이다 (open3d 필요).
- 네이버 '고도_m' 은 쓰지 않는다 (33곳 시험 길에서 땅과의 차가 중앙값에서 최대 88 m 벗어난 값이 있었다).
"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cube
from set_prior_z import ground_z

idx, npz, ids, outp = sys.argv[1:5]
cam_h = float(sys.argv[sys.argv.index('--cam-h') + 1]) if '--cam-h' in sys.argv else 2.15
ids = open(ids).read().strip().split(',') if os.path.exists(ids) else ids.split(',')
rows = {}
for r in csv.DictReader(open(idx, encoding='utf-8')):
    if r['pano_id'] in ids and r['pano_id'] not in rows:
        rows[r['pano_id']] = r
xy = np.array([[float(v) for v in cube.local_xy(float(rows[p]['경도']), float(rows[p]['위도']))] for p in ids])
gz = ground_z(npz, xy)
out = {'cam_h': cam_h, 'rule': 'v5 땅 (site · ground) + cam_h', 'panos': {}}
for p, (x, y), g in zip(ids, xy, gz):
    out['panos'][p] = {'x': float(x), 'y': float(y), 'z': (float(g) + cam_h) if np.isfinite(g) else None}
json.dump(out, open(outp, 'w'), ensure_ascii=False, indent=1)
print(f'{len(ids)}곳, 땅 못 찾음 {int((~np.isfinite(gz)).sum())}, z 범위 {np.nanmin(gz) + cam_h:.2f}–{np.nanmax(gz) + cam_h:.2f} m')
