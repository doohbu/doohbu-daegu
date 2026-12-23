"""진단만. 사진마다 1–15층 세로 무늬 (z 4–39) 가 다른 사진의 평균과 얼마나 어긋나는지 ±3.5 m 에서. x2_wide.py <동> <자세> <사진 앞글자,…>"""
from x1_tilt import *
if __name__ == '__main__':
    k, pin, ids = sys.argv[1:4]; ids = ids.split(','); P = load_poses(pin); c, t, n = side(k, 'S'); T = json.load(open(B + 'walls.json'))['towers'][k]; zt = 57.; ST = []
    for a in T['walls']:
        if a['kind'] == 'panel' and a['face'] == 'S' and not a.get('tower_front') and a['width_m'] > 4: q = [np.array(a['corners'][i][:2]) - c for i in (0, 1)]; s0, s1 = q[0] @ t, q[1] @ t; ST += [(float(s), float(q[0] @ n)) for s in np.linspace(s0 + 2, s1 - 2, max(1, int((s1 - s0) / 4)))]
    J = [(p, j) for j, (sc, d) in enumerate(ST) for sp, dp, p in choose(k, P, 'S', d, 'all', sc, sc) if abs(sp - sc) < 1.1 * dp and dp > 10]
    with ProcessPoolExecutor(NW) as ex: Y = dict(zip(J, ex.map(prof, [(p, P[p], c, t, n, *ST[j], zt) for p, j in J], chunksize=8)))
    N = int(1.3 * PXT); ix = lambda z: int(round((zt - z) * PXT)); un = lambda x: x / (np.linalg.norm(x) + 1e-6)
    for pre in ids:
        for band in [(z, z + 5) for z in range(8, 52, 4)]:
            tot = 0; m = 0
            for (p, j), y in Y.items():
                if not p.startswith(pre): continue
                R = [un(v) for (q, i), v in Y.items() if i == j and q != p and not held(q) and len(v) == len(y)]
                if len(R) < 3: continue
                r = np.mean(R, 0); a, b = ix(band[1]), ix(band[0]); tot = tot + np.array([un(y[a+h:b+h]) @ un(r[a:b]) for h in range(-N, N + 1) if b + h <= len(y)]); m += 1
            if m: tot = tot / m; o = [i for i in range(1, len(tot) - 1) if tot[i] > tot[i-1] and tot[i] >= tot[i+1]]; o = sorted(o, key=lambda i: -tot[i])[:1]; print(pre, band, '자리', m, '  '.join('%+.2f m (%.2f)' % (-(i - N) / PXT, tot[i]) for i in o), flush=True)
