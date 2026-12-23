"""15-7절: 한 파노라마의 회전 뷰를 Depth Pro (Apple, 1536 px 미터 깊이) 로 돌린다. da3_spot.py 와 같은 뷰 · 같은 저장 형식이다 (내부 전용).
사용: venv-depthpro/bin/python -I tools/depthpro_spot.py <pano_id> <out 폴더> [--res 1536] [--fov 90]
      [--step 5 --pitches 0,-40,40 | --rings 0:10,-32:10,32:10,-64:20,64:20 | --views 0:0,…] [--fp32] [--limit N]
- --fov: 뷰 화각 (도). 67.5 면 1536 px 의 화소당 각도가 큐브 면 사진 (90° 에 2048 px, 0.044°) 과 같다 (사용자 "사진과 같은 해상도로 depth").
- --rings: '올려본각:방위 간격' 목록. 고리마다 방위 0° 부터 그 간격으로 뷰를 둔다.
- 뷰는 da3_spot.py 와 같다 (틀: 앞 +y · 오른쪽 +x · 위 +z, 화각 90°). Depth Pro 는 한 장씩 본다 (여러 뷰를 함께 보지 않는다).
- 초점 거리는 그린 뷰의 값 (f = res/2) 을 준다. 그래서 깊이 = 1 / (정규 역깊이 × W / f) 로 바로 미터다.
  Depth Pro 가 스스로 추정한 화각도 함께 남긴다 (실제 90°).
- 가중치: weights/depth-pro/depth_pro.pt (Apple, LICENSE = third_party/ml-depth-pro/LICENSE, Apple 샘플 코드 라이선스).
- 저장: <out>/da3.npz · <out>/da3_info.json (이름은 da3_spot_rays.py 가 그대로 읽게 같게 둔다). sky 는 모두 False (가림판은 합칠 때 SAM 3 로).
- GPU: ComfyUI 큐 (127.0.0.1:8189) 가 비었는지 먼저 본다 (넣지 않는다).
"""
import json, math, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
pid, out = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
RES = arg('--res', 1536); STEP = arg('--step', 0.0); LIMIT = arg('--limit', 0); FOV = arg('--fov', 90.0)
FPX = (RES / 2) / math.tan(math.radians(FOV / 2))
if '--rings' in sys.argv:
    VIEWS = [(float(y), float(r.split(':')[0])) for r in arg('--rings', '').split(',') for y in np.arange(0.0, 360.0 - 1e-6, float(r.split(':')[1]))]
elif STEP > 0:
    VIEWS = [(float(y), float(p)) for p in arg('--pitches', '0,-40,40').split(',') for y in np.arange(0.0, 360.0 - 1e-6, STEP)]
else:
    VIEWS = [tuple(float(x) for x in s.split(':')) for s in arg('--views', '0:0').split(',')]
if LIMIT:
    VIEWS = VIEWS[:LIMIT]
os.makedirs(out, exist_ok=True)
faces = {f: np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pid, f + '.jpg')).convert('RGB'), np.float32) for f in cube.FACES}
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}


def view_R(yaw, pitch):
    a, p = math.radians(yaw), math.radians(pitch)
    z = np.array([math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), math.sin(p)])
    up = np.array([0, 0, 1.0]); y = -(up - (up @ z) * z); y /= np.linalg.norm(y)
    return np.stack([np.cross(y, z), y, z])


def render(R):
    jj, ii = np.meshgrid(np.arange(RES) + 0.5, np.arange(RES) + 0.5)
    d = np.stack([(jj - RES / 2) / FPX, (ii - RES / 2) / FPX, np.ones_like(jj)], -1).reshape(-1, 3) @ R
    col = np.zeros((len(d), 3), np.float32); done = np.zeros(len(d), bool)
    for f in cube.FACES:
        dc = d @ FR[f].T
        ok = ~done & (dc[:, 2] > 1e-6) & (np.abs(dc[:, 0]) <= dc[:, 2] * 1.0001) & (np.abs(dc[:, 1]) <= dc[:, 2] * 1.0001)
        img = faces[f]; Hh, Ww = img.shape[:2]
        u = (Ww / 2) * dc[ok, 0] / dc[ok, 2] + Ww / 2 - 0.5; v = (Hh / 2) * dc[ok, 1] / dc[ok, 2] + Hh / 2 - 0.5
        x0 = np.clip(np.floor(u).astype(int), 0, Ww - 2); y0 = np.clip(np.floor(v).astype(int), 0, Hh - 2)
        ax = np.clip(u - x0, 0, 1)[:, None]; ay = np.clip(v - y0, 0, 1)[:, None]
        col[ok] = img[y0, x0] * (1 - ax) * (1 - ay) + img[y0, x0 + 1] * ax * (1 - ay) + img[y0 + 1, x0] * (1 - ax) * ay + img[y0 + 1, x0 + 1] * ax * ay
        done |= ok
    assert done.all()
    return np.clip(col + 0.5, 0, 255).astype(np.uint8).reshape(RES, RES, 3)


while True:
    try:
        q = json.load(urllib.request.urlopen('http://127.0.0.1:8189/queue', timeout=3)); busy = len(q.get('queue_running', [])) + len(q.get('queue_pending', []))
    except Exception:
        busy = 0
    if not busy:
        break
    print('ComfyUI 에 일이 있어 30초 기다림', flush=True); time.sleep(30)

import torch
import depth_pro
from depth_pro.depth_pro import DEFAULT_MONODEPTH_CONFIG_DICT
from dataclasses import replace
prec = torch.float32 if '--fp32' in sys.argv else torch.half
cfg = replace(DEFAULT_MONODEPTH_CONFIG_DICT, checkpoint_uri=os.path.join(R0, 'weights', 'depth-pro', 'depth_pro.pt'))
t0 = time.time()
model, transform = depth_pro.create_model_and_transforms(config=cfg, device=torch.device('cuda'), precision=prec)
model.eval()
print(f'모델 올림 {time.time() - t0:.0f}초 ({prec})', flush=True)
torch.cuda.reset_peak_memory_stats()
S = len(VIEWS)
depth = np.zeros((S, RES, RES), np.float32); fov = np.zeros(S); RV = np.zeros((S, 3, 3)); names = []
t1 = time.time()
for k, (yaw, pitch) in enumerate(VIEWS):
    R = view_R(yaw, pitch); RV[k] = R
    img = render(R)
    x = transform(img).unsqueeze(0).to('cuda')
    with torch.inference_mode():
        inv_c, fov_deg = model.forward(x)                      # 1536 이면 크기를 바꾸지 않는다
        f_px = torch.tensor(FPX, device='cuda', dtype=inv_c.dtype)
        inv = inv_c * (RES / f_px)
        d = 1.0 / torch.clamp(inv, min=1e-4, max=1e4)
    depth[k] = d.squeeze().float().cpu().numpy(); fov[k] = float(fov_deg.squeeze().float().cpu())
    names.append(f'{k:03d}_y{int(round(yaw)):03d}_p{int(pitch):+03d}')
    if k % 24 == 23 or k == S - 1:
        print(f'  {k + 1}/{S} · {time.time() - t1:.0f}초 · 장당 {(time.time() - t1) / (k + 1):.2f}초', flush=True)
dt = time.time() - t1
K = np.array([[FPX, 0, RES / 2], [0, FPX, RES / 2], [0, 0, 1.0]])
np.savez_compressed(os.path.join(out, 'da3.npz'), names=np.array(names), yaw=np.array([v[0] for v in VIEWS]), pitch=np.array([v[1] for v in VIEWS]),
                    R_view=RV, K=K, depth=depth, conf=np.ones((S, 1, 1), np.float16), sky=np.zeros((S, 1, 1), bool),
                    pred_extrinsic=np.zeros((S, 3, 4)), pred_intrinsic=np.zeros((S, 3, 3)), chunk=np.arange(S))
info = dict(pano=pid, model='Depth Pro (apple/ml-depth-pro, depth_pro.pt)', views=S, res=RES, fov_deg=FOV, deg_per_px=round(FOV / RES, 4), precision=str(prec), seconds=round(dt, 1),
            sec_per_view=round(dt / S, 2), gpu_peak_gib=round(torch.cuda.max_memory_allocated() / 2 ** 30, 2), f_px_given=round(FPX, 2),
            fov_pred_deg=dict(median=round(float(np.median(fov)), 2), p10=round(float(np.percentile(fov, 10)), 2), p90=round(float(np.percentile(fov, 90)), 2)),
            depth_median=round(float(np.median(depth)), 2))
json.dump(info, open(os.path.join(out, 'da3_info.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps(info, ensure_ascii=False), flush=True)
