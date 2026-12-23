"""앞면 윤곽과 메시 벽 점의 깊이 (s 5 m 마다). y4_plan.py <동> <자세>"""
from flib import *; from c2_sweep import side
k, pp = sys.argv[1:3]; P = load_poses(pp); c, t, n = side(k, 'S'); r = V[k] - c; print(k, '윤곽 (s, d)', [(round(float(a @ t), 1), round(float(a @ n), 1)) for a in r])
X, N, I, ids = pts(k, P, 'fit'); m = (N[:, 1] < -.9) & (X[:, 2] > 10) & (X[:, 2] < 38)
for s in range(-50, 55, 5):
    q = m & (X[:, 0] >= s) & (X[:, 0] < s + 5); d = -X[q, 1]; print(s, q.sum(), np.percentile(d, [10, 50, 90]).round(2) if q.sum() > 50 else '-', '파노라마', len(np.unique(I[q])))
