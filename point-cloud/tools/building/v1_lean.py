"""세로 모서리의 기울기. measure(k, P, edges) → 줄마다 (사진, 모서리, tanθ, 거리, 전체 · 아래 · 위 기울기). v1_lean.py <동> <자세> → 확인 쪽 · 맞춤 쪽 표"""
from e1_ortho import *; BZ = [(z, z + 6) for z in range(8, 44, 6)]; ZC = np.mean(BZ, 1)
def one(a):
    p, q, c, t, n, s0, d = a; px = 60; S = np.arange(s0 - 1.1, s0 + 1.1, 1/px); o = []
    G = []
    for lo, hi in BZ:
        Z = np.arange(hi, lo, -1/12); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; I = cv2.GaussianBlur(rgb((p, q, W)).astype(np.float32), (0, 0), 1.6, sigmaY=.01); v = np.median(np.gradient(I, axis=1), 0); G.append(v)
    # 가운데 띠에서 시작해 위아래로 따라간다. 부호까지 같은 모서리만
    G = np.array(G); r = G[2:4].mean(0); g0 = np.linalg.norm(r, axis=1); g0[np.abs(S - s0) > .6] = 0; j0 = g0.argmax(); ref = r[j0] / (np.linalg.norm(r[j0]) + 1e-6); o = np.full(len(BZ), np.nan); F = G @ ref
    for rng in (range(2, len(BZ)), range(1, -1, -1)):
        x = S[j0] if rng.start == 2 else o[2]
        for i in rng:
            f = F[i].copy(); f[np.abs(S - x) > .3] = -1; j = f.argmax()
            if f[j] < .8 or j in (0, len(S) - 1): return None
            y0, y1, y2 = F[i][j-1:j+2]; x = float(S[j] + (.5 * (y0 - y2) / (y0 - 2*y1 + y2) if abs(y0 - 2*y1 + y2) > 1e-6 else 0) / px); o[i] = x
    f = np.polyfit(ZC, o, 1); return float(f[0]), float(np.polyfit(ZC[:3], o[:3], 1)[0]), float(np.polyfit(ZC[3:], o[3:], 1)[0]), float(np.std(o - np.polyval(f, ZC)))
def measure(k, P, E, ex):
    c, t, n = side(k, 'S'); J = [(p, i, (sp - s) / dp, dp, s, d) for i, (s, d, *_) in enumerate(E) for sp, dp, p in choose(k, P, 'S', d, 'all', s, s) if abs(sp - s) < 1.1 * dp and dp > 10]; R_ = list(ex.map(one, [(p, P[p], c, t, n, s, d) for p, i, _, _, s, d in J], chunksize=8)); return [(p, i, T, dp, *r) for (p, i, T, dp, *_), r in zip(J, R_) if r and r[3] < .08]
def solve(M, col=4, boot=300):
    """ds/dz = tanθ·L + r_p (강건). L (°), 95 % 구간, 사진 수, 줄 수"""
    ids = sorted({m[0] for m in M}); ids = [p for p in ids if sum(m[0] == p for m in M) >= 2]; M = [m for m in M if m[0] in ids]
    if len(ids) < 4: return np.nan, (np.nan, np.nan), len(ids), len(M)
    T = np.array([m[2] for m in M]); y = np.array([m[col] for m in M]); g = np.array([ids.index(m[0]) for m in M]); w = np.ones(len(M))
    def est(w, sel, gg):
        T_, y_, w_ = T[sel], y[sel], w[sel]; N = gg.max() + 1; sw = np.bincount(gg, w_, N) + 1e-9; Tm = np.bincount(gg, w_ * T_, N) / sw; ym = np.bincount(gg, w_ * y_, N) / sw; a, b = T_ - Tm[gg], y_ - ym[gg]; L = (w_ * a * b).sum() / ((w_ * a * a).sum() + 1e-12); return L, b - L * a
    al = np.arange(len(M))
    for _ in range(30): L, r = est(w, al, g); w = 1 / (1 + (r / .004) ** 2)
    rng = np.random.default_rng(0); b = []; by = [np.flatnonzero(g == i) for i in range(len(ids))]
    for _ in range(boot): q = rng.choice(len(ids), len(ids)); sel = np.concatenate([by[i] for i in q]); gg = np.concatenate([np.full(len(by[i]), j) for j, i in enumerate(q)]); b.append(est(w, sel, gg)[0])
    return math.degrees(L), tuple(np.degrees(np.percentile(b, [2.5, 97.5]))), len(ids), len(M)
def table(M, tag):
    f = lambda r: '%+.2f° (%+.2f…%+.2f) 사진 %d 줄 %d' % (r[0], *r[1], r[2], r[3]); med = np.median([m[3] for m in M]); o = {}
    for nm, X, c in (('전체', M, 4), ('아래 8–26', M, 5), ('위 26–44', M, 6), ('가까운', [m for m in M if m[3] < med], 4), ('먼', [m for m in M if m[3] >= med], 4)): r = solve(X, c); o[nm] = r; print(tag, nm, f(r), flush=True)
    return o
if __name__ == '__main__':
    k, pp = sys.argv[1:3]; E = json.load(open(f'../work/vedges_{k}.json')); P = load_poses(pp)
    with ProcessPoolExecutor(NW) as ex: M = measure(k, P, E, ex)
    table([m for m in M if m[1] % 2 == 0], f'{k} 맞춤 쪽'); table([m for m in M if m[1] % 2 == 1], f'{k} 확인 쪽')
