"""층 줄을 층마다. 등간격을 가정하지 않는다. w1_lines.py <동>: 발코니 판의 띠 (폭 2.4 m) 를 사진 한 장씩 펴고, 앞 표의 줄 ±0.75 m 에서 기준 무늬(낮은 층들의 평균 단면) 와 가장 잘 맞는 밀림을 찾는다"""
from e1_ortho import *; k = sys.argv[1]; P = load_poses(os.environ.get('PF') or f'../work/pose_{k}.npz'); c, t, n = side(k, 'S'); D = json.load(open(B + 'walls.json'))['towers'][k]; L = np.array(D.get('floor_lines_z_prev') or D['floor_lines_z']); L = L[L > 5]; px = 40; top = D['parapet_z']; R_ = []; par = []
for a in D['walls']:
    if a['kind'] != 'panel' or a['face'] != 'S' or a.get('tower_front') or a['width_m'] < 5: continue
    q0, q1 = [np.array(a['corners'][i][:2]) - c for i in (0, 1)]; s0, s1 = q0 @ t, q1 @ t; d0 = q0 @ n
    for sc in np.linspace(s0 + 2, s1 - 2, max(2, int((s1 - s0) / 5))):
        C = [q for q in choose(k, P, 'S', d0, 'all', sc, sc) if abs(q[0] - sc) < .7 * q[1]]; C = sorted(C, key=lambda q: q[1]); C = [C[i] for i in np.unique(np.linspace(0, len(C) - 1, 9).round().astype(int))]
        for sp, dp, p in C:
            S = np.arange(sc - 1.2, sc + 1.2, 1 / px); Z = np.arange(top + 2.2, 3, -1 / px); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d0; W[..., 2] = Z[:, None]; im = rgb((p, P[p], W)); g = np.median(im.astype(np.float32).mean(2), 1); g = np.gradient(cv2.GaussianBlur(g[:, None], (0, 0), 2)[:, 0]); h = int(1.1 * px); ix = lambda z: int(round((Z[0] - z) * px)); seg = lambda z, m: g[ix(z) - h - m: ix(z) + h + m + 1]; low = [z for z in L if 9 < z < 30]; ref = np.mean([seg(z, 0) / (np.linalg.norm(seg(z, 0)) + 1e-6) for z in low], 0); m = int(.75 * px); o = {}
            for _ in range(2):
                o = {}; al = []
                for z in L:
                    x = seg(z, m)
                    if len(x) != 2 * (h + m) + 1: continue
                    cc = np.array([np.dot(ref, x[i:i + 2 * h + 1]) / (np.linalg.norm(x[i:i + 2 * h + 1]) * np.linalg.norm(ref) + 1e-6) for i in range(2 * m + 1)]); i = cc.argmax(); o[z] = (-(i - m) / px, cc[i]); 9 < z < 30 and cc[i] > .5 and al.append(x[i:i + 2 * h + 1] / np.linalg.norm(x[i:i + 2 * h + 1]))
                if len(al) > 3: ref = np.mean(al, 0)
            y = cv2.GaussianBlur((im[:, :, 2].astype(np.float32) - .8 * im[:, :, 0]).mean(1)[:, None], (0, 0), 2)[:, 0]; e = np.gradient(y); mm = (Z > top - .9) & (Z < top + 1.9); par.append((float(sc), float(dp), float(Z[np.flatnonzero(mm)[e[mm].argmax()]])))
            z = np.array([q for q in o if o[q][1] > .5]); v = np.array([o[q][0] for q in z]); b = (z > 8) & (z < 36)
            if b.sum() < 6: continue
            f = np.polyfit(z[b], v[b], 1); [R_.append((round(float(q), 2), float(w - np.polyval(f, q)), float(w), float(dp), p)) for q, w in zip(z, v)]
A = np.array([r[:4] for r in R_]); out = []
for z in sorted(set(A[:, 0])):
    m = A[:, 0] == z; nr, fr = m & (A[:, 3] < 22), m & (A[:, 3] >= 22); f = lambda q, j: '%+.2f' % np.median(A[q, j]) if q.sum() > 4 else '  — '; out.append((z, float(np.median(A[m, 2])), int(m.sum()))); print('%.2f n%d 밀림 %+.2f | 낮은 층 직선에서 벗어남: 모두 %s 가까운 %s 먼 %s (사분위 %s)' % (z, m.sum(), np.median(A[m, 2]), f(m, 1), f(nr, 1), f(fr, 1), np.percentile(A[m, 1], [25, 75]).round(2).tolist()))
par = np.array(par); print('윗선(자동) 먼 %.2f 가까운 %.2f' % (np.median(par[par[:, 1] >= 22, 2]), np.median(par[par[:, 1] < 22, 2]) if (par[:, 1] < 22).any() else np.nan), '· 사진·자리', len(par)); json.dump(out, open(f'../work/lines_{k}.json', 'w'))
