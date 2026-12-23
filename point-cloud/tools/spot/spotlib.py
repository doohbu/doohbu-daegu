"""spot_lab 공용 함수: 회전 뷰 그리기 · DA3 올리기 · ComfyUI 큐 확인 (내부 전용).
- view_R · sample 은 tools/da3_spot.py 와 같은 계산이다 (그 파일은 고치지 않고 옮겨 썼다). render_views.py 점검에서 DA3 입력 화소와 차 0 을 확인했다.
- 파노라마 틀: 앞 (front 면) = +y, 오른쪽 = +x, 위 = +z. 방위는 앞에서 시계 방향, 올려본각은 위가 +.
- get_model 은 da3_spot.py 와 같이 ViT 블록 가중치를 CPU 에 두고 쓸 때만 GPU 로 옮긴다.
"""
import json, math, os, sys, time, urllib.request
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
R0 = os.path.abspath(os.path.join(HERE, '..', '..', '..'))          # runs/streetview-recon
sys.path.insert(0, os.path.join(R0, 'tools'))
import cube

FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}


def view_R(yaw, pitch):
    a, p = math.radians(yaw), math.radians(pitch)
    z = np.array([math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), math.sin(p)])
    up = np.array([0, 0, 1.0])
    y = -(up - (up @ z) * z); y /= np.linalg.norm(y)
    return np.stack([np.cross(y, z), y, z])


def sample(faces, dirs):
    col = np.zeros((len(dirs), 3), np.float32); done = np.zeros(len(dirs), bool)
    for f in cube.FACES:
        d = dirs @ FR[f].T
        ok = ~done & (d[:, 2] > 1e-6)
        ok &= (np.abs(d[:, 0]) <= d[:, 2] * 1.0001) & (np.abs(d[:, 1]) <= d[:, 2] * 1.0001)
        if not ok.any():
            continue
        img = faces[f]; Hh, Ww = img.shape[:2]; fx = Ww / 2
        u = fx * d[ok, 0] / d[ok, 2] + Ww / 2 - 0.5; v = fx * d[ok, 1] / d[ok, 2] + Hh / 2 - 0.5
        x0 = np.clip(np.floor(u).astype(int), 0, Ww - 2); y0 = np.clip(np.floor(v).astype(int), 0, Hh - 2)
        ax = np.clip(u - x0, 0, 1)[:, None]; ay = np.clip(v - y0, 0, 1)[:, None]
        col[ok] = img[y0, x0] * (1 - ax) * (1 - ay) + img[y0, x0 + 1] * ax * (1 - ay) + img[y0 + 1, x0] * (1 - ax) * ay + img[y0 + 1, x0 + 1] * ax * ay
        done |= ok
    return col, done


def load_faces(pid):
    return {f: np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pid, f + '.jpg')).convert('RGB'), np.float32) for f in cube.FACES}


def focal(res, fov):
    return (res / 2) / math.tan(math.radians(fov / 2))


def cam_rays(res, fov, height=None):
    """가로 res · 세로 height (없으면 정사각형) 화소의 광선. fov 는 가로 화각이다 (5절 직사각형 뷰)."""
    h = height or res
    f = focal(res, fov)
    jj, ii = np.meshgrid(np.arange(res) + 0.5, np.arange(h) + 0.5)
    return np.stack([(jj - res / 2) / f, (ii - h / 2) / f, np.ones_like(jj)], -1).reshape(-1, 3)


def render(faces, yaw, pitch, res, fov, height=None):
    """da3_spot.py render 와 같은 계산: (방위, 올려본각, 가로 크기, 가로 화각[, 세로 크기]) → uint8 (세로, 가로, 3), 회전 R (틀 → 카메라)."""
    h = height or res
    R = view_R(yaw, pitch)
    col, ok = sample(faces, cam_rays(res, fov, h) @ R)
    assert ok.all()
    return np.clip(col + 0.5, 0, 255).astype(np.uint8).reshape(h, res, 3), R


def comfy_wait():
    while True:
        try:
            q = json.load(urllib.request.urlopen('http://127.0.0.1:8189/queue', timeout=3))
            busy = len(q.get('queue_running', [])) + len(q.get('queue_pending', []))
        except Exception:
            busy = 0
        if not busy:
            return
        print('ComfyUI 에 일이 있어 30초 기다림', flush=True); time.sleep(30)


def get_model(weights=None):
    import torch
    from depth_anything_3.api import DepthAnything3
    from depth_anything_3.model.dinov2.vision_transformer import DinoVisionTransformer
    weights = weights or os.path.join(R0, 'weights', 'DA3NESTED-GIANT-LARGE-1.1')
    t0 = time.time()
    m = DepthAnything3.from_pretrained(weights).to('cuda').eval(); m.requires_grad_(False)
    for vit in [mm for mm in m.modules() if isinstance(mm, DinoVisionTransformer)]:
        for blk in vit.blocks:
            cpu = {k: p.data.to('cpu').pin_memory() for k, p in blk.named_parameters()}
            for k, p in blk.named_parameters():
                p.data = cpu[k]

            def pre(mod, args, cpu=cpu):
                for k, p in mod.named_parameters():
                    p.data = cpu[k].to('cuda', non_blocking=True)

            def post(mod, args, out_, cpu=cpu):
                for k, p in mod.named_parameters():
                    p.data = cpu[k]
            blk.register_forward_pre_hook(pre); blk.register_forward_hook(post)
    torch.cuda.empty_cache()
    return m, round(time.time() - t0, 1)
