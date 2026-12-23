"""요철: 무리 0·1·2 와 전체(잰 쪽) 를 따로 훑어 깊이 능선 d(s) 를 잇는다 (비터비, 조각별 상수). d1_relief.py <동> <자세> <면> <기준 깊이> <출력> [z0 z1]"""
from c2_sweep import *
def ridge(Q, lam=.35, cap=6, stp=1):
    """Q (깊이, s) → 깊이 번호. 비용 = 1 − Q + λ·min(|Δ|, cap)"""
    q = np.nan_to_num(Q, nan=0.); q = np.clip(q, 0, .8); nd, ns = q.shape; i = np.arange(nd); tr = lam * np.minimum(np.abs(i[:, None] - i[None]), cap) / cap * 3; C = -q[:, 0].copy(); B_ = np.zeros((nd, ns), np.int16)
    for j in range(1, ns): T = C[None] + tr; B_[:, j] = T.argmin(1); C = T[i, B_[:, j]] - q[:, j]
    o = np.zeros(ns, int); o[-1] = C.argmin()
    for j in range(ns - 1, 0, -1): o[j - 1] = B_[o[j], j]
    return o
def sub(Q, o):
    n = len(Q); a = np.clip(o, 1, n - 2); j = np.arange(len(o)); l, c, h = Q[a - 1, j], Q[a, j], Q[a + 1, j]; den = l - 2 * c + h; return a + np.where(np.abs(den) > 1e-6, np.clip(.5 * (l - h) / np.where(np.abs(den) > 1e-6, den, 1), -.5, .5), 0)
if __name__ == '__main__':
    k, pp, f, d0, out = sys.argv[1:6]; d0 = float(d0); z = tuple(map(float, sys.argv[6:8])) or (8., 28.); P = load_poses(pp); c, t, n = side(k, f); r = V[k] - c; s0, s1 = (r @ t).min() - 1.2, (r @ t).max() + 1.2; ds = np.arange(-2.4, 2.41, .06); res = {}
    with ProcessPoolExecutor(NW) as ex:
        for g in ('0', '1', '2', 'fit'):
            S, Q, cn, ids = sweep(k, P, f, d0, g, s0, s1, ds, *z, win=.45, ex=ex, maxn=16); o = ridge(Q); j = np.arange(len(S)); res['Q' + g] = Q; res['d' + g] = d0 + ds[0] + sub(np.nan_to_num(Q), o) * .06; res['q' + g] = np.nan_to_num(Q)[o, j]; res['n' + g] = cn
    np.savez(out, S=S, ds=d0 + ds, **res); D = np.stack([res['d' + g] for g in '012']); q = np.stack([res['q' + g] for g in '012']); ok = (q > .25).all(0); sp = np.ptp(D, 0); print(k, f, '세 무리 모두 상관 0.25 넘는 길이 %.0f%%' % (100 * ok.mean()), ('그곳의 세 값 차 중앙 %.2f 90%% %.2f m' % (np.median(sp[ok]), np.percentile(sp[ok], 90)) if ok.any() else '세 무리가 겹치는 곳 없음'))
