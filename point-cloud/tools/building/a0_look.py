from clib import *; import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
k = sys.argv[1]; c = V[k].mean(0); ids = [p for p in ROWS if min(np.linalg.norm(V[k] - pos(p), axis=1)) < 45]; print(k, '45 m 안 파노라마', len(ids), '확인 쪽', sum(map(held, ids)))
fig, ax = plt.subplots(1, 2, figsize=(24, 11)); q = np.array([pos(p) for p in ids])
for j, s in enumerate((1, -1)):
    A = ax[j]
    for p in ids[::4]:
        X, N = samples(p, .6)
        # 방향 부호 시험
        h, x, y, z = pose0(p); W = world(X, (h if s == 1 else -h, x, y, 0)); m = (np.abs(N[:, 2]) < .2) & (X[:, 2] > 8) & (X[:, 2] < 30) & (np.hypot(X[:, 0], X[:, 1]) < 55); A.scatter(W[m, 0], W[m, 1], s=.4)
    for r in V.values(): A.plot(*np.r_[r, r[:1]].T, 'k-', lw=.8)
    A.plot(*q.T, 'r.', ms=3); A.set_xlim(c[0] - 60, c[0] + 60); A.set_ylim(c[1] - 45, c[1] + 45); A.set_aspect('equal')
plt.tight_layout(); plt.savefig(B + 'figs/look.png', dpi=60)
