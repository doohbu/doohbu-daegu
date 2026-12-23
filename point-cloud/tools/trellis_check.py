"""TRELLIS.2 생성 메시 방향 점검 (내부 전용): 뷰어에 놓은 자리 (trellis_120.json) 와 그 자리를 세로축으로 180° 돌린 자리에서
입력 카메라 (파노라마 muhfN8, VGGT 자세) 로 다시 그려, SAM 3 마스크 · 입력 사진과 비교한다.
사용: ~/apt-recon/venv/bin/python -I tools/trellis_check.py
- 그리기: 표면 점 400만 개 (텍스처 색) 를 깊이 버퍼로 찍는다. 뒷면이 틈으로 새지 않게 5×5 안 가장 가까운 깊이 + 1 m 보다 먼 점은 버린다.
- 비교 (원래 1024² 시점, 자르기 · 늘리기 전): 실루엣 IoU (SAM 3 마스크 · v5 모델 실루엣), 겹친 화소의 밝기 상관 · 고역 (σ 6 px 흐림을 뺀) 상관.
- 숫자: work/trellis/check_orient.json. 그림 (사진 포함): work/trellis/private/check_orient.jpg — 보고서 · 외부에 쓰지 않는다.
"""
import json, os, sys
import numpy as np, trimesh
from PIL import Image
from scipy import ndimage
from scipy.spatial.transform import Rotation
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import views
D = os.path.join(HERE, '..')
inp = json.load(open(f'{D}/work/trellis/input_120.json'))
fit = json.load(open(f'{D}/work/viewer/trellis_120.json'))
v = np.load(f'{D}/work/vggt_full/views_world.npz')
pose = {str(p): (R, C) for p, R, C in zip(v['pano_pids'], v['pano_R'], v['pano_C'])}
Rw2p, C = pose[inp['pid']]; assert np.allclose(C, inp['C'])
N = 1024; f = (N / 2) / np.tan(np.radians(inp['fov']) / 2)
M = views.view_R(inp['yaw_pano'], inp['pitch']) @ Rw2p            # 세계 → 카메라 (x 오른쪽 · y 아래 · z 앞)

m = trimesh.load(f'{D}/work/trellis/out_120.glb', force='mesh')
P, fi = trimesh.sample.sample_surface(m, 4_000_000, seed=0)              # PBR 재질은 sample_color 가 안 돼 UV 로 직접 읽는다
bary = trimesh.triangles.points_to_barycentric(m.triangles[fi], P)
uv = np.einsum('ij,ijk->ik', bary, m.visual.uv[m.faces[fi]])
col = trimesh.visual.color.uv_to_color(uv, m.visual.material.baseColorTexture)[:, :3].astype(np.float32)
lo, hi = m.vertices.min(0), m.vertices.max(0); mid = (lo + hi) / 2
R = Rotation.from_quat([*fit['wxyz'][1:], fit['wxyz'][0]]).as_matrix(); S = np.asarray(fit['scale']); T = np.asarray(fit['position'])
Xw = T + (P * S) @ R.T
cb = T + R @ (S * np.array([mid[0], lo[1], mid[2]])); cb[2] = 0.0   # 윤곽 상자 가운데 (세로축)
Rz = np.diag([-1.0, -1.0, 1.0])
cands = {'placed': Xw, 'rot180': (Xw - cb) @ Rz.T + cb}


def render(X):
    c = (X - C) @ M.T
    ok = c[:, 2] > 0.5; c = c[ok]; cl = col[ok]
    px = np.round(f * c[:, 0] / c[:, 2] + N / 2 - 0.5).astype(np.int64); py = np.round(f * c[:, 1] / c[:, 2] + N / 2 - 0.5).astype(np.int64)
    ok = (px >= 0) & (px < N) & (py >= 0) & (py < N)
    idx = py[ok] * N + px[ok]; d = c[ok, 2]; cl = cl[ok]
    o = np.lexsort((d, idx)); idx, d, cl = idx[o], d[o], cl[o]
    first = np.r_[True, idx[1:] != idx[:-1]]
    dep = np.full(N * N, np.inf); img = np.zeros((N * N, 3), np.float32)
    dep[idx[first]] = d[first]; img[idx[first]] = cl[first]
    dep = dep.reshape(N, N); img = img.reshape(N, N, 3)
    vis = np.isfinite(dep) & (dep <= ndimage.minimum_filter(dep, 5) + 1.0)
    sil = ndimage.binary_fill_holes(ndimage.binary_closing(np.isfinite(dep), iterations=3))
    return img, vis, sil


photo = np.asarray(Image.open(f"{D}/work/trellis/private/view_{inp['pid'][:6]}.png").convert('RGB')).astype(np.float32)
x0, y0, x1, y1 = inp['crop_box']
al = Image.open(f'{D}/work/trellis/private/input_120_sam3.png').getchannel('A').resize((x1 - x0, y1 - y0), Image.BILINEAR)
sam = np.zeros((N, N), bool); sam[y0:y1, x0:x1] = np.asarray(al) > 127
v5 = np.load(f'{D}/work/trellis/private/sil_120.npy').astype(bool)
iou = lambda a, b: float((a & b).sum() / max((a | b).sum(), 1))
gray = lambda im: im @ np.array([0.299, 0.587, 0.114], np.float32)
hp = lambda g: g - ndimage.gaussian_filter(g, 6)
corr = lambda a, b: float(np.corrcoef(a, b)[0, 1])
gp = gray(photo)
out = {'input_crop_box': inp['crop_box'], 'input_stretch_x_over_y': round(((x1 - x0) and 1024 / (x1 - x0)) / (1024 / (y1 - y0)), 3),
       'v5_sil_iou_sam3': round(iou(v5, sam), 3), 'cands': {}}
tiles = [photo]
for k, X in cands.items():
    img, vis, sil = render(X)
    w = vis & sam
    gr = gray(img)
    out['cands'][k] = {'sil_iou_sam3': round(iou(sil, sam), 3), 'sil_iou_v5': round(iou(sil, v5), 3), 'overlap_px': int(w.sum()),
                       'gray_corr': round(corr(gr[w], gp[w]), 3), 'highpass_corr': round(corr(hp(gr)[w], hp(gp)[w]), 3)}
    t = photo * 0.25 + 255 * 0.75; t[vis] = img[vis]; tiles.append(t)
    print(k, out['cands'][k])
best = max(out['cands'], key=lambda k: out['cands'][k]['gray_corr'] + out['cands'][k]['sil_iou_sam3'])   # 고역 상관은 둘 다 0 근처 (창 위치는 안 맞음)
out['better'] = best
json.dump(out, open(f'{D}/work/trellis/check_orient.json', 'w'), ensure_ascii=False, indent=1)
Image.fromarray(np.concatenate([np.asarray(Image.fromarray(t.clip(0, 255).astype(np.uint8)).resize((512, 512))) for t in tiles], 1)).save(
    f'{D}/work/trellis/private/check_orient.jpg', quality=85)
print(json.dumps(out, ensure_ascii=False))
