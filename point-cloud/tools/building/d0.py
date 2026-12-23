"""앞 · 뒷면 기준 깊이 (메시 벽 점 중앙값). d0.py <동> <자세> → 'S 10.8 N 1.2'"""
from flib import *; k, pp = sys.argv[1:3]; X, N, I, ids = pts(k, load_poses(pp), 'fit'); o = []
for f, s in (('S', -1), ('N', 1)):
    m = (N[:, 1] * s > .9) & (X[:, 2] > 8) & (X[:, 2] < 30); o.append('%s %.1f' % (f, np.median(X[m, 1] * s)))
print(*o)
