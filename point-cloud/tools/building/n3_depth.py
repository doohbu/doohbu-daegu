"""판 전체를 한 평면으로 놓은 깊이 훑기, 가림 뺌. n3_depth.py <판 json> <출력 json> . 판 json: [[이름,s0,s1,d],…] 왼→오"""
from nlib import *; RG = float(os.environ.get('RG', '.6'))
def one(a):
    nm, s0, s1, L, R_, C, ds, z0, z1 = a; S = np.arange(s0 + .15, s1 - .15, .05); Z = np.arange(z1, z0, -.1); q = np.full((len(ds), len(C), len(C)), np.nan)
    for j, d in enumerate(ds):
        G = []; M = []
        for _, _, p in C: g = grab(p, P[p], plane(S, Z, d)).astype(np.float32); G.append(cv2.GaussianBlur(g, (0, 0), 1.2)); M.append(vis(S, d, p, L, R_))
        for x in range(len(C)):
            for y in range(x):
                m = M[x] & M[y]
                if m.sum() < 10: continue
                u, v = G[x][:, m], G[y][:, m]; u = u - u.mean(); v = v - v.mean(); q[j, x, y] = q[j, y, x] = (u * v).sum() / np.sqrt((u * u).sum() * (v * v).sum() + 1e-6)
    return nm, q
def weight(C, m, zc=23.):
    T = np.array([[(m - s) / d, zc / d] for s, d, _ in C]); return np.minimum(((T[:, None] - T[None]) ** 2).sum(-1), 1.)
def peak(q, I, ds, W):
    k = q[:, I][:, :, I]; w = W[np.ix_(I, I)][None] * np.isfinite(k).all(0)[None]
    if w.max() < .3: return None, 0
    v = (np.nan_to_num(k) * w).sum((1, 2)) / w.sum()
    j = int(np.nanargmax(v)); e = 0
    if 0 < j < len(ds) - 1: l, m, h = v[j-1:j+2]; e = .5 * (l - h) / (l - 2 * m + h) if l - 2 * m + h else 0
    return float(ds[j] + e * (ds[1] - ds[0])), float(v[j])
if __name__ == '__main__':
    A = json.load(open(sys.argv[1])); z = tuple(map(float, sys.argv[3:5])) or (10., 36.); J = []
    for i, (nm, s0, s1, d) in enumerate(A):
        C = cams(s0, s1, d); ds = d + np.arange(-RG, RG + .01, .04)
        if len(C) > 18: C = [C[k] for k in np.unique(np.linspace(0, len(C) - 1, 18).round().astype(int))]
        L = (s0, A[i-1][3]) if i else None; R_ = (s1, A[i+1][3]) if i < len(A) - 1 else None; J.append((nm, s0, s1, L, R_, C, ds, *z))
    out = {}
    with ProcessPoolExecutor(NW) as ex:
        for a, (nm, q) in zip(J, ex.map(one, J)):
            C, ds = a[5], a[6]; WT = weight(C, (a[1] + a[2]) / 2); I = [i for i in range(len(C)) if np.nan_to_num(q[:, i]).max() > .35]; al, qa = peak(q, I, ds, WT)
            if al is None: out[nm] = dict(d=None, n=len(I), groups=[None]*3, spread=None, ids=[C[i][2] for i in I]); print(nm, '사진 %d 못 잼' % len(I)); continue
            g = [peak(q, I[k::3], ds, WT) if len(I[k::3]) > 1 else (None, 0) for k in range(3)]; v = [x[0] for x in g if x[0] is not None]; sp = max(v) - min(v) if len(v) == 3 else None; out[nm] = dict(d=al, corr=qa, groups=[x[0] for x in g], gcorr=[x[1] for x in g], spread=sp, n=len(I), ids=[C[i][2] for i in I]); print(nm, '%.2f–%.2f' % a[1:3], '사진 %d' % len(I), 'd %.2f 상관 %.2f' % (al, qa), '무리', [(None if x[0] is None else round(x[0], 2), round(x[1], 2)) for x in g], '차', None if sp is None else round(sp, 3), flush=True)
    json.dump(out, open(sys.argv[2], 'w'), indent=1)
