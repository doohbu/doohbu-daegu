"""자세 맞춤 (방위 · 동 · 북 · 카메라 높이). b1_pose.py <시험 동> <출력> [처음 자세]
모델 = 잰 쪽 파노라마의 벽 점 (0.25 m 칸 평균, 법선). 파노라마마다 점–면 ICP. 확인 쪽은 시험 동의 점을 쓰지 않는다. 높이는 겹치는 땅 칸이 같아지게."""
from clib import *; from scipy.spatial import cKDTree; from concurrent.futures import ProcessPoolExecutor; import time
K = sys.argv[1]; KS = sorted(V); T = KS.index(K); c = V[K].mean(0); ids = [p for p in ROWS if min(np.linalg.norm(V[K] - pos(p), axis=1)) < 62]
def load(p): z = np.load(WK + 'cache/' + p + '.npz'); X, N, t = z['X'], z['N'], z['t']; m = (np.abs(N[:, 2]) < .2) & (X[:, 2] > 5) & (X[:, 2] < 34); i = np.flatnonzero(m); r = np.random.default_rng(0); i = r.permutation(i)[:14000]; return p, X[i].astype(float), N[i].astype(float), t[i], z['G'].astype(float)
def model(D, P):
    W = np.vstack([world(D[p][0], (*P[p][:3], 0))[:, :2] for p in D]); N = np.vstack([D[p][1] @ Rz(P[p][0]).T for p in D])[:, :2]; N /= np.linalg.norm(N, axis=1, keepdims=True); t = np.concatenate([D[p][2] for p in D]); a = np.round(np.degrees(np.arctan2(N[:, 1], N[:, 0])) / 45).astype(int) % 8; key = np.c_[np.floor(W / .25).astype(int), a]; u, inv, cn = np.unique(key, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel(); f = lambda q: np.stack([np.bincount(inv, q[:, j]) for j in (0, 1)], 1) / cn[:, None]; nn = f(N); l = np.linalg.norm(nn, axis=1); k = (cn > 25) & (l > .9); return f(W)[k], (nn / np.maximum(l, 1e-9)[:, None])[k], (np.bincount(inv, t) / cn)[k]
def icp(a):
    p, X, N, q, tree, MX, MN, rad = a; q = np.array(q, float)
    for it in range(12):
        W = world(X, (*q[:3], 0))[:, :2]; n = (N @ Rz(q[0]).T)[:, :2]; d, j = tree.query(W, distance_upper_bound=rad); k = np.isfinite(d); k[k] &= (n[k] * MN[j[k]]).sum(1) > .85
        if k.sum() < 200: return p, tuple(q), 0, 9.
        e = ((W[k] - MX[j[k]]) * MN[j[k]]).sum(1); r = W[k] - q[1:3]; m = MN[j[k]]; J = np.c_[(m[:, 0] * r[:, 1] - m[:, 1] * r[:, 0]) / 30, m]; w = 1 / (1 + (e / .15) ** 2) ** 2; A = (J * w[:, None]).T @ J + np.diag([1e-3, 1e-3, 1e-3]) * len(e); s = np.linalg.solve(A, -(J * w[:, None]).T @ e); q[0] += math.degrees(s[0] / 30); q[1:3] += s[1:]
        if np.abs(s).max() < 5e-4: break
    return p, tuple(q), int(k.sum()), float(np.median(np.abs(e)))
if __name__ == '__main__':
    t0 = time.time()
    with ProcessPoolExecutor(NW) as ex:
        D = {p: (X, N, t, G) for p, X, N, t, G in ex.map(load, ids, chunksize=4)}; P = load_poses(sys.argv[3]) if len(sys.argv) > 3 else {p: pose0(p) for p in ids}; tr = [p for p in ids if not held(p)]; te = [p for p in ids if held(p)]; print('잰 쪽', len(tr), '확인 쪽', len(te), '%.0f초' % (time.time() - t0), flush=True); S0 = dict(P)
        for it, rad in enumerate((1.5, .8, .5, .5)):
            MX, MN, Mt = model({p: D[p] for p in tr}, P); tree = cKDTree(MX); R_ = list(ex.map(icp, [(p, D[p][0], D[p][1], P[p], tree, MX, MN, rad) for p in tr], chunksize=4)); P.update({p: q for p, q, n, e in R_}); print(it, '모델', len(MX), '잔차 중앙 %.3f' % np.median([r[3] for r in R_]), '%.0f초' % (time.time() - t0), flush=True)
        MX, MN, Mt = model({p: D[p] for p in tr}, P); o = Mt != T; tree = cKDTree(MX[o]); R_ = list(ex.map(icp, [(p, D[p][0][D[p][2] != T], D[p][1][D[p][2] != T], P[p], tree, MX[o], MN[o], 1.) for p in te], chunksize=4)); bad = [p for p, q, n, e in R_ if n < 1500]; P.update({p: q for p, q, n, e in R_ if n >= 1500}); print('확인 쪽: 다른 동 점으로 맞춤', len(te) - len(bad), '점 모자라 뺌', len(bad), '잔차 중앙 %.3f' % np.median([r[3] for r in R_ if r[2] >= 1500]))
    P = {p: P[p] for p in ids if p not in bad}; d = np.array([[P[p][0] - S0[p][0], *(np.array(P[p][1:3]) - S0[p][1:3])] for p in P]); print('색인에서 움직인 양: 방위 중앙 |%.2f|° 자리 중앙 %.2f 최대 %.2f m · 평균 이동' % (np.median(abs(d[:, 0])), np.median(np.hypot(d[:, 1], d[:, 2])), np.hypot(d[:, 1], d[:, 2]).max()), d[:, 1:].mean(0).round(2))
    # 카메라 높이: 땅 칸 1 m 의 중앙값 z 가 같아지게 (모든 파노라마)
    C = {}
    for a, p in enumerate(P):
        G = world(D[p][3], (*P[p][:3], 0)); u, inv = np.unique(np.floor(G[:, :2]).astype(int), axis=0, return_inverse=True); inv = inv.ravel()
        for b, q in enumerate(u): 
            z = G[inv == b, 2]
            if len(z) > 3: C.setdefault(tuple(q), []).append((a, np.median(z)))
    rows, y = [], []; n = len(P); nc = 0
    for cell, L in C.items():
        if len(L) > 1:
            for a, z in L: rows.append((a, n + nc)); y.append(z)
            nc += 1
    from scipy.sparse import coo_matrix, vstack, identity, hstack; from scipy.sparse.linalg import lsqr
    r = np.array(rows); y = np.array(y); M = coo_matrix((np.r_[np.ones(len(r)), -np.ones(len(r))], (np.r_[np.arange(len(r)), np.arange(len(r))], np.r_[r[:, 0], r[:, 1]])), shape=(len(r), n + nc)).tocsr(); w = np.ones(len(y))
    for _ in range(8): s = lsqr(M.multiply(w[:, None]).tocsr(), -y * w, damp=1e-3)[0]; e = M @ s + y; w = 1 / np.sqrt(1 + (e / .1) ** 2)
    zc = s[:n] - np.median(s[:n]); print('카메라 높이 폭 %.2f m, 땅 칸 잔차 중앙 %.3f m' % (np.ptp(zc), np.median(abs(e)))); P = {p: (*P[p][:3], float(z)) for p, z in zip(P, zc)}; save_poses(sys.argv[2], P); print('%.0f초' % (time.time() - t0))
