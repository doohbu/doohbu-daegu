"""H1: 확인 쪽 메시 벽 점 ↔ 잰 형상(판). i1_h1.py <동> <자세> : 면마다 법선이 그 면을 보는 점의 |거리| — 전체와, 파노라마마다 앞뒤 치우침을 뺀 것"""
from flib import *; k, pp = sys.argv[1:3]; P = load_poses(pp); c, u, w = frame(k); E = json.load(open(f'../work/ends_{k}.json')); al = []
for sd in ('held', 'fit'):
    X, N, I, ids = pts(k, P, sd); al = []; bl = []
    for f, a, s in (('S', 1, -1), ('N', 1, 1), ('E', 0, 1), ('W', 0, -1)):
        m = (N[:, a] * s > .9) & (X[:, 2] > 6) & (X[:, 2] < 42); x = X[m]; i = I[m]
        if f in 'SN':
            A = [q for q in json.load(open(f'../work/panels_{k}_{f}.json')) if q['known']]; sv = x[:, 0] * (1 if f == 'S' else -1); e = np.full(len(x), np.nan)
            for q in A: g = (sv >= q['s0']) & (sv <= q['s1']); e[g] = (x[g, 1] * s - q['d'])
        else: e = (x[:, 0] - (E[f]['u'] + E[f]['slope'] * (x[:, 1] - E[f]['w0']))) * s
        g = np.isfinite(e) & (np.abs(e) < 1.5); e, i = e[g], i[g]
        if len(e) < 100: print(sd, f, '점 모자람'); continue
        b = np.zeros(len(e)); 
        for j in np.unique(i): b[i == j] = np.median(e[i == j])
        print(sd, f, '점', len(e), '파노라마', len(np.unique(i)), '치우침 %+.2f' % np.median(e), '|거리| 중앙 %.2f 90%% %.2f' % tuple(np.percentile(abs(e), [50, 90])), '· 파노라마별 치우침 뺌 중앙 %.2f 90%% %.2f' % tuple(np.percentile(abs(e - b), [50, 90]))); al.append(abs(e)); bl.append(abs(e - b))
    print(sd, '전체 |거리| 중앙 %.3f 90%% %.3f' % tuple(np.percentile(np.concatenate(al), [50, 90])), '치우침 뺌 %.3f %.3f' % tuple(np.percentile(np.concatenate(bl), [50, 90])))
