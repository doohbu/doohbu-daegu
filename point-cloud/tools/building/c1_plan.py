from flib import *; import cv2
k, pose, out = sys.argv[1:4]; P = load_poses(pose); X, N, I, ids = pts(k, P, 'fit'); c, u, w = frame(k); r = np.c_[(V[k] - c) @ u, (V[k] - c) @ w]; lo, hi = r.min(0) - 3, r.max(0) + 3; S = 24; T = []
print(k, '파노라마', len(ids), '점', len(X), '틀 폭', (r.max(0) - r.min(0)).round(1), 'z 분위', np.percentile(X[:, 2], [1, 50, 99]).round(1))
for z0, z1 in ((1, 5), (8, 28)):
    m = (X[:, 2] > z0) & (X[:, 2] < z1); H = np.histogram2d(X[m, 1], X[m, 0], bins=[np.arange(lo[1], hi[1], 1 / S), np.arange(lo[0], hi[0], 1 / S)])[0]; im = 255 - (255 * np.clip(H / np.percentile(H[H > 0], 90), 0, 1) ** .6).astype(np.uint8); im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR); q = np.round((r - lo) * S).astype(np.int32); cv2.polylines(im, [q], True, (0, 0, 255), 1); im = im[::-1].copy()
    for x in range(math.ceil(lo[0]), int(hi[0]) + 1): X_ = int((x - lo[0]) * S); cv2.line(im, (X_, 0), (X_, 6 if x % 5 else 14), (255, 0, 0), 1); x % 5 == 0 and cv2.putText(im, str(x), (X_ + 2, 24), 0, .4, (255, 0, 0))
    for y in range(math.ceil(lo[1]), int(hi[1]) + 1): Y = im.shape[0] - int((y - lo[1]) * S); cv2.line(im, (0, Y), (6, Y), (255, 0, 0), 1); cv2.putText(im, str(y), (8, Y + 4), 0, .35, (255, 0, 0))
    T.append(im)
h = np.hstack; W2 = T[0].shape[1] // 2; cv2.imwrite(out, np.vstack([T[1][:, :W2 + 40], T[1][:, W2 - 40:][:, :W2 + 40], T[0][:, :W2 + 40], T[0][:, W2 - 40:][:, :W2 + 40]]))
