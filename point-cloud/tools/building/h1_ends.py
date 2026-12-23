"""양 끝 벽: 잰 쪽 메시 점의 평면 (강건). + 벽 앞 땅 z"""
from flib import *; k, pp = sys.argv[1:3]; P = load_poses(pp); X, N, I, ids = pts(k, P, 'fit'); c, u, w = frame(k); r = np.c_[(V[k] - c) @ u, (V[k] - c) @ w]; out = {}
for f, a, s in (('E', 0, 1), ('W', 0, -1)):
    e = s * (r[:, a] * s).max(); m = (N[:, a] * s > .93) & (np.abs(X[:, 0] - e) < 1.8) & (X[:, 2] > 6) & (X[:, 2] < 42); x, y, z = X[m].T; A = np.c_[np.ones(m.sum()), y - y.mean()]; v = np.ones(m.sum())
    for _ in range(30): p = np.linalg.lstsq(A * v[:, None], x * v, rcond=None)[0]; q = x - A @ p; v = 1 / (1 + (q / .15) ** 2)
    g = [np.median(x[I[m] == i] - (A @ p - p[0])[I[m] == i]) for i in np.unique(I[m]) if (I[m] == i).sum() > 300]; out[f] = dict(u=float(p[0]), slope=float(p[1]), w0=float(y.mean()), w=np.percentile(y, [1, 99]).tolist(), n=len(g), spread=float(np.subtract(*np.percentile(g, [90, 10])))); print(f, '윤곽 %.2f 잰 값 %.2f 기울기 %.3f° w 범위' % (e, p[0], math.degrees(math.atan(p[1]))), np.round(out[f]['w'], 2), '파노라마', len(g), '폭 80%% %.2f' % out[f]['spread'])
G = []
for p, q in P.items():
    g = world(np.load(WK + 'cache/' + p + '.npz')['G'].astype(float), q); x = np.c_[(g[:, :2] - c) @ u, (g[:, :2] - c) @ w]; m = (x[:, 0] > r[:, 0].min() - 9) & (x[:, 0] < r[:, 0].max() + 9) & (x[:, 1] > r[:, 1].min() - 9) & (x[:, 1] < r[:, 1].max() + 9); G.append(np.c_[x[m], g[m, 2]])
G = np.vstack(G)
for f, m in dict(S=G[:, 1] < r[:, 1].min() - 1.5, N=G[:, 1] > r[:, 1].max() + .5, E=G[:, 0] > r[:, 0].max() + .5, W=G[:, 0] < r[:, 0].min() - .5).items():
    if m.sum() > 20: out['ground_' + f] = float(np.median(G[m, 2])); print('땅', f, '중앙 %.2f 10–90%% %s' % (out['ground_' + f], np.percentile(G[m, 2], [10, 90]).round(2)), m.sum())
json.dump(out, open(f'../work/ends_{k}.json', 'w'))
