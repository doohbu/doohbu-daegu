"""walls.json 으로 H1 · H3 최종. q1_final.py <동> <자세>"""
from j1_h3 import *; from flib import pts
if __name__ == '__main__':
    k, pp = sys.argv[1:3]; P = load_poses(pp); W = json.load(open(B + 'walls.json'))['towers'][k]['walls']; X, N, I, ids = pts(k, P, 'held'); c, u, w = frame(k); al = []; allv = []
    n3 = lambda a: np.array([np.dot(a['normal'][:2], u), np.dot(a['normal'][:2], w)])
    for f in 'SNEW':
        e = np.full(len(X), np.nan)
        for a in W:
            if a['face'] != f or a['kind'] not in ('panel', 'end'): continue
            n = n3(a); p = np.array([[np.dot(np.array(q[:2]) - c, u), np.dot(np.array(q[:2]) - c, w)] for q in a['corners'][:2]]); t = (p[1] - p[0]) / a['width_m']; q = X[:, :2] - p[0]; s = q @ t; m = (N @ n > .9) & (s > 0) & (s < a['width_m']) & (X[:, 2] > 6) & (X[:, 2] < 42); e[m] = (q @ n)[m]
        g = np.isfinite(e) & (np.abs(e) < 1.5); al.append(abs(e[g])); print('H1', f, '점', g.sum(), '중앙 %.2f 90%% %.2f' % tuple(np.percentile(al[-1], [50, 90])))
    print('H1 전체 중앙 %.3f 90%% %.3f' % tuple(np.percentile(np.concatenate(al), [50, 90])))
    with ProcessPoolExecutor(NW) as ex:
        for f in 'SN':
            cc, t, n = side(k, f); A = sorted([(float((np.array(a['corners'][0][:2]) - cc) @ t), float((np.array(a['corners'][1][:2]) - cc) @ t), float((np.array(a['corners'][0][:2]) - cc) @ n), a['status']) for a in W if a['kind'] == 'panel' and a['face'] == f]); S0 = np.arange(A[0][0], A[-1][1], .05); dep = np.array([next((q[2] for q in A if q[0] - 1e-6 <= s <= q[1] + 1e-6), A[-1][2]) for s in S0]); ref, S, Z, C = build(k, P, f, S0, dep, 3, 42, ex, 'fit', 14); H = [h for h in choose(k, P, f, np.median(dep), 'held', S[0], S[-1]) if h[1] > 10]; H = [H[i] for i in np.unique(np.linspace(0, len(H) - 1, 14).round().astype(int))]; d = np.interp(S, S0, dep); Wd = np.zeros((len(Z), len(S), 3)); Wd[..., :2] = cc + t * S[None, :, None] + n * d[None, :, None]; Wd[..., 2] = Z[:, None]; im = list(ex.map(rgb, [(p, P[p], Wd) for _, _, p in H])); g = lambda x: cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype(np.float32); R0 = g(ref); m = 24; hw, hh = 48, 84; res = {'measured': [], 'uncertain': []}; tot = {'measured': 0, 'uncertain': 0}; per = {}
            for (sp, dp, p), x in zip(H, im):
                G = g(x)
                for a, b in zip(A[:-1], A[1:]):
                    s = a[1]; st = 'measured' if a[3] == b[3] == 'measured' else 'uncertain'
                    if abs(s - sp) > 1.2 * dp: continue
                    j = int((s - S[0]) * PX)
                    for zc in (12, 20, 28, 36):
                        i = int((Z[0] - zc) * PX); q0, q1 = R0[i-hh:i+hh, j-hw:j+hw], G[i-hh:i+hh, j-hw:j+hw]
                        if q0.shape != (2*hh, 2*hw) or q1.shape != q0.shape: continue
                        tot[st] += 1; dx, dz, q, ok = off(q0, q1, m)
                        if ok and q > .45: res[st].append((dx, dz)); per.setdefault(p[:6], []).append((dx, dz))
            for st in res:
                v = np.array(res[st]); len(v) and print('H3', f, st, '모서리 창 %d / %d 씀' % (len(v), tot[st]), '가로 %.2f 세로 %.2f 합 중앙 %.2f 90%% %.2f m' % (*np.median(abs(v), 0), np.median(np.hypot(*v.T)), np.percentile(np.hypot(*v.T), 90)))
            print('   사진마다', f, ' '.join('%s %.2f(%d)' % (p, np.median(np.hypot(*np.array(q).T)), len(q)) for p, q in per.items())); zz = np.array([x for p, q in per.items() if not p.startswith('0exh') for x in q]); print('   진단: 0exh 뺀 중앙 %.3f' % np.median(np.hypot(*zz.T)))
            v = np.array(sum(res.values(), [])); allv.append(v); print('H3', f, '전체 합 중앙 %.2f · 파노라마 %d장' % (np.median(np.hypot(*v.T)), len(per)))
