"""세로 모서리를 높이 구간마다 따라간다 (사진의 좌우 기울기 확인). y9_track.py <동> <자세> <면 깊이 d> <s> <그림: 0|파일> 앞글자…"""
from e1_ortho import *; k, pp, d, s0, fig = sys.argv[1:6]; d, s0 = float(d), float(s0); P = load_poses(pp); c, t, n = side(k, 'S'); px = 60; S = np.arange(s0 - 1.2, s0 + 1.2, 1/px); T = []
B_ = [(z, z + 6) for z in range(8, 60, 6)]
for pre in sys.argv[6:]:
    p = [x for x in P if x.startswith(pre)]
    if not p: continue
    p = p[0]; o = []; x = (np.array(P[p][1:3]) - c)
    for a, b in B_:
        Z = np.arange(b, a, -1/20); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; I = cv2.GaussianBlur(rgb((p, P[p], W)).astype(np.float32), (0, 0), 1.6, sigmaY=.01); g = np.linalg.norm(np.median(np.gradient(I, axis=1), 0), axis=1); g[np.abs(S - (o[-1] if o else s0)) > .45] = 0; o.append(float(S[g.argmax()]))
    print(p[:4], 's%.0f d%.0f' % (x @ t, x @ n - d), ' '.join('%.2f' % v for v in o), '| 기울기 z8–44 %.2f°' % math.degrees(math.atan(np.polyfit([sum(b)/2 for b in B_[:6]], o[:6], 1)[0])), flush=True)
    if fig != '0':
        S2 = np.arange(s0 - 1.3, s0 + 1.3, 1/80); Z = np.arange(22, 19.5, -1/80); W = np.zeros((len(Z), len(S2), 3)); W[..., :2] = c + t * S2[None, :, None] + n * d; W[..., 2] = Z[:, None]; m = mark(rgb((p, P[p], W)), S2, Z, 80, 1)
        for q in np.arange(math.ceil(S2[0] * 5) / 5, S2[-1], .2): X = int((q - S2[0]) * 80); cv2.line(m, (X, 0), (X, 7), (0, 0, 255), 1)
        cv2.putText(m, pre, (60, 190), 0, .5, (255, 0, 255), 1); T.append(cv2.copyMakeBorder(m, 0, 4, 0, 4, 0))
if T: T += [T[0] * 0] * (-len(T) % 6); cv2.imwrite(fig, np.vstack([np.hstack(T[i:i+6]) for i in range(0, len(T), 6)]))
