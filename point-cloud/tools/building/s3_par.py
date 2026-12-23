"""난간 윗선 (하늘→흰 띠 기울기의 봉우리) 과 층 간격 · 층 줄 위상을 판 · 사진마다. 판의 깊이는 walls.json 그대로. s3_par.py <출력 그림>"""
from e1_ortho import *; P = load_poses('../work/pose_203.npz'); c, t, n = side('203', 'S'); W0 = json.load(open(B + 'work/walls.203only.json'))['towers']['203']['walls']; px = 40; R_ = []; T = []
for a in W0:
    if a['kind'] != 'panel' or a['face'] != 'S' or a.get('tower_front'): continue
    q0, q1 = [np.array(a['corners'][i][:2]) - c for i in (0, 1)]; s0, s1 = q0 @ t, q1 @ t; d0 = q0 @ n; mids = [(s0 + s1) / 2] if s1 - s0 < 8 else [s0 + .25 * (s1 - s0), s0 + .75 * (s1 - s0)]
    for sc in mids:
        hw = min(1.2, (s1 - s0) / 2 - .25); C = sorted([q for q in choose('203', P, 'S', d0, 'all', sc, sc) if abs(q[0] - sc) < .75 * q[1]], key=lambda q: q[1]); C = [C[i] for i in np.unique(np.linspace(0, len(C) - 1, 10).round().astype(int))]; row = []
        for sp, dp, p in C:
            S = np.arange(sc - hw, sc + hw, 1 / px); Z = np.arange(46, 8, -1 / px); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d0; W[..., 2] = Z[:, None]; im = rgb((p, P[p], W)); g = np.median(im.astype(float), 1); y = cv2.GaussianBlur((g[:, 2] - .8 * g[:, 0])[:, None], (0, 0), 2)[:, 0]; m = (Z > 42.6) & (Z < 45.2); e = np.gradient(y); i = np.flatnonzero(m)[e[m].argmax()]; L = np.gradient(cv2.GaussianBlur(g.mean(1)[:, None], (0, 0), 3)[:, 0]); k = (Z > 9) & (Z < 42.5); v = L[k] * np.hanning(k.sum()); ps = np.arange(2.55, 2.82, .002); A = np.abs(np.exp(-2j * np.pi * np.outer(1 / ps, Z[k])) @ v); pit = ps[A.argmax()]; R_.append((a['id'], round(float(sc), 1), p, float(dp), float(Z[i]), float(pit), bool(held(p)))); r = mark(im[:140], S, Z[:140], px, 1); cv2.line(r, (30, i), (r.shape[1] - 5, i), (0, 200, 0), 1); cv2.putText(r, f'{p[:4]} {dp:.0f} {Z[i]:.2f}', (2, 135), 0, .34, (255, 0, 255), 1); row.append(cv2.copyMakeBorder(cv2.copyMakeBorder(r, 0, 0, 0, max(0, 96 - r.shape[1]), 0), 0, 4, 0, 4, 0))
        T.append(np.hstack(row))
json.dump(R_, open('../work/par_203.json', 'w')); m = max(x.shape[1] for x in T); cv2.imwrite(sys.argv[1], np.vstack([cv2.copyMakeBorder(x, 0, 0, 0, m - x.shape[1], 0) for x in T]))
for key in dict.fromkeys((r[0], r[1]) for r in R_):
    q = [r for r in R_ if (r[0], r[1]) == key]; nr = [r[4] for r in q if r[3] < 22]; fr = [r[4] for r in q if r[3] >= 22]; f = lambda v: '%.2f [%.2f, %.2f] %d장' % (np.median(v), min(v), max(v), len(v)) if v else '-'; print(*key, '| 먼 사진', f(fr), '| 가까운', f(nr), '| 층 간격 중앙 %.3f 사분위 %.3f–%.3f' % (np.median([r[5] for r in q]), *np.percentile([r[5] for r in q], [25, 75])))
far = [r[5] for r in R_ if r[3] >= 22]; print('층 간격: 먼 사진 전체 %.3f (%d), 가까운 %.3f' % (np.median(far), len(far), np.median([r[5] for r in R_ if r[3] < 22])))
bp = {}; [bp.setdefault(r[2], []).append(r[5]) for r in R_ if r[3] >= 22]; v = np.array([np.median(x) for x in bp.values()]); print('사진마다 층 간격 중앙 %.3f 표준오차 %.3f (%d장)' % (np.median(v), 1.25 * v.std() / len(v) ** .5, len(v)))
