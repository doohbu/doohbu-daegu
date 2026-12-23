"""15절: 한 자리 3DGS 를 여러 시점에서 그려 본다 (내부 점검용 — 사진에서 나온 색이라 그림은 work/ · scratchpad 에만 둔다).
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/gs/spot_render.py <ckpt> <prep 폴더> <out 폴더> [--center x,y,z] [--pano SXE-8TBCNqMLn0QonR2xRg]
- 그 파노라마 면 다섯 (학습 · 평가 뷰) 을 사진과 나란히 그린다 (왼쪽 사진 · 오른쪽 렌더, 무시 화소는 사진에 자주색으로).
- 위에서 내려다본 뷰 (높이 150 m, 60 m 너비), 45° 조감 넷 (거리 45 m), 파노라마에서 옆으로 3 m 옮긴 길 높이 뷰 넷을 그린다.
- 렌더는 검은 배경이다 (하늘은 alpha 0 으로 학습).
"""
import json, sys, math
from pathlib import Path
import numpy as np
import torch
from PIL import Image
sys.path.insert(0, '/home/doohbu/apt-recon/tools')
from gs_common import render, load_splats

ckpt, prep, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
PANO = arg('--pano', 'SXE-8TBCNqMLn0QonR2xRg')
out.mkdir(parents=True, exist_ok=True)
dev = 'cuda'
splats, d = load_splats(ckpt, dev)
shd = int(d.get('sh_degree', 3))
meta = json.loads((prep / 'scene.json').read_text())
fr = meta['frames']
app = d.get('app')


def look_at(C, L, up=(0, 0, 1.0)):
    C, L, up = np.asarray(C, float), np.asarray(L, float), np.asarray(up, float)
    f = L - C; f /= np.linalg.norm(f)
    if abs(f @ up) > 0.999:
        up = np.array([0, 1.0, 0])
    r = np.cross(f, up); r /= np.linalg.norm(r); dn = np.cross(f, r)
    R = np.stack([r, dn, f])                        # 행 = 카메라 x (오른쪽) · y (아래) · z (앞)
    w2c = np.eye(4); w2c[:3, :3] = R; w2c[:3, 3] = -R @ C
    return torch.tensor(w2c, dtype=torch.float32, device=dev)


def K_of(f, W, H):
    return torch.tensor([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1]], dtype=torch.float32, device=dev)


@torch.no_grad()
def draw(w2c, K, W, H, path):
    img = render(splats, w2c, K, W, H, shd)[0][0].clamp(0, 1)
    a = (img.cpu().numpy() * 255).astype(np.uint8)
    Image.fromarray(a).save(path, quality=90)
    return a


# 1) 그 파노라마 면 다섯: 사진 | 렌더
idx = [i for i, f in enumerate(fr) if PANO in f['src']]
test = set(range(0, len(fr), 8))
rows, cen = [], []
for i in idx:
    f = fr[i]; W, H = f['width'], f['height']
    K = torch.tensor(f['K'], dtype=torch.float32, device=dev); w2c = torch.eye(4, device=dev); w2c[:3] = torch.tensor(f['w2c'], dtype=torch.float32, device=dev)
    gt = np.asarray(Image.open(prep / 'images' / f['name']).convert('RGB'))
    ig = Path('work/spot_SXE/ignore') / (Path(f['name']).stem + '.png')
    if ig.exists():
        m = np.asarray(Image.open(ig).resize((W, H)))[..., None] > 0
        gt = np.where(m, (gt * 0.4 + np.array([255, 0, 255]) * 0.6).astype(np.uint8), gt)
    rd = draw(w2c, K, W, H, out / f'pano_{Path(f["name"]).stem}.jpg')
    rows.append(np.concatenate([gt, np.full((H, 6, 3), 255, np.uint8), rd], 1))
    R_ = np.asarray(f['w2c'])[:, :3]; t_ = np.asarray(f['w2c'])[:, 3]; cen.append(-R_.T @ t_)
    print(f['src'], '평가 뷰' if i in test else '학습 뷰')
if rows:
    Image.fromarray(np.concatenate([r[::2, ::2] for r in rows], 0)).save(out / 'pano_vs_render.jpg', quality=88)
C0 = np.mean(cen, 0) if cen else np.array([float(x) for x in arg('--center', '0,0,0').split(',')])
print('파노라마 중심', np.round(C0, 2))
g = C0 - np.array([0, 0, 2.4])                     # 카메라 아래 땅 (카메라 높이 2.4 m)
# 2) 위에서 (150 m 높이, 60 m 너비)
W = H = 1024
draw(look_at(g + [0, 0.001, 150], g, up=(0, 1, 0)), K_of(W * 150 / 60, W, H), W, H, out / 'top_60m.jpg')
draw(look_at(g + [0, 0.001, 150], g, up=(0, 1, 0)), K_of(W * 150 / 120, W, H), W, H, out / 'top_120m.jpg')
# 3) 45° 조감 넷 (거리 45 m)
for nm, az in (('sw', 225), ('se', 135), ('ne', 45), ('nw', 315)):
    dxy = np.array([math.sin(math.radians(az)), math.cos(math.radians(az))]) * 45 / math.sqrt(2)
    draw(look_at(g + [dxy[0], dxy[1], 45 / math.sqrt(2)], g + [0, 0, 5]), K_of(W / 2 / math.tan(math.radians(30)), W, H), W, H, out / f'aerial45_{nm}.jpg')
# 4) 파노라마에서 옆으로 3 m 옮긴 길 높이 뷰 (학습 밖)
for nm, (dx, dy) in (('e3', (3, 0)), ('n3', (0, 3)), ('w3', (-3, 0)), ('s3', (0, -3))):
    Cn = C0 + [dx, dy, 0]
    dv = np.array([dx, dy, 0.0]); dv /= np.linalg.norm(dv)
    draw(look_at(Cn, Cn + dv * 10 + np.array([0, 0, -1.0])), K_of(W / 2, W, H), W, H, out / f'street_{nm}.jpg')
print('그림 →', out)
