"""한 지점 복원의 단계별 3D (내부 전용). 파노라마 틀을 정합 자세 G 의 회전으로 세워 카메라를 원점에 둔다. GLB = (동, 위, −북)."""
import io, json, os, sys
import numpy as np, trimesh
from PIL import Image
sys.path.insert(0, os.path.expanduser('~/lightlab/runs/streetview-recon/tools'))
import cube
S = os.path.expanduser('~/lightlab/runs/streetview-recon/work/'); O = os.path.expanduser('~/lightlab/runs/viewer-3d/www/d/')
ID = 'SXE-8TBCNqMLn0QonR2xRg'; PH = os.path.expanduser('~/lightlab/runs/streetview/naver-hist/panos/') + ID + '/'
R0 = np.array(json.load(open(S + 'spot_lab/hyb19/register/poses.json'))['G'][ID]['R_pano_to_world'])
# 면 카메라 (x 오른쪽, y 아래, z 앞) → 파노라마 틀 (front = +y, right = +x, 위 = +z). 줄 = 카메라 축
AX = {'front': [[1, 0, 0], [0, 0, -1], [0, 1, 0]], 'right': [[0, -1, 0], [0, 0, -1], [1, 0, 0]], 'back': [[-1, 0, 0], [0, 0, -1], [0, -1, 0]],
      'left': [[0, 1, 0], [0, 0, -1], [-1, 0, 0]], 'top': [[1, 0, 0], [0, 1, 0], [0, 0, 1]], 'bottom': [[1, 0, 0], [0, -1, 0], [0, 0, -1]]}
AX = {k: np.array(v, float) for k, v in AX.items()}
g3 = lambda X: np.stack([X[:, 0], X[:, 2], -X[:, 1]], -1)
PM = trimesh.visual.material.PBRMaterial


def tex(im, uv, n, q=84):
    b = io.BytesIO(); im.convert('RGB').save(b, 'JPEG', quality=q); b.seek(0); im = Image.open(b); im.load()
    return trimesh.visual.TextureVisuals(uv=uv, material=PM(name=n, baseColorTexture=im, metallicFactor=0., roughnessFactor=1., doubleSided=True))


def out(name, items):
    s = trimesh.Scene(); [s.add_geometry(m, geom_name=n, node_name=n) for n, m in items]; s.export(O + name); print(name, round(os.path.getsize(O + name) / 1e6, 2), 'MB', flush=True)


def quad(cx, cy, z, h, A): p = np.array([[cx - h, cy - h, z], [cx + h, cy - h, z], [cx + h, cy + h, z], [cx - h, cy + h, z]], float); return g3(p @ A @ R0.T)


UVQ = np.array([[0, 1], [1, 1], [1, 0], [0, 0]], float); FQ = [[0, 1, 2], [0, 2, 3]]


def box():
    out('spotbox.glb', [(n, trimesh.Trimesh(quad(0, 0, 10, 10, A), FQ, process=False, visual=tex(Image.open(PH + n + '.jpg').resize((1280, 1280), Image.LANCZOS), UVQ, n))) for n, A in AX.items()])


def cards():
    z = np.load(S + 'spot_SXE/da3/da3.npz'); I = []
    for i, n in enumerate(z['names']):
        I.append((str(n), trimesh.Trimesh(quad(0, 0, 4, 1.25, z['R_view'][i]), FQ, process=False, visual=tex(Image.fromarray(z['views'][i]), UVQ, str(n)))))
    b = trimesh.creation.icosphere(2, .22); b.visual = trimesh.visual.TextureVisuals(material=PM(baseColorFactor=[215, 60, 45, 255], metallicFactor=0., roughnessFactor=1.)); out('spotviews.glb', I + [('cam', b)])


def dp2(): surf(S + 'spot_lab/dp2/faces_H_c4/' + ID + '/', '-dp2')


def surf(D=S + 'spot_SXE/da3_faces1008/', tag=''):
    st = 14; T, C = [], []; lost = {}
    for n, A in AX.items():
        d = np.load(f'{D}depth_{n}.npy', mmap_mode='r'); ij = np.append(np.arange(0, 2048, st), 2047); k = len(ij); z = np.array(d[np.ix_(ij, ij)], float); z[~(z > 0)] = np.nan
        if n == 'top': z[np.asarray(Image.open(PH + 'top.jpg').convert('RGB'))[np.ix_(ij, ij)].min(-1) > 200] = np.nan      # 햇빛 번짐을 물체로 잡은 곳
        x = (ij + .5) / 1024 - 1; x[0], x[-1] = -1, 1; X = np.stack([x[None, :] * z, x[:, None] * z, z], -1).reshape(-1, 3); r = np.linalg.norm(X, axis=1); r[r > 60] = np.nan
        q = np.arange(k * k).reshape(k, k); a, b, c, e = q[:-1, :-1].ravel(), q[:-1, 1:].ravel(), q[1:, 1:].ravel(), q[1:, :-1].ravel(); F = np.r_[np.c_[a, b, c], np.c_[a, c, e]]
        t = r[F]; F = F[np.isfinite(t).all(1) & (np.nanmax(np.nan_to_num(t, nan=9e9), 1) < 1.13 * np.nanmin(np.nan_to_num(t, nan=9e9), 1))]
        u, inv = np.unique(F, return_inverse=True); F = inv.reshape(-1, 3); lost[n] = round(1 - len(F) / (2 * (k - 1) ** 2), 2); P = g3(X[u] @ A @ R0.T); uv = np.c_[(ij[u % k] + .5) / 2048, 1 - (ij[u // k] + .5) / 2048]
        T.append((n, trimesh.Trimesh(P, F, process=False, visual=tex(Image.open(PH + n + '.jpg').resize((1280, 1280), Image.LANCZOS), uv, n))))
        s = np.clip(np.log(r[u] / 2) / np.log(20), 0, 1)[:, None]; col = np.where(s < .5, np.array([45, 85, 165]) + (np.array([225, 220, 195]) - [45, 85, 165]) * s * 2, np.array([225, 220, 195]) + (np.array([200, 75, 40]) - [225, 220, 195]) * (s * 2 - 1))
        C.append((n, trimesh.Trimesh(P, F, process=False, vertex_colors=np.c_[col, np.full(len(col), 255)].astype(np.uint8))))
    print('빈 비율', lost, '삼각형', sum(len(m.faces) for _, m in T)); out(f'spotmesh{tag}.glb', T); f = R0 @ [0, 1, 0]; print('앞 방향', [round(float(v), 3) for v in (f[0], f[2], -f[1])])


def many():
    z = np.load(S + 'spot_lab/hyb19/register/fused_G.npz'); P, N = z['P'], z['pano']; c = np.median(P[::50], 0); k = np.flatnonzero((np.abs(P - c) < [45, 55, 25]).all(1)); k = np.random.default_rng(0).permutation(k)[:4000000]; P, N = P[k], N[k]
    q = np.floor((P - P.min(0)) / .1).astype(np.int64); m = q.max(0) + 1; _, i = np.unique((q[:, 0] * m[1] + q[:, 1]) * m[2] + q[:, 2], return_index=True); i = np.random.default_rng(1).permutation(i)[:600000]; P, N = P[i], N[i]
    import colorsys
    pal = np.array([colorsys.hls_to_rgb(j * .618 % 1, .47, .6) for j in range(19)]) * 255; lo, hi = P.min(0), P.max(0); s = (hi - lo) / 65535
    open(O + 'spot19c.bin', 'wb').write(np.round((P - lo) / s).astype('<u2').tobytes() + pal[N].astype('u1').tobytes()); json.dump(dict(n=len(P), lo=lo.tolist(), s=s.tolist()), open(O + 'spot19c.json', 'w')); print('spot19c', len(P))


def check():
    for f in AX: print(f, np.abs(cube.face_R(f, 0) - AX[f]).max().round(6))


globals()[sys.argv[1]]()
