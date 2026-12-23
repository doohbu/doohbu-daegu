"""보정으로 윗선 높이가 얼마나 움직이나 (같은 화소의 광선을 두 자세로). x5_shift.py <동> 이름:s:d:z …"""
from e1_ortho import *
k = sys.argv[1]; A = load_poses(f'../work/pose_{k}.npz'); Q = load_poses(f'../work/pose_{k}_t.npz'); c, t, n = side(k, 'S')
for a in sys.argv[2:]:
    nm, s, d, z = a.split(':'); s, d, z = map(float, (s, d, z)); X = np.array([*(c + t * s + n * d), z]); r = []
    for sp, dp, p in sorted([x for x in choose(k, A, 'S', d, 'all', s, s) if x[1] > 24 and abs(x[0] - s) < 22], key=lambda x: abs(x[0] - s))[:7]:
        C = np.array(A[p][1:4]); v = ((X - C) @ RW(A[p]).T) @ RW(Q[p]); lam = ((X - C)[:2] @ n) / (v[:2] @ n); r.append((p[:4], round(float(C[2] + lam * v[2] - z), 2)))
    print(nm, '중앙 %+.2f' % np.median([x[1] for x in r]), r)
