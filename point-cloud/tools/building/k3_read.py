"""읽기 그림. k3_read.py <동> <출력> <면> 종류:s:d[:z0:z1] … 종류 = c(끝 모서리, z 18–22) | t(윗선, z0–z1). 가까운 정면 7장, 30 px/m, 가로 6 m"""
from e1_ortho import *; k, out, f = sys.argv[1:4]; P = load_poses(os.environ.get('PF') or f'../work/pose_{k}.npz'); c, t, n = side(k, f); px = 30; T = []
for a in sys.argv[4:]:
    q = a.split(':'); sc, d = float(q[1]), float(q[2]); z0, z1 = (18, 21.5) if q[0] == 'c' else (float(q[3]), float(q[4])); S = np.arange(sc - 3, sc + 3, 1 / px); Z = np.arange(z1, z0, -1 / px); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; lo = 24 if q[0] == 't' else 10; C = sorted([x for x in choose(k, P, f, d, 'all', sc, sc) if x[1] > lo and abs(x[0] - sc) < (22 if q[0] == 't' else 30)], key=lambda x: abs(x[0] - sc))[:7]; r = []
    for sp, dp, p in C: r.append(mark(rgb((p, P[p], W)), S, Z, px, 1)); cv2.putText(r[-1], f'{p[:4]} s{sp:.0f} d{dp:.0f}' + ('h' if held(p) else ''), (50, len(Z) - 5), 0, .42, (255, 0, 255), 1)
    r += [np.zeros((len(Z), len(S), 3), np.uint8)] * (7 - len(r)); T.append(np.hstack([cv2.copyMakeBorder(x[:, :180], 0, 4, 0, 4, 0) for x in r]))
m = max(t.shape[1] for t in T); cv2.imwrite(out, np.vstack([cv2.copyMakeBorder(t, 0, 0, 0, m - t.shape[1], 0) for t in T]))
