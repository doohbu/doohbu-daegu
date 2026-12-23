"""11절: Depth Pro 2 (Apple, 가중치 연구 목적 전용) 를 한 자리의 큐브 면 여섯 (2048 px, 초점 1024 px) 에 그대로 넣는다 (내부 전용).
사용: venv-dp2/bin/python -I work/spot_lab/tools/dp2_spot.py <pano_id[,…]> <out 폴더> [--model H|L] [--clip 1|6|4] [--probe]
- --clip 1: 면마다 한 장. --clip 6: 면 여섯을 한 묶음 (한 클립, 초점 공유). --clip 4: 옆면 넷을 한 묶음 + 위 · 아래는 한 장씩.
- f_px = 1024 (면의 실제 초점) 를 준다. 그래서 초점 추정기는 쓰지 않는다. 정밀도는 공개 기본값 (bf16 autocast) 이다.
- 저장: <out>/<pano>/da3.npz · da3_info.json. depth_to_faces.py 가 읽는 형식이다 (names · yaw · pitch · R_view (틀 → 면 카메라) · K · depth (z, m)).
  하늘 (무한 깊이) 과 수가 아닌 값은 0 으로 둔다. depth_to_faces.py 는 0 이하 깊이를 표본으로 쓰지 않는다.
- --probe: 첫 곳에서 메모리 · 시간만 재고 깊이는 저장하지 않는다.
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import spotlib, cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
PIDS, OUT = sys.argv[1].split(','), sys.argv[2]
MODEL = arg('--model', 'H'); CLIP = arg('--clip', 1); PROBE = '--probe' in sys.argv
R0 = spotlib.R0
FACES = list(cube.FACES)
YP = {'front': (0, 0), 'right': (90, 0), 'back': (180, 0), 'left': (270, 0), 'top': (0, 90), 'bottom': (0, -90)}
SIDES = ['front', 'right', 'back', 'left']
groups = {1: [[f] for f in FACES], 6: [FACES], 4: [SIDES] + [[f] for f in FACES if f not in SIDES]}[CLIP]

import torch
from depth_pro_2 import DepthPro2
from depth_pro_2.model import to_normalized_tensor
t0 = time.time()
model = DepthPro2.from_pretrained(os.path.join(R0, 'weights', 'depth-pro-2', f'DepthPro2-{MODEL}'), precision=torch.bfloat16).to('cuda').eval()
load_s = round(time.time() - t0, 1)
print(f'모델 DepthPro2-{MODEL} 올림 {load_s}초 · 묶음 {[len(g) for g in groups]}', flush=True)
dev = torch.device('cuda')
FN = 2048; FPX = 1024.0
K = np.array([[FPX, 0, FN / 2], [0, FPX, FN / 2], [0, 0, 1.0]])
os.makedirs(OUT, exist_ok=True)
for pid in PIDS:
    od = os.path.join(OUT, pid)
    if os.path.exists(os.path.join(od, 'da3.npz')) and not PROBE:
        print(pid, '있음 → 건너뜀', flush=True); continue
    spotlib.comfy_wait()
    imgs = {f: np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pid, f + '.jpg')).convert('RGB')) for f in FACES}
    assert all(v.shape == (FN, FN, 3) for v in imgs.values())
    depth = {}; secs = []; peaks = []
    for g in groups:
        x = torch.stack([to_normalized_tensor(imgs[f], dev) for f in g]) if len(g) > 1 else to_normalized_tensor(imgs[g[0]], dev)
        torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats(); ts = time.time()
        pr = model.infer(x, f_px=FPX)
        torch.cuda.synchronize(); secs.append(time.time() - ts); peaks.append(torch.cuda.max_memory_allocated() / 2 ** 30)
        d = pr['depth'].float().cpu().numpy()
        d = d[None] if d.ndim == 2 else d
        for k, f in enumerate(g):
            depth[f] = d[k]
        del pr, x; torch.cuda.empty_cache()
    rep = dict(pano=pid, model=f'Depth Pro 2 DepthPro2-{MODEL} (apple-amlr, bf16)', clip=CLIP, groups=[len(g) for g in groups], views=6, res=FN, fov_deg=90.0,
               f_px_given=FPX, load_s=load_s, seconds=round(sum(secs), 2), seconds_per_group=[round(s, 2) for s in secs], gpu_peak_gib=round(max(peaks), 2),
               gpu_peak_per_group=[round(p, 2) for p in peaks],
               inf_share={f: round(float((~np.isfinite(depth[f])).mean()), 4) for f in FACES},
               depth_median_finite={f: round(float(np.median(depth[f][np.isfinite(depth[f])])), 2) if np.isfinite(depth[f]).any() else None for f in FACES})
    print(json.dumps(rep, ensure_ascii=False), flush=True)
    if PROBE:
        break
    os.makedirs(od, exist_ok=True)
    D = np.stack([np.where(np.isfinite(depth[f]) & (depth[f] > 0), depth[f], 0).astype(np.float32) for f in FACES])
    RV = np.stack([cube.face_R(f, 0.0) for f in FACES])
    np.savez_compressed(os.path.join(od, 'da3.npz'), names=np.array(FACES), yaw=np.array([YP[f][0] for f in FACES], float), pitch=np.array([YP[f][1] for f in FACES], float),
                        R_view=RV, K=K, depth=D, conf=np.ones((6, 1, 1), np.float16), sky=np.zeros((6, 1, 1), bool),
                        pred_extrinsic=np.zeros((6, 3, 4)), pred_intrinsic=np.zeros((6, 3, 3)), chunk=np.arange(6))
    json.dump(rep, open(os.path.join(od, 'da3_info.json'), 'w'), ensure_ascii=False, indent=1)
