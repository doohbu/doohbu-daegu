"""땅–윗선 높이가 두 자세 사이에서 얼마나 바뀌나 (같은 화소의 광선). v4_height.py <동> <자세1> <자세2> <땅 z> 이름:s:d:z …"""
from e1_ortho import *; k, a, b, zg = sys.argv[1:5]; zg = float(zg); A, Q = load_poses(a), load_poses(b); c, t, n = side(k, 'S'); H = []
def sh(p, s, d, z): X = np.array([*(c + t * s + n * d), z]); C = np.array(A[p][1:4]); v = ((X - C) @ RW(A[p]).T) @ RW(Q[p]); return float(C[2] + ((X - C)[:2] @ n) / (v[:2] @ n) * v[2] - z)
for q in sys.argv[5:]:
    nm, s, d, z = q.split(':'); s, d, z = map(float, (s, d, z)); r = [(dp, sh(p, s, d, z), sh(p, s, d, zg)) for sp, dp, p in choose(k, A, 'S', d, 'all', s, s) if abs(sp - s) < 22 and p in Q]; f = np.array([x for x in r if x[0] > 24]); g = np.array(r); H.append(np.median(f[:, 1]) - np.median(g[:, 2])); print(k, nm, '윗선 %+.2f (사진 폭 %.2f) 땅 %+.2f → 높이 %+.2f m' % (np.median(f[:, 1]), np.ptp(f[:, 1]), np.median(g[:, 2]), H[-1]))
