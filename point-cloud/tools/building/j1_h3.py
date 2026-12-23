"""H3: 형상 위에 편 잰 쪽 사진(가운데값) ↔ 확인 쪽 사진 한 장씩. 판 경계(모서리) 둘레 창 2.4 × 6 m 에서 어긋남 (가로, 세로) m. 찾는 범위 ±1.2 m. 모서리가 없는 창(판 가운데) 과 따로."""
from e1_ortho import *
def off(a, b, m):
    a, b = [cv2.GaussianBlur(x, (0, 0), 1.) for x in (a, b)]; r = cv2.matchTemplate(a, b[m:-m, m:-m], cv2.TM_CCOEFF_NORMED); i, j = np.unravel_index(r.argmax(), r.shape); return (j - m) / PX, -(i - m) / PX, float(r[i, j]), 0 < i < 2 * m and 0 < j < 2 * m
if __name__ == '__main__':
    k, pp, f = sys.argv[1:4]; P = load_poses(pp); r = np.load(f'../work/rl_{k}_{f}.npz'); A = json.load(open(f'../work/panels_{k}_{f}.json')); S0 = r['S']; dep = r['dfit'].copy()
    for q in A:
        if q['known']: dep[(S0 >= q['s0'] - .03) & (S0 <= q['s1'] + .03)] = q['d']
    z0, z1 = 3, 42; c, t, n = side(k, f); ed = [A[i]['s1'] for i in range(len(A) - 1) if A[i]['known'] and A[i + 1]['known'] and abs(A[i]['d'] - A[i + 1]['d']) > .2]; m = int(1.2 * PX); hw, hh = int(1.2 * PX) + m, int(3 * PX) + m; out = []
    with ProcessPoolExecutor(NW) as ex:
        ref, S, Z, C = build(k, P, f, S0, dep, z0, z1, ex, 'fit', 14); H = choose(k, P, f, np.median(dep), 'held', S[0], S[-1]); H = [h for h in H if h[1] > 10]; H = [H[i] for i in np.unique(np.linspace(0, len(H) - 1, 14).round().astype(int))]; d = np.interp(S, S0, dep); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d[None, :, None]; W[..., 2] = Z[:, None]; im = list(ex.map(rgb, [(p, P[p], W) for _, _, p in H]))
    g = lambda x: cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype(np.float32); R0 = g(ref)
    for (sp, dp, p), x in zip(H, im):
        G = g(x)
        for kind, L in (('모서리', ed), ('판', [(q['s0'] + q['s1']) / 2 for q in A if q['known'] and q['s1'] - q['s0'] > 3])):
            for s in L:
                if abs(s - sp) > 1.2 * dp: continue
                j = int((s - S[0]) * PX)
                for zc in (12, 20, 28, 36):
                    i = int((Z[0] - zc) * PX); a, b = R0[i - hh:i + hh, j - hw:j + hw], G[i - hh:i + hh, j - hw:j + hw]
                    if a.shape != (2 * hh, 2 * hw): continue
                    dx, dz, q, ok = off(a, b, m); ok and q > .45 and out.append((kind, p[:6], s, zc, dx, dz, q))
    for kind in ('모서리', '판'):
        v = np.array([o[4:6] for o in out if o[0] == kind]); 
        if len(v): print(k, f, kind, '창', len(v), '파노라마', len({o[1] for o in out if o[0] == kind}), '어긋남 가로 중앙 %.2f 세로 중앙 %.2f 합 중앙 %.2f 90%% %.2f m' % (*np.median(abs(v), 0), np.median(np.hypot(*v.T)), np.percentile(np.hypot(*v.T), 90)))
    pp_ = sorted({o[1] for o in out}); print('  파노라마별 중앙 (가로, 세로):', ' '.join('%s %+.2f,%+.2f' % (p, *np.median([o[4:6] for o in out if o[1] == p], 0)) for p in pp_)); json.dump(out, open(f'../work/h3_{k}_{f}.json', 'w'))
