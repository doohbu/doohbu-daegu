"""이음 확대: 앞으로 나온 판의 깊이에서, 왼쪽 · 가운데 · 오른쪽에서 본 사진. 100 px/m. k4_joint.py <출력> s:d …"""
from e1_ortho import *; P = load_poses('../work/pose_203.npz'); c, t, n = side('203', 'S'); px = 90; T = []
for a in sys.argv[2:]:
    sc, d = map(float, a.split(':')); C = sorted([q for q in choose('203', P, 'S', d, 'all', sc, sc) if abs(q[0] - sc) < 1.3 * q[1]], key=lambda q: (q[0] - sc) / q[1]); C = [C[i] for i in np.unique(np.linspace(0, len(C) - 1, 8).round().astype(int))]; r = []
    S = np.arange(sc - 1.1, sc + 1.1, 1 / px); Z = np.arange(21.4, 19.2, -1 / px); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]
    for sp, dp, p in C:
        m = rgb((p, P[p], W))
        for x in np.arange(math.ceil(S[0] * 5) / 5, S[-1], .2): X = int((x - S[0]) * px); big = abs(x * 2 - round(x * 2)) < 1e-6; cv2.line(m, (X, 0), (X, 14 if big else 6), (0, 0, 255), 1); big and cv2.putText(m, f'{x:.1f}', (X + 1, 24), 0, .33, (0, 0, 255))
        cv2.putText(m, f'{p[:4]} {(sp-sc)/dp:+.1f} d{dp:.0f}', (30, 192), 0, .4, (255, 0, 255), 1); r.append(cv2.copyMakeBorder(m, 0, 5, 0, 5, 0))
    r += [np.zeros_like(r[0])] * (8 - len(r)); T += [np.hstack(r[:4]), np.hstack(r[4:])]
cv2.imwrite(sys.argv[1], np.vstack(T))
