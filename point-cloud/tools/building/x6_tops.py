"""윗선 자동 읽기: 하늘 (파랑 > 빨강 + 여유) 이 끝나는 높이, 가운데 1.6 m 열들의 중앙. x6_tops.py <동> <자세> 이름:s:d:z0:z1 …"""
from e1_ortho import *
k, pin = sys.argv[1:3]; P = load_poses(pin); c, t, n = side(k, 'S')
for a in sys.argv[3:]:
    nm, *q = a.split(':'); s, d, z0, z1 = map(float, q); S = np.arange(s - .8, s + .8, 1/30); Z = np.arange(z1, z0, -1/30); W_ = np.zeros((len(Z), len(S), 3)); W_[..., :2] = c + t * S[None, :, None] + n * d; W_[..., 2] = Z[:, None]; r = []
    for sp, dp, p in sorted([x for x in choose(k, P, 'S', d, 'all', s, s) if x[1] > 24 and abs(x[0] - s) < 22], key=lambda x: abs(x[0] - s))[:7]:
        I = cv2.GaussianBlur(rgb((p, P[p], W_)), (0, 0), 1).astype(float); f = I[..., 0] - I[..., 2]; sky = np.median(f[:8]); hs = []
        for j in range(f.shape[1]):
            lo = np.median(np.sort(f[:, j])[:20]); th = (sky + lo) / 2; b = np.flatnonzero(f[:, j] < th); len(b) and hs.append(Z[b[0]])
        r.append((p[:4] + ('h' if held(p) else ''), round(float(np.median(hs)), 2) if sky > 25 and hs else None))
    v = [x[1] for x in r if x[1] is not None]; v0 = [x[1] for x in r if x[1] is not None and x[0][:4] != '0exh']; print(nm, '중앙 %.2f 벌어짐 %.2f | 0exh 빼면 %.2f' % (np.median(v), np.ptp(v), np.ptp(v0)), r)
