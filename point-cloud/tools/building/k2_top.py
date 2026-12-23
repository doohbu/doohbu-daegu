"""탑 윗선을 사진 한 장씩: 탑 앞면 평면에 편 띠. k2_top.py <자세> <출력> s:d:z0:z1 …"""
from e1_ortho import *; P = load_poses(sys.argv[1]); c, t, n = side('203', 'S'); px = 30; T = []
for a in sys.argv[3:]:
    sc, d, z0, z1 = map(float, a.split(':')); S = np.arange(sc - 3, sc + 3, 1 / px); Z = np.arange(z1, z0, -1 / px); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; C = sorted([q for q in choose('203', P, 'S', d, 'all', sc, sc) if q[1] > 24 and abs(q[0] - sc) < 20], key=lambda q: abs(q[0] - sc))[:7]; r = []
    for sp, dp, p in C: r.append(mark(rgb((p, P[p], W)), S, Z, px, 1)); cv2.putText(r[-1], f'{p[:4]} s{sp:.0f} d{dp:.0f}' + ('h' if held(p) else ''), (50, len(Z) - 5), 0, .42, (255, 0, 255), 1)
    r += [np.zeros((len(Z), len(S), 3), np.uint8)] * (7 - len(r)); T.append(np.hstack([cv2.copyMakeBorder(x, 0, 4, 0, 4, 0) for x in r]))
m = max(t.shape[1] for t in T); cv2.imwrite(sys.argv[2], np.vstack([cv2.copyMakeBorder(t, 0, 0, 0, m - t.shape[1], 0) for t in T]))
