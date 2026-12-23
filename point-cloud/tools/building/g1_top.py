"""지붕 위 메시 점 (난간 위 1 m 넘는 것) 을 동 틀로. g1_top.py <동> <자세> <난간 z> <그림>"""
from flib import *; from concurrent.futures import ProcessPoolExecutor; import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
k, pp, zp, out = sys.argv[1:5]; zp = float(zp); P = load_poses(pp); c, u, w = frame(k); r = np.c_[(V[k] - c) @ u, (V[k] - c) @ w]; lo, hi = r.min(0) - 2, r.max(0) + 2
def one(p):
    v, f = mesh(p); q = P[p]; W = v @ RW(q) + np.array(q[1:4]); a, b, d = W[f[:, 0]], W[f[:, 1]], W[f[:, 2]]; g = (a + b + d) / 3; x = np.c_[(g[:, :2] - c) @ u, (g[:, :2] - c) @ w]; m = (g[:, 2] > zp - 12) & (x > lo - 3).all(1) & (x < hi + 3).all(1) & (np.linalg.norm(g[:, :2] - np.array(q[1:3]), axis=1) < 62)
    if m.sum() < 5: return np.zeros((0, 5))
    n = np.cross(b[m] - a[m], d[m] - a[m]); ar = np.linalg.norm(n, axis=1) / 2; n /= np.maximum(2 * ar[:, None], 1e-9); rng = np.random.default_rng(0); i = np.repeat(np.arange(m.sum()), np.ceil(ar / .06).astype(int).clip(1, 400)); s, t = rng.random((2, len(i))); h = s + t > 1; s[h], t[h] = 1 - s[h], 1 - t[h]; X = a[m][i] + (b - a)[m][i] * s[:, None] + (d - a)[m][i] * t[:, None]; return np.c_[(X[:, :2] - c) @ u, (X[:, :2] - c) @ w, X[:, 2], np.abs(n[i] @ np.r_[u, 0]), np.abs(n[i] @ np.r_[w, 0])]
if __name__ == '__main__':
    ids = [p for p in P if not held(p)]
    with ProcessPoolExecutor(NW) as ex: X = np.vstack(list(ex.map(one, ids, chunksize=4)))
    np.save(f'../work/top_{k}.npy', X.astype(np.float32)); fig, ax = plt.subplots(2, 1, figsize=(24, 12)); m = X[:, 2] > zp + 1.2; print('점', len(X), '난간 위', m.sum(), 'z 최고', X[:, 2].max().round(1)); ax[0].scatter(X[m, 0], X[m, 1], s=.6, c=X[m, 2], cmap='viridis'); ax[0].plot(*np.r_[r, r[:1]].T, 'r-', lw=.8); ax[0].set_aspect('equal'); ax[0].set_xticks(np.arange(-42, 43, 2)); ax[0].grid(alpha=.3); ax[1].scatter(X[:, 1], X[:, 2], s=.4, c=X[:, 0], cmap='turbo'); ax[1].set_xticks(np.arange(-14, 8)); ax[1].grid(alpha=.3); plt.tight_layout(); plt.savefig(out, dpi=55)
