"""외벽 사진 입히기 공용. 자세 npz (pids · R 세계→파노라마 · C) · 사진 폴더 · 윤곽 json 의 rings 만 읽는다 (공식 높이 항목은 읽지 않는다)."""
import os, sys, json
import numpy as np, cv2
from PIL import Image
sys.path.insert(0, os.path.expanduser('~/lightlab/runs/streetview-recon/tools')); import cube
FACES = cube.FACES; FR = np.stack([cube.face_R(f, 0.) for f in FACES]); B = '/mnt/hdd/recon/site2/'
arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
class Cams:
    def __init__(s, pose, panos=B + 'panos'):
        z = np.load(pose); k = [i for i in range(len(z['pids'])) if 'status' not in z.files or z['status'][i] != 'no_frame']; s.P = [str(z['pids'][i]) for i in k]; s.R = z['R'][k].astype(float); s.C = z['C'][k].astype(float); s.panos = panos; s._c = {}
    def face(s, i, f):
        if (i, f) not in s._c:
            if len(s._c) > 60: s._c.pop(next(iter(s._c)))
            s._c[i, f] = cv2.imread(f'{s.panos}/{s.P[i]}/{FACES[f]}.jpg')
        return s._c[i, f]
    def warp(s, i, X, interp=cv2.INTER_LINEAR, R=None, C=None):
        """X (H,W,3) 세계 점 → 색 (H,W,3 BGR) · 볼 수 있음. 면마다 cv2.remap (바깥 겹침 없이)."""
        R = s.R[i] if R is None else R; C = s.C[i] if C is None else C; v = ((X - C) @ R.T).astype(np.float32); H, W = v.shape[:2]; o = np.zeros((H, W, 3), np.uint8); done = np.zeros((H, W), bool)
        for f in range(6):
            q = v @ FR[f].T.astype(np.float32); z = q[..., 2]; m = ~done & (z > 1e-3) & (np.abs(q[..., 0]) <= z * 1.00001) & (np.abs(q[..., 1]) <= z * 1.00001)
            if not m.any(): continue
            im = s.face(i, f); w = im.shape[0]; zz = np.where(z > 1e-3, z, 1); mx = ((q[..., 0] / zz + 1) / 2 * w - .5).astype(np.float32); my = ((q[..., 1] / zz + 1) / 2 * w - .5).astype(np.float32); t = cv2.remap(im, mx, my, interp, borderMode=cv2.BORDER_REPLICATE); o[m] = t[m]; done |= m
        return o, done
    def front(s, i, X, n, h, scale=None):
        """섞은 깊이 (있을 때만) 로 벽 점마다 '벽보다 얼마나 앞에 무엇이 있나' (m) 와 하늘. 사진마다 축척은 높이 15 m 위 벽에서 맞춘다."""
        d = f'{B}depth/faces/{s.P[i]}'
        if not os.path.isdir(d): return None
        v = (X - s.C[i]) @ s.R[i].T; sh = v.shape[:2]; r = np.full(sh, np.nan, np.float32); sk = np.zeros(sh, bool); done = np.zeros(sh, bool)
        for f in range(6):
            q = v @ FR[f].T; z = q[..., 2]; m = ~done & (z > 1e-3) & (np.abs(q[..., 0]) <= z) & (np.abs(q[..., 1]) <= z)
            if not m.any(): continue
            D = np.load(f'{d}/depth_{FACES[f]}.npy', mmap_mode='r'); M = cv2.imread(f'{d}/mask_{FACES[f]}.png', 0); a = np.clip(((q[..., 0][m] / z[m] + 1) * 1024).astype(int), 0, 2047); b = np.clip(((q[..., 1][m] / z[m] + 1) * 1024).astype(int), 0, 2047); r[m] = D[b, a] / z[m]; sk[m] = np.isin(M[b, a], (1, 4)); done |= m
        g = np.isfinite(r) & (h > 15) & (h < 42) & (r > .5) & (r < 1.6); sc = np.median(r[g]) if g.sum() > 50 else 1.; Dp = abs((s.C[i][:2] - X.reshape(-1, 3)[0, :2]) @ n); return Dp * (1 - r / sc), sk, float(sc)
class Wall:
    """a: 바닥 왼쪽 끝 (밖에서 볼 때), u: 오른쪽 방향, n: 바깥 법선, L 길이, off 평면 밀림, z0 땅 높이."""
    def __init__(s, a, b, n, off, z0, h0, h1): s.a = np.array(a, float); d = np.array(b, float) - s.a; s.L = float(np.linalg.norm(d)); s.u = d / s.L; s.n = np.array(n, float); s.off = off; s.z0 = z0; s.h0, s.h1 = h0, h1; s.tab = None   # tab: 접힌 벽 [(x0, x1, 깊이, 꼭대기)]
    def offat(s, x, d=0.):
        if s.tab is None: return np.full(np.shape(x), s.off + d)
        t = s.tab; return t[np.clip(np.searchsorted(t[:, 1], np.asarray(x), side='right'), 0, len(t) - 1), 2] + d
    def capat(s, x):
        t = s.tab; return t[np.clip(np.searchsorted(t[:, 1], np.asarray(x), side='right'), 0, len(t) - 1), 3]
    def grid(s, res, x0=0., x1=None, off=None):
        x1 = s.L if x1 is None else x1; W, H = int(round((x1 - x0) / res)), int(round((s.h1 - s.h0) / res)); x = x0 + (np.arange(W) + .5) * res; h = s.h1 - (np.arange(H) + .5) * res; X = np.empty((H, W, 3)); of = s.offat(x) if off is None else np.full(len(x), off); X[..., 0] = s.a[0] + s.n[0] * of + x * s.u[0]; X[..., 1] = s.a[1] + s.n[1] * of + x * s.u[1]; X[..., 2] = s.z0 + h[:, None]; return X, x, h
def edges(t, minlen=5.):
    r = np.array(json.load(open(B + 'outlines.json'))['towers'][t]['rings'][0]); sg = np.sign(np.dot(r[:-1, 0], r[1:, 1]) - np.dot(r[1:, 0], r[:-1, 1])); E = []
    for a, b in zip(r[:-1], r[1:]):
        L = np.linalg.norm(b - a); u = (b - a) / L; n = sg * np.array([u[1], -u[0]])
        if L >= minlen: E.append((b, a, n, L) if np.cross(np.r_[n, 0], np.r_[0, 0, 1])[:2] @ u > 0 else (a, b, n, L))   # 밖에서 보아 왼쪽 → 오른쪽
    return sorted(E, key=lambda e: -e[3])
