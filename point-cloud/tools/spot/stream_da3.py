"""9절 대조: DA3 Nested (CC BY-NC 4.0) 를 front 면 91장에 한 장씩 돌린다 (내부 전용, 영상 정보 없음).
사용: venv-ff/bin/python -I work/spot_lab/tools/stream_da3.py <frames_dir> <out_dir> [--res 1008]
- 4절 결과: DA3 한 장은 90° 뷰에서 1008 px 가 가장 좋다 (1512 px 부터 나빠짐). 그래서 front 면 (2048 px, 90°) 을 1008 px 로 줄여 넣는다.
- 저장: depth.npy (N, 560, 1008, z 깊이 m): 두 모델의 입력과 같은 가운데 띠 (줄인 판의 224–783 줄) 만 남긴다. 궤적은 없다 (poses.npy 를 만들지 않음).
"""
import glob, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, torch
from PIL import Image
import spotlib

FR, OUT = sys.argv[1], sys.argv[2]
RES = int(sys.argv[sys.argv.index('--res') + 1]) if '--res' in sys.argv else 1008
os.makedirs(OUT, exist_ok=True)
frames = sorted(glob.glob(os.path.join(FR, '*.jpg')))
m, load_s = spotlib.get_model()
top = (RES - RES * 280 // 504) // 2; hh = RES * 280 // 504
D = np.zeros((len(frames), hh, RES), np.float32); kp = []; secs = []
for i, f in enumerate(frames):
    spotlib.comfy_wait()
    img = np.asarray(Image.open(f).convert('RGB').resize((RES, RES), Image.LANCZOS))
    ts = time.time()
    pr = m.inference([img], process_res=RES, process_res_method='upper_bound_resize')
    torch.cuda.synchronize(); secs.append(time.time() - ts)
    d = np.asarray(pr.depth)[0].astype(np.float32); assert d.shape == (RES, RES), d.shape
    D[i] = d[top:top + hh]; kp.append(float(np.asarray(pr.intrinsics)[0][0, 0]))
    del pr; torch.cuda.empty_cache()
np.save(os.path.join(OUT, 'depth.npy'), D)
rep = dict(frames=len(frames), res=RES, band_rows=[top, top + hh], load_s=load_s, seconds_median=round(float(np.median(secs)), 2),
           focal_pred_over_true_median=round(float(np.median(kp)) / (RES / 2), 4), weights='DA3NESTED-GIANT-LARGE-1.1')
json.dump(rep, open(os.path.join(OUT, 'run.json'), 'w'), indent=1); print(rep)
