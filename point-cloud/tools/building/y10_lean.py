"""공통 기울기: 세로 모서리의 밀림 ds/dz = tanθ·L + 사진별 좌우 기울기 r_p. L = 벽이 위로 갈수록 앞으로 나와 보이는 정도 (m/m). y10_lean.py <동> <자세> s:d …"""
from e1_ortho import *; BZ = [(z, z + 6) for z in range(8, 44, 6)]
def one(a):
    p, q, c, t, n, s0, d = a; px = 60; S = np.arange(s0 - 1.1, s0 + 1.1, 1/px); o = []; m = []
    for lo, hi in BZ:
        Z = np.arange(hi, lo, -1/15); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; I = cv2.GaussianBlur(rgb((p, q, W)).astype(np.float32), (0, 0), 1.6, sigmaY=.01); g = np.linalg.norm(np.median(np.gradient(I, axis=1), 0), axis=1); g[np.abs(S - (o[-1] if o else s0)) > .35] = 0; o.append(float(S[g.argmax()]))
    zc = np.mean(BZ, 1); f = np.polyfit(zc, o, 1); return float(f[0]), float(np.std(o - np.polyval(f, zc)))
if __name__ == '__main__':
    k, pp = sys.argv[1:3]; P = load_poses(pp); c, t, n = side(k, 'S'); J = []
    for a in sys.argv[3:]: s0, d = map(float, a.split(':')); J += [(p, (sp - s0) / dp, dp, s0, d) for sp, dp, p in choose(k, P, 'S', d, 'all', s0, s0) if abs(sp - s0) < 1.1 * dp and dp > 18]
    with ProcessPoolExecutor(NW) as ex: R_ = list(ex.map(one, [(p, P[p], c, t, n, s0, d) for p, _, _, s0, d in J], chunksize=4))
    g = [i for i, r in enumerate(R_) if r[1] < .06]; ids = sorted({J[i][0] for i in g}); ids = [p for p in ids if sum(J[i][0] == p for i in g) >= 2]; g = [i for i in g if J[i][0] in ids]; T = np.array([J[i][1] for i in g]); y = np.array([R_[i][0] for i in g]); A = np.zeros((len(g), 1 + len(ids))); A[:, 0] = T; A[np.arange(len(g)), [1 + ids.index(J[i][0]) for i in g]] = 1; w = np.ones(len(g))
    for _ in range(30): x = np.linalg.lstsq(A * w[:, None], y * w, rcond=None)[0]; w = 1 / np.sqrt(1 + ((y - A @ x) / .004) ** 2)
    rng = np.random.default_rng(0); b = []
    for _ in range(200):
        q = rng.choice(len(ids), len(ids)); h = np.concatenate([[i for i in range(len(g)) if J[g[i]][0] == ids[j]] for j in q]).astype(int); u = np.zeros((len(h), 1 + len(ids))); u[:] = A[h]; b.append(np.linalg.lstsq(u * w[h, None], y[h] * w[h], rcond=None)[0][0])
    dd = np.array([J[i][2] for i in g]); print(k, '모서리·사진', len(g), '사진', len(ids), '거리 중앙 %.0f' % np.median(dd), '| L = %.4f (%.2f°) 95%% %.2f–%.2f°' % (x[0], math.degrees(x[0]), *np.degrees(np.percentile(b, [2.5, 97.5]))), '| 좌우 기울기 중앙 %.2f° |최대| %.2f°' % (math.degrees(np.median(x[1:])), math.degrees(abs(x[1:]).max())), flush=True)
