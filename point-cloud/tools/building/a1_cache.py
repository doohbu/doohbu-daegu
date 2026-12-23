"""파노라마마다 벽 점(동 윤곽 4 m 안, 세로면) 과 땅 점(수평면, 반경 14 m). 삼각형을 먼저 거르고 뿌린다. 동까지 거리는 0.25 m 지도로 찾는다."""
from clib import *; from concurrent.futures import ProcessPoolExecutor; import cv2, time
KS = sorted(V); G0 = np.array([-200., -200.]); S = 1600   # 0.25 m 칸, ±200 m
def dmap():
    D = np.full((S, S), 99., np.float32); L = np.zeros((S, S), np.int8)
    for i, k in enumerate(KS):
        im = np.full((S, S), 255, np.uint8); cv2.polylines(im, [np.round((V[k] - G0) / .25).astype(np.int32)], True, 0, 1); d = cv2.distanceTransform(im, cv2.DIST_L2, 5) * .25; m = d < D; D[m] = d[m]; L[m] = i
    return D, L
DM, LM = dmap()
def look(w): i = np.clip(np.round((w - G0) / .25).astype(int), 0, S - 1); return DM[i[:, 1], i[:, 0]], LM[i[:, 1], i[:, 0]]
def spread(a, b, c, ar, step):
    rng = np.random.default_rng(0); q = ar / step ** 2; m = np.floor(q).astype(int) + (rng.random(len(ar)) < q % 1); i = np.repeat(np.arange(len(ar)), m); u, w = rng.random((2, len(i))); s = u + w > 1; u[s], w[s] = 1 - u[s], 1 - w[s]; return a[i] + (b - a)[i] * u[:, None] + (c - a)[i] * w[:, None], i
def one(p):
    v, f = mesh(p); a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; n = np.cross(b - a, c - a); ar = np.linalg.norm(n, axis=1) / 2; n /= np.maximum(2 * ar[:, None], 1e-9); g = (a + b + c) / 3; n *= np.sign(-(n * g).sum(1))[:, None]; r = np.hypot(g[:, 0], g[:, 1]); sz = np.sqrt(ar); q = pose0(p)
    k = (np.abs(n[:, 2]) < .5) & (r < 70) & (g[:, 2] > -5) & (g[:, 2] < 80) & (ar < 60); k[k] &= look(world(g[k], q)[:, :2])[0] < 4 + 2 * sz[k]; X, i = spread(a[k], b[k], c[k], ar[k], .3); N = n[k][i]; d, t = look(world(X, q)[:, :2]); m = d < 4; X, N, t = X[m], N[m], t[m]
    k = (n[:, 2] > .95) & (r < 14) & (g[:, 2] < -1) & (g[:, 2] > -5); Y, _ = spread(a[k], b[k], c[k], ar[k], .5); np.savez(WK + 'cache/' + p + '.npz', X=X.astype(np.float32), N=N.astype(np.float32), t=t, G=Y.astype(np.float32)); return len(X)
if __name__ == '__main__':
    os.makedirs(WK + 'cache', exist_ok=True); ids = [p for p in ROWS if not os.path.exists(WK + 'cache/' + p + '.npz')]; ids = ids[:int(sys.argv[1])] if len(sys.argv) > 1 else ids; t = time.time()
    with ProcessPoolExecutor(NW) as ex: n = list(ex.map(one, ids, chunksize=2))
    print(len(ids), '벽 점 중앙', int(np.median(n)), '%.0f초' % (time.time() - t), flush=True); len(sys.argv) > 1 or open(WK + 'cache.done', 'w').write('ok')
