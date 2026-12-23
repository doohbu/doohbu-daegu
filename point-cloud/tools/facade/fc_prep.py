"""벽 하나: 평면 자리 → 후보 사진 → 5 cm 로 펴기 → 벽 안 맞춤. 사용: python -I fc_prep.py <자세> <동> <벽 번호> <작업 폴더> [--off <m>] [--h1 50] [--ncam 14] [--hold <번호,…>]
<작업 폴더>/<동>_<벽>.npz: 벽 정의 · 카메라 · 맞춤 값 (8개) · 화소 크기 · 메시 가림. 펴 놓은 사진은 <동>_<벽>_w<k>.png."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc import *
import time
pose, T, J, OUT = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]; os.makedirs(OUT, exist_ok=True); t0 = time.time(); RES = .05; cv2.setNumThreads(2)
K = Cams(pose); FJ = arg('--face', '')
if FJ: fj = json.load(open(FJ))[J]; a, b, n = [np.array(fj[k], float) for k in 'abn']; L = float(np.linalg.norm(b - a)); z0 = fj['gz']
else: z0 = arg('--gz', float(json.load(open(B + 'plate_mesh/walls.json'))[T]['ground_z'])); a, b, n, L = edges(T)[int(J)]; right = np.cross(np.r_[-n, 0], [0, 0, 1])[:2]; a, b = (b, a) if (b - a) @ right < 0 else (a, b)
W = Wall(a, b, n, 0., z0, 0., arg('--h1', 50.))
if FJ: W.tab = np.array(fj['tab'], float)
D = (K.C[:, :2] - W.a) @ W.n; A = (K.C[:, :2] - W.a) @ W.u; HM = 20.
import open3d as o3d
def mesh(i): q = np.load(f'{K.panos}/{K.P[i]}/model.npz'); V = q['vertices'].astype(float); return np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1) @ K.R[i] + K.C[i], q['faces'].astype(int)
near = [i for i in np.argsort(np.hypot(D - 30, np.maximum(0, abs(A - L / 2) - L / 2))) if D[i] > 8 and D[i] < 60][:24]; off = []
for i in near[:10]:
    V, F = mesh(i); p, q, r = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]; nn = np.cross(q - p, r - p); ar = np.linalg.norm(nn, axis=1); nn /= np.maximum(ar, 1e-9)[:, None]; c = (p + q + r) / 3; w = c[:, :2] - W.a; g = (abs(w @ W.n) < 2.5) & (w @ W.u > 0) & (w @ W.u < L) & (abs(nn[:, 2]) < .25) & (abs(nn[:, :2] @ W.n) > .85) & (c[:, 2] > z0 + 6); off += np.repeat(w[g] @ W.n, np.minimum(ar[g] * 2, 50).astype(int)).tolist()
W.off = arg('--off', float(np.median(off)) if len(off) > 50 else 0.); print(f'{T}-{J} 길이 {L:.1f} 향 {np.degrees(np.arctan2(*n)):.0f} · 메시 벽 점 {len(off)} 평면 밀림 {W.off:.2f} m (사분위 {np.percentile(off, [25, 75]).round(2) if off else "-"})')
# 평면 밀림을 사진끼리의 일치로 다시 찾는다: 가까운 사진들을 여러 밀림에서 펴, 2 m 조각의 정규상관 (밀지 않고) 이 가장 높은 값
if '--off' not in sys.argv:
    def score(o, S_, G0=None):
        X, x_, h_ = W.grid(.1, off=o); I_ = []
        for i in S_: g = cv2.cvtColor(K.warp(i, X)[0], cv2.COLOR_BGR2GRAY).astype(np.float32); I_.append(g - cv2.GaussianBlur(g, (0, 0), 8))
        v = []
        for p in range(len(S_)):
            for q in range(p + 1, len(S_)):
                a_, b_ = I_[p][60:-60], I_[q][60:-60]; m = lambda t: cv2.blur(t, (21, 21))[10::20, 10::20]; c_ = m(a_ * b_) / np.sqrt(np.maximum(m(a_ * a_) * m(b_ * b_), 1e-6)); v.append(np.median(c_[m(a_ * a_) > 20]) if (m(a_ * a_) > 20).any() else 0)
        return float(np.mean(np.sort(v)[len(v) // 3:]))
    S_ = []
    for i in sorted([i for i in range(len(D)) if 8 < D[i] < 60 and -10 < A[i] < L + 10 and K.P[i][:8] not in arg('--exclude', '').split(',')], key=lambda i: abs(D[i] - 22) + 1.0 * abs(A[i] - L / 2) * (L < 30)):
        if all(np.hypot(A[i] - A[m], D[i] - D[m]) > 4.5 for m in S_) and (L < 30 or 8 < A[i] < L - 8): S_.append(i)
        if len(S_) == 7: break
    of = np.arange(-2, 2.01, .2) + W.off; sc_ = [score(o, S_) for o in of]; b0 = of[int(np.argmax(sc_))]; o2 = np.arange(-.15, .16, .05) + b0; s2 = [score(o, S_) for o in o2]; good = max(s2) > .15; print(f'사진으로 찾은 밀림 {W.off:.2f} → {o2[int(np.argmax(s2))]:.2f} m {"씀" if good else "무늬가 약해 쓰지 않음"} (일치 {score(W.off, S_):.3f} → {max(s2):.3f}, 사진 {[(int(A[i]), int(D[i])) for i in S_]})'); W.off = float(o2[int(np.argmax(s2))]) if good else W.off
# 화소 크기 (긴 쪽, m) 를 0.5 m 칸으로
gx, gh = np.arange(.25, L, .5), np.arange(W.h1 - .25, 0, -.5); XX, HH = np.meshgrid(gx, gh); OF = W.offat(XX)
def foot(i):
    """벽 점의 원본 화소 크기 (긴 쪽) — 면 투영의 야코비안을 수치로."""
    P = np.stack([W.a[0] + W.n[0] * OF + XX * W.u[0], W.a[1] + W.n[1] * OF + XX * W.u[1], z0 + HH], -1); v = (P - K.C[i]) @ K.R[i].T; f = np.argmax(np.stack([v @ FR[k][2] for k in range(6)], -1), -1); e = .02; J2 = np.empty(XX.shape + (2, 2))
    def pr(P): v = (P - K.C[i]) @ K.R[i].T; q = np.einsum('...ij,...j->...i', FR[f], v); return q[..., :2] / q[..., 2:] * 1024
    p0 = pr(P); J2[..., 0] = (pr(P + e * np.r_[W.u, 0]) - p0) / e; J2[..., 1] = (pr(P + e * np.r_[0, 0, 1.]) - p0) / e; d = P - K.C[i]; r2 = (d ** 2).sum(-1); cs = np.abs(d[..., :2] @ W.n) / np.sqrt(r2); return np.maximum(1 / np.maximum(np.linalg.svd(J2, compute_uv=False)[..., 1], 1e-3), np.sqrt(r2) / np.maximum(cs, .02) / 1306)
MF = {}
def occ(i):
    V, F = mesh(i); s = o3d.t.geometry.RaycastingScene(nthreads=2); s.add_triangles(o3d.core.Tensor((V - K.C[i]).astype(np.float32)), o3d.core.Tensor(F.astype(np.uint32))); P = np.stack([W.a[0] + W.n[0] * (OF + .1) + XX * W.u[0], W.a[1] + W.n[1] * (OF + .1) + XX * W.u[1], z0 + HH], -1).reshape(-1, 3) - K.C[i]; l = np.linalg.norm(P, axis=1); t = s.cast_rays(o3d.core.Tensor(np.c_[np.zeros_like(P), P / l[:, None]].astype(np.float32)))['t_hit'].numpy(); fr = (np.abs(D[i] - W.off) * (1 - t / l)).reshape(XX.shape); MF[i] = fr; return ((t < l * .85) & (t < l - 3)).reshape(XX.shape)   # fr: 벽보다 앞 (+) · 뒤 (−, 하늘은 −inf)
def fold(i, gx, M=.08):     # 판끼리 가림: 가로 자리마다, 카메라까지의 선이 더 튀어나온 판에 막히는가 (--fold)
    o = W.offat(gx); q = np.arange(.05, L, .1); oq = W.offat(q); s_ = (q[None] - gx[:, None]) / np.where(abs(A[i] - gx) < 1e-6, 1e-6, A[i] - gx)[:, None]; return ((s_ > 0) & (s_ < 1) & (abs(q[None] - gx[:, None]) > .1) & (oq[None] > o[:, None] + (D[i] - o)[:, None] * s_ + M)).any(1)
FOLD = '--fold' in sys.argv; DX, AX = arg('--dmax', 60.), arg('--amax', 25.)
HO = arg('--exclude', ''); cand = [i for i in range(len(D)) if K.P[i][:8] not in HO.split(',') and D[i] > 8 and D[i] < DX and A[i] > -AX and A[i] < L + AX]; FT = {i: foot(i) for i in cand}; OC = {i: occ(i) for i in cand}; DEP = {}; PW = np.stack([W.a[0] + W.n[0] * OF + XX * W.u[0], W.a[1] + W.n[1] * OF + XX * W.u[1], z0 + HH], -1)
for i in cand:
    q = K.front(i, PW, W.n, HH); DEP[i] = q is not None
    if q is None: OC[i] = OC[i] | cv2.dilate((((MF[i] > 1.2) & (HH < 25)) | (MF[i] > 2.5) | ((MF[i] < -np.maximum(4., .15 * abs(D[i]))) & ((XX < 1) | (XX > L - 1) | (HH > W.h1 - arg('--skyband', 1.5))))).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    else: OC[i] = OC[i] | cv2.dilate(((q[0] > 1.5 + .25 * np.maximum(0, HH - 12)) | (q[1] & ((XX < 1.5) | (XX > L - 1.5) | (HH > W.h1 - 3) | (HH < 25)))).astype(np.uint8), np.ones((2, 2), np.uint8)).astype(bool)
OCn = dict(OC)      # 저장하는 가림에는 0.5 m 칸의 판끼리 가림을 넣지 않는다 (fc_make 가 0.25 m 칸으로 따로 쓴다)
if FOLD:
    for i in cand: OC[i] = OC[i] | fold(i, gx)[None]
if '--cover' in sys.argv:     # 보이는 칸의 몫만 세고 끝낸다
    V_ = (HH > 3) & (HH < W.capat(XX)); vis = np.stack([~OC[i] for i in cand])
    for lim in (.10, .15, .25, 9.): n_ = (vis & (np.stack([FT[i] for i in cand]) < lim)).sum(0); print(f'화소 {lim} m 안: 한 장 이상 {(n_[V_] >= 1).mean():.3f} · 두 장 이상 {(n_[V_] >= 2).mean():.3f} · 세 장 이상 {(n_[V_] >= 3).mean():.3f}')
    n_ = (vis & (np.stack([FT[i] for i in cand]) < .25)).sum(0); print('판마다 두 장 이상', {fj['ids'][k]: round(float((n_[V_ & (XX > t[0]) & (XX < t[1])] >= 2).mean()), 2) for k, t in enumerate(fj['tab'])}, '후보', len(cand)); np.save(f'{OUT}/{T}_{J}_cover.npy', n_); sys.exit()
print('후보', len(cand), '깊이 있음', sum(DEP.values()))
# 고르기: 칸마다 (화소 크기, 가리면 +0.5) 의 가장 좋은 세 장 합을 줄이는 탐욕 고르기
c = np.stack([np.where(OC[i], .6, FT[i]) for i in cand]); CB = c.min(0); best = np.full((3,) + XX.shape, .8); pick = []; reg = (HH > 1) & (HH < W.h1 - 3); hold = [int(v) for v in arg('--hold', '').split(',') if v]
while len(pick) < arg('--ncam', 14):
    gain = [(best.sum(0) - np.sort(np.concatenate([best, c[k:k + 1]]), 0)[:3].sum(0))[reg].sum() if cand[k] not in pick else -1 for k in range(len(cand))]; k = int(np.argmax(gain))
    if gain[k] <= 0: break
    pick.append(cand[k]); best = np.sort(np.concatenate([best, c[k:k + 1]]), 0)[:3]
print('고른 사진 (벽 따라 · 앞 거리 m)', [(k, round(float(A[i]), 1), round(float(D[i]), 1)) for k, i in enumerate(pick)], '가장 좋은 화소 크기 중앙 (아래 · 가운데 · 위)', [round(float(np.median(np.min(c, 0)[(HH > lo) & (HH < hi)])), 3) for lo, hi in ((3, 15), (15, 30), (30, 45))], f'{time.time() - t0:.0f}초', flush=True)
X, x, h = W.grid(RES); IM = [K.warp(i, X, cv2.INTER_AREA if 0 else cv2.INTER_LINEAR)[0] for i in pick]; G = [cv2.GaussianBlur(cv2.cvtColor(m, cv2.COLOR_BGR2GRAY), (0, 0), 1.2).astype(np.float32) for m in IM]
# 벽 안 맞춤: 창 2 m, 찾기 ±1.2 m → 다시 ±0.3 m
def basis(px, ph): xx, hh = (px - L / 2) / 30, (ph - HM) / 30; o, z = np.ones_like(xx), np.zeros_like(xx); return np.stack([np.stack([o, xx, hh, z, z, z, xx * xx, xx * hh], -1), np.stack([z, z, z, o, xx, hh, xx * hh, hh * hh], -1)], -2)   # (…,2,8): 가로 · 위
Pm = np.zeros((len(pick), 8)); w_ = int(1.0 / RES); us = lambda m: np.asarray(cv2.resize(m.astype(np.uint8), (len(x), len(h)), interpolation=0), bool); OCc = [us(OC[i]) for i in pick]; USE = [us(~OC[i] & (FT[i] < np.maximum(1.8 * CB, .05)) & (FT[i] < .25)) for i in pick]
def field(k, px, ph): return np.stack([cv2.remap(DF[k, ..., c], (px / 3).astype(np.float32).reshape(ph.shape), (ph / 3).astype(np.float32), cv2.INTER_LINEAR) for c in (0, 1)], -1)
def warpG(k): 
    xx, hh = np.meshgrid(x, h); d = basis(xx, hh) @ Pm[k] + field(k, xx, hh); return cv2.remap(G[k], ((xx + d[..., 0]) / RES - .5).astype(np.float32), ((W.h1 - hh - d[..., 1]) / RES - .5).astype(np.float32), cv2.INTER_LINEAR, borderValue=0)
NXg, NHg = int(np.ceil(L / 3)) + 1, int(np.ceil(W.h1 / 3)) + 1; DF = np.zeros((len(pick), NHg, NXg, 2), np.float32)
for it, sr in enumerate((1.2, .4, .25, .15)):
    GG = [warpG(k) for k in range(len(pick))]; s = int(sr / RES); eq = []
    for p in range(len(pick)):
        for q in range(p + 1, len(pick)):
            for cy in range(w_ + s, len(h) - w_ - s, int(2.5 / RES)):
                for cx in range(w_ + s, len(x) - w_ - s, int(2.5 / RES)):
                    if h[cy] < 3 or not (USE[p][cy, cx] and USE[q][cy, cx]): continue
                    t = GG[p][cy - w_:cy + w_, cx - w_:cx + w_]
                    if t.std() < 8: continue
                    r = cv2.matchTemplate(GG[q][cy - w_ - s:cy + w_ + s, cx - w_ - s:cx + w_ + s], t, cv2.TM_CCOEFF_NORMED); _, v, _, (mx, my) = cv2.minMaxLoc(r)
                    if v < .7 or mx in (0, 2 * s) or my in (0, 2 * s): continue
                    sx = .5 * (r[my, mx - 1] - r[my, mx + 1]) / (r[my, mx - 1] - 2 * v + r[my, mx + 1] - 1e-9); sy = .5 * (r[my - 1, mx] - r[my + 1, mx]) / (r[my - 1, mx] - 2 * v + r[my + 1, mx] - 1e-9); eq.append((p, q, x[cx], h[cy], (mx - s + sx) * RES, -(my - s + sy) * RES, v))
    if FJ and len(eq) < 120 and it == 0:   # 맞출 무늬가 모자란 벽: 자세를 그대로 믿고 맞추지 않는다
        print(f'맞춤 1: 창 {len(eq)} 뿐이라 맞추지 않음'); E = np.zeros((0, 7)); rr = np.zeros(0); break
    E = np.array(eq); N = len(pick); Pp, Qq = E[:, 0].astype(int), E[:, 1].astype(int); ne = len(E); rr0 = np.hypot(E[:, 4], E[:, 5])
    if it < 2:
        Bs = basis(E[:, 2], E[:, 3]); M = np.zeros((ne * 2, N * 8)); y = E[:, 4:6].ravel()
        for d in (0, 1):
            for j8 in range(8): M[np.arange(ne) * 2 + d, Pp * 8 + j8] = Bs[:, d, j8]; M[np.arange(ne) * 2 + d, Qq * 8 + j8] = -Bs[:, d, j8]
        wt = np.ones(ne); lam = np.tile([.02, .05, .05, .02, .05, .05, .3, .3], N) * np.sqrt(ne / N) * .3 * np.repeat(np.clip([abs(D[i] - W.off) / 30 for i in pick], .25, 1.3), 8) ** 2 * 2 * arg('--stiff', 1.)   # 멀리서 곧게 본 사진의 자세를 더 믿는다
        for _ in range(15): w2 = np.repeat(wt, 2); dP = np.linalg.lstsq(np.r_[-M * w2[:, None], np.diag(lam)], np.r_[y * w2, -lam * Pm.ravel()], rcond=None)[0]; rs = (y + M @ dP).reshape(-1, 2); rr = np.hypot(*rs.T); wt = np.sqrt(np.minimum(1, .06 / np.maximum(rr, 1e-9)))
        Pm += dP.reshape(N, 8)
    else:        # 3 m 격자 변위장 (사진마다). 부드러움 · 크기 벌을 준다
        from scipy import sparse; from scipy.sparse.linalg import lsqr
        ix, ih = E[:, 2] / 3, E[:, 3] / 3; a0, b0 = ix.astype(int), ih.astype(int); fx, fh = ix - a0, ih - b0; nn_ = NXg * NHg; R_, C_, V_ = [], [], []
        for da, db, w in ((0, 0, (1 - fx) * (1 - fh)), (1, 0, fx * (1 - fh)), (0, 1, (1 - fx) * fh), (1, 1, fx * fh)):
            c = (b0 + db) * NXg + a0 + da; R_ += [np.arange(ne)] * 2; C_ += [Pp * nn_ + c, Qq * nn_ + c]; V_ += [-w, w]
        M = sparse.csr_matrix((np.concatenate(V_), (np.concatenate(R_), np.concatenate(C_))), (ne, N * nn_)); g = np.arange(N * nn_).reshape(N, NHg, NXg); e = np.r_[np.c_[g[:, 1:].ravel(), g[:, :-1].ravel()], np.c_[g[:, :, 1:].ravel(), g[:, :, :-1].ravel()]]; Sm = sparse.csr_matrix((np.r_[np.ones(len(e)), -np.ones(len(e))], (np.r_[np.arange(len(e))] .repeat(1).tolist() * 2, np.r_[e[:, 0], e[:, 1]])), (len(e), N * nn_)); ks = np.sqrt(ne / (N * nn_)) * .7; wt = np.ones(ne); sol = [None, None]
        for _ in range(6):
            Wd = sparse.diags(wt); AA = sparse.vstack([Wd @ M, Sm * ks, sparse.identity(N * nn_) * ks * .15])
            for d in (0, 1): sol[d] = lsqr(AA, np.r_[E[:, 4 + d] * wt, -ks * (Sm @ DF[..., d].ravel()), -ks * .15 * DF[..., d].ravel()], iter_lim=250)[0]
            rs = np.stack([E[:, 4 + d] - M @ sol[d] for d in (0, 1)], 1); rr = np.hypot(*rs.T); wt = np.sqrt(np.minimum(1, .04 / np.maximum(rr, 1e-9)))
        DF += np.stack([q.reshape(N, NHg, NXg) for q in sol], -1).astype(np.float32)
    print(f'맞춤 {it + 1}: 창 {ne} · 어긋남 중앙 {np.median(rr0):.3f} → {np.median(rr):.3f} m (90 % {np.percentile(rr0, 90):.3f} → {np.percentile(rr, 90):.3f}) · {time.time() - t0:.0f}초', flush=True)
np.savez(f'{OUT}/{T}_{J}.npz', **({'tab': W.tab} if FJ else {}), a=W.a, b=W.a + W.u * L, n=W.n, off=W.off, z0=z0, h0=0., h1=W.h1, cams=np.array(pick), pids=np.array([K.P[i] for i in pick]), A=A[pick], D=D[pick], Pm=Pm, HM=HM, DF=DF, use=np.stack([~OC[i] & (FT[i] < np.maximum(1.8 * CB, .05)) & (FT[i] < .25) for i in pick]), dep=np.array([DEP[i] for i in pick]), foot=np.stack([FT[i] for i in pick]), fold=np.stack([fold(i, (np.arange(int(L / .25)) + .5) * .25) if FOLD else np.zeros(int(L / .25), bool) for i in pick]), occ=np.stack([OCn[i] for i in pick]), match=E, resid=rr)
