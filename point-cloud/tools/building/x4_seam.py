"""45° 이음매 눈 확인. x4_seam.py <동> <자세> <출력> 앞글자:s:d …"""
from e1_ortho import *
k, pin, out = sys.argv[1:4]; P = load_poses(pin); c, t, n = side(k, 'S'); px = 40; r = []
for a in sys.argv[4:]:
    pre, sc, d = a.split(':'); sc, d = float(sc), float(d); p = [x for x in P if x.startswith(pre)][0]; S = np.arange(sc - 3.5, sc + 3.5, 1 / px); dist = (c + t * sc + n * d - np.array(P[p][1:3])) @ -n; Z = np.arange(44.5, 34.5, -1 / px); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; I = rgb((p, P[p], W)).copy()
    D = (W[:, len(S)//2] - np.array(P[p][1:4])) @ RW(P[p]).T; top = np.abs(D).argmax(1) == 2; i = int(np.flatnonzero(top).max()) if top.any() else 0; print(pre, '거리 %.1f 이음매 z %.2f' % (dist, Z[i])); cv2.line(I, (0, i), (18, i), (0, 0, 255), 2); cv2.line(I, (len(S) - 18, i), (len(S), i), (0, 0, 255), 2); cv2.putText(I, pre, (30, 390), 0, .8, (255, 0, 255), 2); r.append(cv2.copyMakeBorder(I, 0, 0, 0, 4, 0))
cv2.imwrite(out, np.hstack(r))
