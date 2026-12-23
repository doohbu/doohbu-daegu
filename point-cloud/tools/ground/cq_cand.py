"""2단계: 땅 칸마다 보이는 카메라 후보 (가까운 순서 6곳) 를 뽑고, F1 가림 · F2 가림판 · F3 물체 둘레로 거른다.
사용: python -I cq_cand.py <자세> <판> <사진> <out> [--mask <cube_mask_ignore>] [--procs 5]
<out>/cand.npz: idx (칸), cam (n×6, −1 없음), dist, flag (1 F1 · 2 F2), rgb (n×6×3, 10 cm 칸 가운데 색), near (F3)."""
import ctypes, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cq import *
from multiprocessing import Pool
from scipy import ndimage
s = Site(*sys.argv[1:4]); out = sys.argv[4]; MK = arg('--mask', ''); os.makedirs(out, exist_ok=True); h = s.h; t0 = time.time(); K = 6; lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cq_kern.so')); v_ = lambda a: a.ctypes.data_as(ctypes.c_void_p)
GZ, TZ, G, st = h['ground_z'], h['top_z'], h['G'], h['state']; SEL = (st == 1) & np.isfinite(GZ); IDX = np.flatnonzero(SEL); INV = np.full(SEL.size, -1, np.int32); INV[IDX] = np.arange(len(IDX)); OBJ = (st == 2) & np.isfinite(GZ); COL = np.where(OBJ, np.where(np.nan_to_num(TZ, nan=1e9) - G < 2.5, TZ, GZ), -np.inf).astype(np.float32); COL = np.ascontiguousarray(COL); W = int(18 / s.H)
def one(i):
    import open3d as o3d
    c = int((s.C[i, 0] - s.x0) / s.H); r = int((s.y1 - s.C[i, 1]) / s.H); a = slice(max(0, r - W), min(s.NY, r + W)); b = slice(max(0, c - W), min(s.NX, c + W)); q = INV.reshape(SEL.shape)[a, b]; q = q[q >= 0]
    if not len(q): return i, q, None, None, None
    y, x = np.divmod(IDX[q], s.NX); X = np.stack([s.x0 + (x + .5) * s.H, s.y1 - (y + .5) * s.H, GZ.ravel()[IDX[q]]], 1); d = np.hypot(X[:, 0] - s.C[i, 0], X[:, 1] - s.C[i, 1]); k = (d < 18) & (d > 2.5); q, X, d = q[k], X[k], d[k]
    if not len(q): return i, q, None, None, None
    z = np.load(f'{s.panos}/{s.P[i]}/model.npz'); V = z['vertices'].astype(float); L = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1) @ s.R[i]; sc = o3d.t.geometry.RaycastingScene(nthreads=1); sc.add_triangles(o3d.core.Tensor(L.astype(np.float32)), o3d.core.Tensor(z['faces'].astype(np.uint32)))
    v = X - s.C[i]; l = np.linalg.norm(v, axis=1); t = sc.cast_rays(o3d.core.Tensor(np.c_[np.zeros_like(v), v / l[:, None]].astype(np.float32)), nthreads=1)['t_hit'].numpy(); k = t > l * .97 - .15; q, X, d = q[k], X[k], d[k]; bl = np.zeros(len(q), np.uint8); X4 = X.astype(np.float32).copy(order='C'); C = s.C[i].copy(); lib.blocked(v_(COL), s.NY, s.NX, ctypes.c_double(s.x0), ctypes.c_double(s.y1), ctypes.c_double(s.H), v_(C), v_(X4), ctypes.c_long(len(q)), v_(bl))
    f, u, w = s.proj(i, X); rgb = np.zeros((len(q), 3), np.uint8)
    for j in np.unique(f):
        m = f == j; im = np.asarray(s.img(i, j)); rgb[m] = im[w[m].astype(int), u[m].astype(int)]
        if MK and os.path.exists(p := f'{MK}/{FACES[j]}/{s.P[i]}.png'): M = np.asarray(Image.open(p).convert('L')); g = M[(w[m] * M.shape[0] / 2048).astype(int), (u[m] * M.shape[1] / 2048).astype(int)] > 127; bl[np.flatnonzero(m)[g]] |= 2
    return i, q, d.astype(np.float32), bl, rgb
if __name__ == '__main__':
    n = len(IDX); cam = np.full((n, K), -1, np.int16); dist = np.full((n, K), np.inf, np.float32); flag = np.zeros((n, K), np.uint8); rgb = np.zeros((n, K, 3), np.uint8); mk = np.array([bool(MK) and os.path.exists(f'{MK}/front/{p}.png') for p in s.P])
    with Pool(arg('--procs', 5)) as po:
        for i, q, d, bl, col in po.imap_unordered(one, range(len(s.P)), chunksize=4):
            if d is None: continue
            w = dist[q].argmax(1); m = d < dist[q, w]; q, w = q[m], w[m]; dist[q, w] = d[m]; cam[q, w] = i; flag[q, w] = bl[m]; rgb[q, w] = col[m]
    o = np.argsort(dist, 1); T = lambda a: np.take_along_axis(a, o if a.ndim == 2 else o[..., None], 1); near = (ndimage.distance_transform_edt(~OBJ) * s.H <= .2).ravel()[IDX]; np.savez(out + '/cand.npz', idx=IDX, cam=T(cam), dist=T(dist), flag=T(flag), rgb=T(rgb), near=near, masked_cams=mk)
    c, d, fl = T(cam), T(dist), T(flag); print(f'칸 {n:,} · 후보 중앙 {np.median((c >= 0).sum(1))} · 첫 후보 = 원래 이긴 카메라 {(c[:, 0] == h["win_g"].ravel()[IDX]).mean():.4f} · 첫 후보 F1 {(fl[:, 0] & 1).mean():.3f} F2 {(fl[:, 0] & 2 > 0).mean():.4f} · F3 {near.mean():.3f} · 가림판 있는 카메라 {mk.sum()} · {time.time() - t0:.0f}초')
