"""세로 모서리 자동 고르기 → work/vedges_<동>.json. v0_edges.py <동> <자세> <판 json> <왼끝> <오른끝>"""
from e1_ortho import *
if __name__ == '__main__':
    k, pp, pj, lo, hi = sys.argv[1:6]; lo, hi = float(lo), float(hi); P = load_poses(pp); A = [a for a in json.load(open(pj)) if a['known']]; S0 = np.arange(lo - .5, hi + .5, .05); dep = np.array([min(A, key=lambda a: max(a['s0'] - s, s - a['s1'], 0))['d'] for s in S0])
    with ProcessPoolExecutor(NW) as ex: im, S, Z, C = build(k, P, 'S', S0, dep, 14, 38, ex, 'fit', 24, px=40)
    G = cv2.GaussianBlur(im.astype(np.float32), (0, 0), 2, sigmaY=.01); g = np.linalg.norm(np.median(np.gradient(G, axis=1), 0), axis=1); o = []
    for j in np.argsort(-g):
        if g[j] < 1.2: break
        if all(abs(S[j] - s) >= 1.2 for s, *_ in o) and lo + .3 < S[j] < hi - .3: o.append((float(S[j]), float(np.interp(S[j], S0, dep)), float(g[j])))
    o = sorted(o)[:60]; json.dump(o, open(f'../work/vedges_{k}.json', 'w')); print(k, '세로 모서리', len(o), [round(x[0], 1) for x in o])
