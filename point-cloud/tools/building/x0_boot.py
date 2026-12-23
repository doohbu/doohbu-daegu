"""각 보정의 시작 형상. x0_boot.py <동> <자세> <d0> [요철에서 나온 판 json]: 앞면 판(없으면 평평한 하나) + 층 줄 (간격 2.66 고정, 위상만 사진에서) → CB/walls.json"""
from e1_ortho import *
if __name__ == '__main__':
    k, pp, d0 = sys.argv[1:4]; d0 = float(d0); P = load_poses(pp); c, t, n = side(k, 'S'); r = V[k] - c; lo, hi = (r @ t).min(), (r @ t).max(); A = [dict(s0=lo, s1=hi, d=d0)]
    if len(sys.argv) > 4: A = [dict(s0=max(a['s0'], lo), s1=min(a['s1'], hi), d=a['d']) for a in json.load(open(sys.argv[4])) if a['known'] and abs(a['d'] - d0) < 1.6]; A = [a for a in A if a['s1'] - a['s0'] > 1]
    if len(sys.argv) > 4:      # 모르는 구간은 기준 깊이로 채워 그 앞 사진도 각을 풀게 한다
        e = [lo] + [x for q in sorted(A, key=lambda q: q['s0']) for x in (q['s0'], q['s1'])] + [hi]; A += [dict(s0=x, s1=y, d=d0) for x, y in zip(e[::2], e[1::2]) if y - x > 4]
    xy = lambda s, d: (c + t * s + n * d).tolist(); W = [dict(id=f'{k}_B{i}', kind='panel', face='S', width_m=a['s1'] - a['s0'], corners=[[*xy(a['s0'], a['d']), 0], [*xy(a['s1'], a['d']), 0], [*xy(a['s1'], a['d']), 40], [*xy(a['s0'], a['d']), 40]]) for i, a in enumerate(A)]
    S0 = np.arange(lo, hi, .05); dep = np.array([min(A, key=lambda a: max(a['s0'] - s, s - a['s1'], 0))['d'] for s in S0]); p = 2.66
    with ProcessPoolExecutor(NW) as ex: im, S, Z, C = build(k, P, 'S', S0, dep, 12, 38, ex, 'fit', 24)
    y = np.gradient(cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(float), (0, 0), 1.5), axis=0); y = np.median(y[:, ::3], 1); o = np.arange(0, p, .02); pr = np.array([y[np.abs((Z - q + p / 2) % p - p / 2) < .06].mean() for q in o]); z0 = float(o[pr.argmin()]); L = [z0 + p * i for i in range(16) if 5 < z0 + p * i < 39]
    J = json.load(open(B + 'walls.json')); J['towers'][k] = dict(walls=W, floor_lines_z=L, floor_lines_measured=[True] * len(L), boot=True); json.dump(J, open(B + 'walls.json', 'w')); print(k, '판', len(W), '층 줄 위상 %.2f' % z0, '깊이 센 정도 %.1f' % (-pr.min() / (pr.std() + 1e-6)))
