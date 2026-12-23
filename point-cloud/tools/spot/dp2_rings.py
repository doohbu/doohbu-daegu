"""12절: Depth Pro 2 H+ 로 옆면 넷 묶음 + 올려본각 고리 (방위 0 · 90 · 180 · 270°) 묶음을 돌려, 열두 장짜리 da3.npz 를 만든다 (내부 전용).
사용: venv-dp2/bin/python -I work/spot_lab/tools/dp2_rings.py <pano_id[,…]> <out 폴더> [--pitches -35,35] [--sides-from <views_H_c4 폴더>]
- 뷰는 모두 2048×2048 · 초점 1024 px (화각 90°) 다. 고리 뷰는 spotlib.render (6절 뷰와 같은 쌍선형 그리기) 로 큐브 면에서 그린다.
- --sides-from: 옆면 넷은 그 폴더의 <pano>/da3.npz 앞 네 장 (11절 H_c4 의 옆면 묶음) 을 그대로 쓴다. 없으면 옆면 넷 (큐브 면 그대로) 을 한 묶음으로 새로 돌린다.
- 고리마다 네 장을 한 묶음 (한 클립, f_px = 1024) 으로 넣는다. 정밀도는 공개 기본값 (bf16 autocast) 이다.
- 저장: <out>/<pano>/da3.npz (depth_to_faces.py 형식, 뷰 순서 = 옆면 넷 · 고리마다 넷) · da3_info.json. 하늘 (무한) 은 0.
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import multiprocessing as mp
import numpy as np
from PIL import Image
import spotlib, cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
PIDS, OUT = sys.argv[1].split(','), sys.argv[2]
PITCHES = [float(x) for x in arg('--pitches', '-35,35').split(',')]
SIDES_FROM = arg('--sides-from', '')
R0 = spotlib.R0; FN = 2048; FPX = 1024.0; YAWS = [0.0, 90.0, 180.0, 270.0]
SIDES = ['front', 'right', 'back', 'left']
K = np.array([[FPX, 0, FN / 2], [0, FPX, FN / 2], [0, 0, 1.0]])
_F = None


def _init(pid):
    global _F
    _F = spotlib.load_faces(pid)


def _render(yp):
    img, R = spotlib.render(_F, yp[0], yp[1], FN, 90.0)
    return img, R


import torch
from depth_pro_2 import DepthPro2
from depth_pro_2.model import to_normalized_tensor
t0 = time.time()
model = DepthPro2.from_pretrained(os.path.join(R0, 'weights', 'depth-pro-2', 'DepthPro2-H'), precision=torch.bfloat16).to('cuda').eval()
dev = torch.device('cuda'); load_s = round(time.time() - t0, 1)
print(f'모델 DepthPro2-H 올림 {load_s}초 · 고리 {PITCHES} · 옆면 {"다시 씀 " + SIDES_FROM if SIDES_FROM else "새로 돌림"}', flush=True)


def infer_clip(imgs):
    x = torch.stack([to_normalized_tensor(im, dev) for im in imgs])
    torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats(); ts = time.time()
    pr = model.infer(x, f_px=FPX)
    torch.cuda.synchronize(); dt = time.time() - ts; pk = torch.cuda.max_memory_allocated() / 2 ** 30
    d = pr['depth'].float().cpu().numpy(); del pr, x; torch.cuda.empty_cache()
    return d, dt, pk


os.makedirs(OUT, exist_ok=True)
for pid in PIDS:
    od = os.path.join(OUT, pid)
    if os.path.exists(os.path.join(od, 'da3.npz')):
        print(pid, '있음 → 건너뜀', flush=True); continue
    tr = time.time()
    views = [(y, p) for p in PITCHES for y in YAWS]
    with mp.get_context('fork').Pool(4, initializer=_init, initargs=(pid,)) as pool:
        rendered = pool.map(_render, views, chunksize=1)
    render_s = round(time.time() - tr, 1)
    spotlib.comfy_wait()
    names, yaw, pitch, RV, D, secs, peaks = [], [], [], [], [], [], []
    if SIDES_FROM:
        a = np.load(os.path.join(SIDES_FROM, pid, 'da3.npz'))
        nm = [str(x) for x in a['names']]
        for f in SIDES:
            k = nm.index(f); names.append(f); yaw.append(float(a['yaw'][k])); pitch.append(0.0); RV.append(a['R_view'][k]); D.append(a['depth'][k].astype(np.float32))
    else:
        imgs = [np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pid, f + '.jpg')).convert('RGB')) for f in SIDES]
        d, dt, pk = infer_clip(imgs); secs.append(dt); peaks.append(pk)
        for k, f in enumerate(SIDES):
            names.append(f); yaw.append(float(YAWS[k])); pitch.append(0.0); RV.append(cube.face_R(f, 0.0))
            D.append(np.where(np.isfinite(d[k]) & (d[k] > 0), d[k], 0).astype(np.float32))
    for p in PITCHES:
        idx = [k for k, v in enumerate(views) if v[1] == p]
        d, dt, pk = infer_clip([rendered[k][0] for k in idx]); secs.append(dt); peaks.append(pk)
        for j, k in enumerate(idx):
            names.append(f'y{int(views[k][0]):03d}_p{int(p):+03d}'); yaw.append(views[k][0]); pitch.append(p); RV.append(rendered[k][1])
            D.append(np.where(np.isfinite(d[j]) & (d[j] > 0), d[j], 0).astype(np.float32))
    os.makedirs(od, exist_ok=True)
    S = len(names)
    np.savez_compressed(os.path.join(od, 'da3.npz'), names=np.array(names), yaw=np.array(yaw), pitch=np.array(pitch), R_view=np.stack(RV), K=K,
                        depth=np.stack(D), conf=np.ones((S, 1, 1), np.float16), sky=np.zeros((S, 1, 1), bool),
                        pred_extrinsic=np.zeros((S, 3, 4)), pred_intrinsic=np.zeros((S, 3, 3)), chunk=np.arange(S))
    rep = dict(pano=pid, model='Depth Pro 2 DepthPro2-H (apple-amlr, bf16)', views=S, names=names, res=FN, fov_deg=90.0, f_px_given=FPX,
               sides='reused ' + SIDES_FROM if SIDES_FROM else 'clip of 4 cube faces', pitches=PITCHES, render_s=render_s,
               seconds_per_clip=[round(s, 2) for s in secs], gpu_peak_gib=round(max(peaks), 2) if peaks else None, load_s=load_s)
    json.dump(rep, open(os.path.join(od, 'da3_info.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps({k: rep[k] for k in ('pano', 'views', 'render_s', 'seconds_per_clip', 'gpu_peak_gib')}, ensure_ascii=False), flush=True)
