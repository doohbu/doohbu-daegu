"""3단계: 카메라마다 RGB 이득을 풀고 (다섯 묶음 뺀 검증), 저주파만 이웃 카메라와 섞은 5 cm 땅 판을 굽는다.
사용: python -I cq_blend.py <자세> <판> <사진> <cand 폴더> <out> [--rules 12] [--rmax 12] [--sigma 0.5] [--procs 5]
<out>/ground_plain.png (거르기만) · ground_gain.png (이득) · ground_blend.png (이득 + 섞기) · win.npy · report.json"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cq import *
from cq_apply import pick
from multiprocessing import Pool
from scipy import ndimage, sparse
from scipy.sparse.linalg import lsqr
s = Site(*sys.argv[1:4]); out = sys.argv[5]; os.makedirs(out, exist_ok=True); t0 = time.time(); RM = arg('--rmax', 12.); RU = arg('--rules', '12'); z = np.load(sys.argv[4] + '/cand.npz'); z = {k: z[k] for k in z.files}; idx, cam, dist = z['idx'], z['cam'].astype(np.int32), z['dist']; N = len(s.P); n = len(idx); K = cam.shape[1]; W3 = np.array([.299, .587, .114])
j, ok = pick(z, RU, RM); val = (cam >= 0) & (dist <= RM) & ((z['flag'] & 3) == 0); LG = np.log(np.maximum(z['rgb'], 1).astype(np.float32)); lum = z['rgb'].astype(np.float32) @ W3.astype(np.float32); fit = val & (dist <= 9) & (lum > 12) & (z['rgb'].max(-1) < 250)
def radial():
    """거리에 따른 공통 밝기 (로그): 같은 칸을 6–8 m 에서 본 카메라와의 차 중앙. 6 m 밖은 0 으로 둔다."""
    B = np.array([2.5, 2.75, 3, 3.5, 4, 5, 6]); LL = np.log(np.maximum(lum, 1)); o = []
    for lo, hi in zip(B[:-1], B[1:]):
        d = [(LL[m, a] - LL[m, b])[::3] for a in range(K) for b in range(K) if a != b for m in [fit[:, a] & fit[:, b] & (dist[:, a] >= lo) & (dist[:, a] < hi) & (dist[:, b] >= 6) & (dist[:, b] < 8)]]; o.append(float(np.median(np.concatenate(d))))
    return np.r_[(B[:-1] + B[1:]) / 2, 6.5], np.r_[o, 0.]
def pairs():
    key, D = [], []
    for a in range(K):
        for b in range(a + 1, K):
            m = fit[:, a] & fit[:, b]; p, q = cam[m, a], cam[m, b]; sw = p > q; d = LG[m, a] - LG[m, b]; l = np.log(lum[m, a] / lum[m, b]); d = np.c_[d, l]; d[sw] *= -1; key.append(np.where(sw, q, p).astype(np.int64) * N + np.where(sw, p, q)); D.append(d)
    key, D = np.concatenate(key), np.concatenate(D); o = np.argsort(key, kind='stable'); key, D = key[o], D[o]; st = np.flatnonzero(np.r_[True, key[1:] != key[:-1]]); en = np.r_[st[1:], len(key)]; g = en - st >= 500; st, en = st[g], en[g]
    return key[st] // N, key[st] % N, np.array([np.median(D[a:b], 0) for a, b in zip(st, en)]), np.array([np.median(np.abs(D[a:b, 3])) for a, b in zip(st, en)])
def solve(I, J, D, lam=.05):
    G = np.zeros((N, 4)); m = len(I)
    for c in range(4):
        w = np.ones(m)
        for _ in range(12): A = sparse.vstack([sparse.csr_matrix((np.r_[w, -w], (np.r_[np.arange(m), np.arange(m)], np.r_[I, J])), (m, N)), sparse.identity(N) * lam]); g = lsqr(A, np.r_[D[:, c] * w, np.zeros(N)], atol=1e-8, btol=1e-8, iter_lim=400)[0]; w = np.sqrt(np.minimum(1, .05 / np.maximum(np.abs(D[:, c] - g[I] + g[J]), 1e-9)))
        G[:, c] = g
    return G
def field(i):
    """카메라 i 의 저주파 비 (10 cm, 창): log (섞은 색 ÷ 이득 맞춘 제 색) 를 가우스로 편다."""
    r, k = ROW[i], COLK[i]; y, x = np.divmod(idx[r], s.NX); a, b = y.min(), x.min(); H, W = y.max() - a + 1, x.max() - b + 1; v = np.zeros((H, W, 3), np.float32); w = np.zeros((H, W), np.float32); v[y - a, x - b] = MIX[r] - (LG[r, k] - GN[i, :3]); w[y - a, x - b] = 1; sg = SIG / s.H; W_ = ndimage.gaussian_filter(w, sg); return i, a, b, np.stack([ndimage.gaussian_filter(v[..., c] * w, sg) / np.maximum(W_, 1e-3) for c in range(3)], -1)
def paint(i):
    m = np.flatnonzero(WIN == i)
    if not len(m): return i, None, None, None
    y, x = np.divmod(m, s.NX); rr = (y[:, None] * 2 + [0, 0, 1, 1]).ravel(); cc = (x[:, None] * 2 + [0, 1, 0, 1]).ravel(); X = np.stack([s.x0 + (cc + .5) * s.H / 2, s.y1 - (rr + .5) * s.H / 2, np.repeat(s.h['ground_z'].ravel()[m], 4)], 1); f, u, v = s.proj(i, X); col = np.zeros((len(X), 3), np.float32); l = np.linalg.norm(X - s.C[i], axis=1); lev = np.clip(np.log2(np.maximum(s.H / 2 * 1024 * np.maximum(np.abs(X[:, 2] - s.C[i, 2]) / l, .3) / l, 1)).round().astype(int), 0, 2)
    for q in np.unique(f):
        im = s.img(i, q)
        for e in range(3):
            k = (f == q) & (lev == e)
            if k.any():
                A = np.asarray(im if e == 0 else im.reduce(2 ** e), np.float32); U = np.clip(u[k] / 2 ** e - .5, 0, A.shape[1] - 1.001); V = np.clip(v[k] / 2 ** e - .5, 0, A.shape[0] - 1.001); x0, y0 = U.astype(int), V.astype(int); a, b = (U - x0)[:, None], (V - y0)[:, None]; col[k] = A[y0, x0] * (1 - a) * (1 - b) + A[y0, x0 + 1] * a * (1 - b) + A[y0 + 1, x0] * (1 - a) * b + A[y0 + 1, x0 + 1] * a * b
    gn = col * np.exp(-GN[i, :3]) * np.exp(-np.interp(np.hypot(X[:, 0] - s.C[i, 0], X[:, 1] - s.C[i, 1]), HX, HY))[:, None]; a, b, Fd = FL[i]; bl = gn * np.exp(np.stack([ndimage.map_coordinates(Fd[..., c], [(rr + .5) / 2 - .5 - a, (cc + .5) / 2 - .5 - b], order=1, mode='nearest') for c in range(3)], -1)); return i, rr, cc, [np.clip(q + .5, 0, 255).astype(np.uint8) for q in (col, gn, bl)]
if __name__ == '__main__':
    I, J, D, px0 = pairs(); D0 = D; HX, HY = radial(); LG -= np.interp(np.where(np.isfinite(dist), dist, 99), HX, HY)[..., None].astype(np.float32); lum = np.exp(LG) @ W3.astype(np.float32); I, J, D, px = pairs(); print('거리 함수', np.round(HX, 2).tolist(), np.round(HY, 3).tolist())
    fold = np.random.default_rng(0).permutation(len(I)) % 5; ho = np.zeros(len(I))
    md = lambda a: round(float(np.median(np.abs(a))), 4); sw = {}
    for lam in [float(v) for v in arg('--lams', '0.1,0.3,1,3,10').split(',')]:
        h_ = np.zeros(len(I))
        for f in range(5): G = solve(I[fold != f], J[fold != f], D[fold != f], lam); k = fold == f; h_[k] = D[k, 3] - G[I[k], 3] + G[J[k], 3]
        sw[lam] = md(h_)
        if sw[lam] == min(sw.values()): LAM, ho = lam, h_
    print('묶는 세기별 뺀 쌍', sw, '고름', LAM); GN = solve(I, J, D, LAM); GN -= np.median(GN, 0); print(f'쌍 {len(I)} · 이득 {time.time() - t0:.0f}초', flush=True)
    SIG = arg('--sigma', .5); wt = np.where(val, np.clip((dist - 2.5) / 1.5, 0.02, 1) * np.clip((RM - dist) / 3, 0.02, 1) / np.maximum(dist, 1) ** 2, 0).astype(np.float32); MIX = np.zeros((n, 3), np.float32); S_ = np.maximum(wt.sum(1), 1e-9)
    for k in range(K): MIX += wt[:, k, None] * (LG[:, k] - GN[np.maximum(cam[:, k], 0), :3])
    MIX /= S_[:, None]; rk = np.flatnonzero(val.ravel()); ck = cam.ravel()[rk]; o = np.argsort(ck, kind='stable'); rk, ck = rk[o], ck[o]; b_ = np.searchsorted(ck, np.arange(N + 1)); ROW = [rk[b_[i]:b_[i + 1]] // K for i in range(N)]; COLK = [rk[b_[i]:b_[i + 1]] % K for i in range(N)]; WIN = np.full(s.NY * s.NX, -1, np.int16); WIN[idx[ok]] = cam[np.flatnonzero(ok), j[ok]]
    with Pool(arg('--procs', 5)) as po: FL = {i: (a, b, f) for i, a, b, f in po.imap_unordered(field, [i for i in range(N) if len(ROW[i])])}
    A = [np.zeros((s.NY * 2, s.NX * 2, 4), np.uint8) for _ in range(3)]
    with Pool(arg('--procs', 5)) as po:
        for i, r, c, v in po.imap_unordered(paint, range(N), chunksize=2):
            if r is not None:
                for a, q in zip(A, v): a[r, c, :3] = q; a[r, c, 3] = 255
    print(f'굽기 {time.time() - t0:.0f}초', flush=True); W2 = np.repeat(np.repeat(WIN.reshape(s.NY, s.NX), 2, 0), 2, 1); cov = W2 >= 0; same = ndimage.binary_erosion(cov & (ndimage.maximum_filter(W2, 5) == ndimage.minimum_filter(W2, 5)), iterations=2); rep = dict(pairs=len(I), before=md(D0[:, 3]), after_radial=md(D[:, 3]), fit_residual=md(D[:, 3] - GN[I, 3] + GN[J, 3]), lam=LAM, before_p90=round(float(np.percentile(np.abs(D0[:, 3]), 90)), 3), heldout=md(ho), heldout_p90=round(float(np.percentile(np.abs(ho), 90)), 3), pixel_diff_before=round(float(np.median(px0)), 3), pixel_diff_after_radial=round(float(np.median(px)), 3), gain_range=np.exp(-GN[np.unique(np.r_[I, J]), 3])[[0]].tolist() and [round(float(f(np.exp(-GN[np.unique(np.r_[I, J]), 3]))), 3) for f in (np.min, np.max)], rmax=RM, rules=RU); mk = None
    for nm, a in zip(('plain', 'gain', 'blend'), A):
        L = a[..., :3].astype(np.float32) @ W3.astype(np.float32); g = ndimage.gaussian_filter(L, 1.5); hp = (L - g) / np.maximum(g, 1); mk = same & (np.abs(hp) > .08) & (L > 90) if mk is None else mk; lg = np.log(np.maximum(ndimage.uniform_filter(L, 3), 2)); e = []
        for ax in (0, 1): u, v = (slice(None, -6), slice(None)), (slice(6, None), slice(None)); u, v = (u, v) if ax == 0 else (u[::-1], v[::-1]); k = cov[u] & cov[v]; b = W2[u] != W2[v]; d = np.abs(lg[u] - lg[v]); e.append((d[k & b], d[k & ~b][::20]))
        rep[nm] = dict(marking_detail=round(float(np.sqrt((hp[mk] ** 2).mean())), 5), burned=round(float((a[..., :3][cov].max(1) >= 254).mean()), 4), seam=round(float(np.median(np.r_[e[0][0], e[1][0]])), 4), inside=round(float(np.median(np.r_[e[0][1], e[1][1]])), 4), seam_p90=round(float(np.percentile(np.r_[e[0][0], e[1][0]], 90)), 3)); Image.fromarray(a).save(f'{out}/ground_{nm}.png', compress_level=1)
    np.save(out + '/win.npy', WIN.reshape(s.NY, s.NX)); rep['seconds'] = round(time.time() - t0); json.dump(rep, open(out + '/report.json', 'w'), indent=1); [print(k, v) for k, v in rep.items()]
