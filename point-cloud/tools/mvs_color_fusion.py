"""PatchMatch 뒤: 작업 폴더 영상을 컬러 사본으로 바꿔 합치기만 다시 → v5 좌표 npz (뷰어용).
사용: venv-mvs/bin/python -I mvs_color_fusion.py <작업 폴더> <원본 영상 폴더> <eval_0.json> <out.npz> [--max-size 1600]
- 맞춤 변환: eval_sfm.py 의 모델 0 변환 (중력 + GPS 수평 닮음 + 높이 원점). 점 = M p + T.
"""
import json, os, sys, time
import numpy as np
from PIL import Image
import pycolmap
ws, orig, evp, outp = sys.argv[1:5]
mx = int(sys.argv[sys.argv.index('--max-size') + 1]) if '--max-size' in sys.argv else 1600
for f in os.listdir(os.path.join(ws, 'images')):
    for g in os.listdir(os.path.join(ws, 'images', f)):
        Image.open(os.path.join(orig, f, g)).convert('RGB').save(os.path.join(ws, 'images', f, g), quality=95)
t = time.time()
fo = pycolmap.StereoFusionOptions(); fo.max_image_size = mx; fo.min_num_pixels = 3
rec = pycolmap.stereo_fusion(os.path.join(ws, 'fused_color.ply'), ws, options=fo, output_type='PLY')
P = np.array([p.xyz for p in rec.points3D.values()]); C = np.array([p.color for p in rec.points3D.values()], np.uint8)
ev = json.load(open(evp)); M = np.array(ev['transform']['M']); T = np.array(ev['transform']['T'])
Pw = P @ M.T + T
np.savez_compressed(outp, P=Pw.astype(np.float32), C=C)
print(f'합치기 {time.time() - t:.0f}초, 점 {len(P):,}, v5 좌표 범위', Pw.min(0).round(1), Pw.max(0).round(1))
