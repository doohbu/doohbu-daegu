"""탑 꼭대기의 좌우 끝: 하늘과의 경계, 사진마다. y8_twtop.py <동> <자세> 이름:s0:s1:d:z0:z1"""
from e1_ortho import *; k, pp = sys.argv[1:3]; P = load_poses(pp); c, t, n = side(k, 'S')
for a in sys.argv[3:]:
    nm, *q = a.split(':'); s0, s1, d, z0, z1 = map(float, q); m = (s0 + s1) / 2; S = np.arange(s0 - 1.5, s1 + 1.5, 1/30); Z = np.arange(z1, z0, -1/15); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]
    for sp, dp, p in sorted([x for x in choose(k, P, 'S', d, 'all', m, m) if x[1] > 20 and abs(x[0] - m) < 25]):
        I = cv2.GaussianBlur(rgb((p, P[p], W)), (0, 0), 1).astype(float); g = np.abs(np.gradient(np.median(I, 0), axis=0)).sum(1); L = S < m; j0 = np.where(L, g, 0).argmax(); j1 = np.where(~L, g, 0).argmax(); print(nm, p[:4], 's%.0f d%.0f' % (sp, dp), '왼 %.2f 오른 %.2f 너비 %.2f' % (S[j0], S[j1], S[j1] - S[j0]))
