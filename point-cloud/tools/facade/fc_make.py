"""벽 하나: 맞춘 사진들에서 칸마다 한 장을 골라 잇고 굽는다. 사용: python -I fc_make.py <자세> <작업 폴더> <동_벽> <out 폴더> [--top <난간 높이>] [--res 0.025] [--tau 14] [--color 1]
나오는 것: <out>/<벽>.png (RGBA, 투명 = 빈 곳) · <벽>_src.png (고른 사진 번호 + 1, 0 빈 곳) · <벽>_px.npy (원본 화소 크기 m, 0.25 m 칸) · <벽>.json (벽 좌표 · 화소당 m · 사진)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc import *
import time
pose, WK, NM, OUT = sys.argv[1:5]; os.makedirs(OUT, exist_ok=True); t0 = time.time(); cv2.setNumThreads(3); z = np.load(f'{WK}/{NM}.npz'); K = Cams(pose); ix = {p: i for i, p in enumerate(K.P)}; CI = [ix[str(p)] for p in z['pids']]; N = len(CI); R5, RS, TL = .05, arg('--res', .02), .25; TOP = arg('--top', float(z['h1'])); TAU = arg('--tau', 14.)
W = Wall(z['a'], z['b'], z['n'], float(z['off']), float(z['z0']), 0., TOP)
if 'tab' in z.files: W.tab = z['tab']
L = W.L; HM = float(z['HM']); Pm, DF = z['Pm'], z['DF']
def disp(k, xx, hh):
    a, b = (xx - L / 2) / 30, (hh - HM) / 30; p = Pm[k]; f = [cv2.remap(DF[k, ..., c], (xx / 3).astype(np.float32), (hh / 3).astype(np.float32), cv2.INTER_LINEAR) for c in (0, 1)]; return p[0] + p[1] * a + p[2] * b + p[6] * a * a + p[7] * a * b + f[0], p[3] + p[4] * a + p[5] * b + p[6] * a * b + p[7] * b * b + f[1]
def points(k, xx, hh): dx, dh = disp(k, xx, hh); x, h = xx + dx, hh + dh; of = W.offat(xx); return np.stack([W.a[0] + W.n[0] * of + x * W.u[0], W.a[1] + W.n[1] * of + x * W.u[1], W.z0 + h], -1)
def grid(r): return np.meshgrid((np.arange(int(L / r)) + .5) * r, TOP - (np.arange(int(TOP / r)) + .5) * r)
if __name__ == '__main__':
    if '--autotop' in sys.argv:      # 난간 높이: 깊이 있는 사진에서 '하늘' 이 절반을 넘는 가장 낮은 높이 (0.1 m)
        tx, th = np.meshgrid(np.arange(1, L - 1, .5), np.arange(TOP - 1, 25, -.1)); q = [K.front(CI[k], points(k, tx, th), W.n, th) for k in range(N) if z['foot'][k][8:20].min() < .12]; q = [v[1] | (v[0] < -8) for v in q if v is not None]
        if q: f_ = np.median([v.mean(1) for v in q], 0); i_ = np.flatnonzero(f_ < .5); TOP = round(float(th[i_[0], 0]), 1) if len(i_) else TOP; W.h1 = TOP; print('난간 높이 (사진 · 깊이)', TOP)
    xx, hh = grid(R5); H, Wd = xx.shape; T = int(TL / R5); NH, NW = H // T, Wd // T; I = np.stack([K.warp(CI[k], points(k, xx, hh), cv2.INTER_AREA)[0] for k in range(N)]).astype(np.float32)
    tile = lambda m: m[:NH * T, :NW * T].reshape(NH, T, NW, T, *m.shape[2:]).mean((1, 3)); h1 = float(z['h1']); gy = np.clip(((h1 - (TOP - (np.arange(NH) + .5) * TL)) / .5).astype(int), 0, z['foot'].shape[1] - 1); gx = np.clip(((np.arange(NW) + .5) * TL / .5).astype(int), 0, z['foot'].shape[2] - 1); FT = z['foot'][:, gy][:, :, gx]; OC = z['occ'][:, gy][:, :, gx]; US = ~OC & (FT < np.maximum(arg('--fmul', 2.2) * np.where(OC, 9, FT).min(0), arg('--fmin', .06)))
    up = lambda m: cv2.resize(m.astype(np.float32), (Wd, H), interpolation=cv2.INTER_NEAREST); Uf = np.stack([up(u) for u in US])
    # 깊이로 본 가림: 벽보다 1.5 m 넘게 앞이거나 하늘 (0.25 m 칸, 한 칸 넓힘)
    xt, ht = np.meshgrid((np.arange(NW) + .5) * TL, TOP - (np.arange(NH) + .5) * TL); FO = np.zeros((N, NH, NW), bool); HD = np.zeros(N, bool)
    for k in range(N):
        q = K.front(CI[k], points(k, xt, ht), W.n, ht)
        if q is not None: HD[k] = True; FO[k] = cv2.dilate(((q[0] > arg('--front', 1.5) + .25 * np.maximum(0, ht - 12)) | (q[1] & ((xt < 1.5) | (xt > L - 1.5) | (ht > TOP - 3) | (ht < 25)))).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    anyo = cv2.dilate(FO[HD].any(0).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0 if HD.any() else np.zeros((NH, NW), bool); FO[~HD] |= anyo & HD.any() & (ht < 15) & ('--ownocc' not in sys.argv); US &= ~FO; US &= ~(z['fold'][:, None, :NW] if 'fold' in z.files else False); print(f'깊이 있는 사진 {HD.sum()}/{N}', flush=True); Uf = np.stack([up(u) for u in US])
    # 저주파 밝기 맞춤: 쓸 수 있는 사진들의 중앙 (로그) 에 사진마다 σ 2 m 로 맞춘다
    LG = np.log(np.maximum(I, 3)); sg = 2 / R5
    med = lambda A: np.nanmedian(np.where(Uf[..., None][:, ::5, ::5] > 0, A[:, ::5, ::5], np.nan), 0)
    import warnings; warnings.simplefilter('ignore'); LF = np.zeros((N, H, Wd, 3), np.float32); ds = 5; sm = lambda a: cv2.GaussianBlur(a, (0, 0), sg / ds)
    for it in range(3):
        m0 = np.nan_to_num(med(LG + LF))
        for k in range(N):
            d = m0 - (LG[k] + LF[k])[::ds, ::ds]; w = (Uf[k, ::ds, ::ds] > 0) & (np.abs(d - np.median(d[Uf[k, ::ds, ::ds] > 0], 0)).max(-1) < .5); num = np.stack([sm((d[..., c] * w).astype(np.float32)) for c in range(3)], -1); den = sm(w.astype(np.float32)); g = np.median(d[w], 0) if w.any() else 0; LF[k] += cv2.resize(((num + .05 * g) / (den[..., None] + .05)).astype(np.float32), (Wd, H), interpolation=cv2.INTER_LINEAR)
    J = np.exp(LG + LF); JB = np.stack([cv2.GaussianBlur(j, (0, 0), 1.5) for j in J]); print(f'펴기 · 밝기 {time.time() - t0:.0f}초', flush=True)
    DD = np.zeros((N, N, NH, NW), np.float32)
    for p in range(N):
        for q in range(p + 1, N): DD[p, q] = DD[q, p] = .5 * tile(np.abs(JB[p] - JB[q]).mean(-1)) + .5 * np.sqrt(tile(((JB[p] - JB[q]) ** 2).mean(-1))) * .8
    MD = np.nanmedian(np.where(Uf[..., None] > 0, J, np.nan), 0); OUTL = np.stack([tile((np.nan_to_num(MD - J[k]).max(-1) > 32).astype(np.float32)) for k in range(N)]); OUTL = np.clip(OUTL - np.where(US, OUTL, 9).min(0) - .04, 0, .5)   # 전선처럼 가는 것: 다른 사진들의 중앙과 크게 다른 화소의 몫
    ct = tile(np.abs(JB - JB.mean((1, 2), keepdims=True))[0].mean(-1)) * 0 + 1; DD3 = np.stack([[cv2.blur(DD[p, q], (3, 3)) for q in range(N)] for p in range(N)]); sup = np.zeros((N, NH, NW))
    for k in range(N): sup[k] = sum(((DD3[k, q] < TAU) & US[q]) for q in range(N) if q != k)
    sup = np.where(US, sup, 0); near = np.stack([np.where(US, DD3[k], 99).copy() if 0 else np.sort(np.where(US & (np.arange(N)[:, None, None] != k), DD3[k], 99), 0)[:2].mean(0) for k in range(N)])
    Dq = np.abs(np.array(z['D']) - W.off); Aq = np.array(z['A']); zc = np.array([K.C[i][2] for i in CI]) - W.z0; cs = np.stack([Dq[k] / np.sqrt(Dq[k] ** 2 + (xt - Aq[k]) ** 2 + (ht - zc[k]) ** 2) for k in range(N)]); D = np.maximum(FT, .03) / .05 + arg('--obl', 5.) * (1 - cs) + near / TAU * 2 + arg('--outl', 25.) * OUTL + np.where(sup >= 2, 0, np.where(sup == 1, 1.5, 8)) + np.where(US, 0, 60); D = D.astype(np.float32); lam, mu = arg('--lam', 1.1), arg('--mu', 3.)
    # 격자 min-sum 신념 전파
    def V(a, b): return None
    PD = DD.transpose(2, 3, 0, 1); Vh = lam * (PD[:, :-1] + PD[:, 1:]) + mu * (1 - np.eye(N)); Vv = lam * (PD[:-1] + PD[1:]) + mu * (1 - np.eye(N)); Vh, Vv = np.minimum(Vh, 45).astype(np.float32), np.minimum(Vv, 45).astype(np.float32); Dt = D.transpose(1, 2, 0); mL, mR, mU, mD = [np.zeros((NH, NW, N), np.float32) for _ in range(4)]
    for it in range(arg('--iters', 45)):
        S = Dt + mL + mR + mU + mD; f = lambda M, Vq: (lambda r: r - r.min(-1, keepdims=True))((M[..., :, None] + Vq).min(-2)); a = f((S - mR)[:, :-1], Vh); b = f((S - mL)[:, 1:], Vh); c = f((S - mD)[:-1], Vv); d = f((S - mU)[1:], Vv); q = .5; mL[:, 1:] = q * mL[:, 1:] + (1 - q) * a; mR[:, :-1] = q * mR[:, :-1] + (1 - q) * b; mU[1:] = q * mU[1:] + (1 - q) * c; mD[:-1] = q * mD[:-1] + (1 - q) * d
    lab = (Dt + mL + mR + mU + mD).argmin(-1); g = lambda A: np.take_along_axis(A, lab[None], 0)[0]; blank = (g(sup) < 1) | ~g(US); nc, cc, st, _ = cv2.connectedComponentsWithStats((blank & g(US)).astype(np.uint8), connectivity=4); small = np.isin(cc, np.flatnonzero(st[:, 4] <= 6)) & (cc > 0); blank &= ~small; nc, cc, st, _ = cv2.connectedComponentsWithStats((~blank).astype(np.uint8), connectivity=4); blank |= np.isin(cc, np.flatnonzero(st[:, 4] < 24)) & (cc > 0)
    VAL = ht < W.capat(xt) if W.tab is not None else np.ones_like(blank); blank |= ~VAL
    # 이음매 밝기 고르기: 같은 사진 안에서는 매끈하게, 이음매에서는 두 사진의 로그 색 차만큼 (벽 전체를 한 번에)
    from scipy import sparse; from scipy.sparse.linalg import lsqr
    TLg = np.stack([tile(np.log(np.maximum(JB[k], 3))) for k in range(N)]); id_ = np.arange(NH * NW).reshape(NH, NW); rows, rhs, wts = [], [], []
    for (a, b) in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1], np.s_[1:])):
        la, lb = lab[a].ravel(), lab[b].ravel(); ia, ib = id_[a].ravel(), id_[b].ravel(); ok_ = ~(blank[a] | blank[b]).ravel(); T2 = TLg.reshape(N, -1, 3); d = .5 * ((T2[lb, ia] - T2[la, ia]) + (T2[lb, ib] - T2[la, ib])); d = np.clip(d, -.7, .7); sm_ = la == lb; rows.append(np.c_[ia, ib][ok_]); rhs.append(np.where(sm_[:, None], 0, d)[ok_]); wts.append(np.where(sm_, 1., .8)[ok_])
    rows, rhs, wts = np.concatenate(rows), np.concatenate(rhs), np.concatenate(wts); ne = len(rows); AA = sparse.vstack([sparse.csr_matrix((np.r_[wts, -wts], (np.r_[np.arange(ne)] .tolist() * 2, np.r_[rows[:, 0], rows[:, 1]])), (ne, NH * NW)), sparse.identity(NH * NW) * .04]); GL = np.stack([lsqr(AA, np.r_[rhs[:, c] * wts, np.zeros(NH * NW)], iter_lim=600)[0] for c in range(3)], -1).reshape(NH, NW, 3).astype(np.float32)
    # 이음매 밀림 고르기: 이음매마다 양쪽 사진을 2.5 cm 로 펴 밀림을 재고, 사진 안에서는 매끈하고 이음매에서는 그만큼 벌어지는 변위를 벽 전체에서 푼다
    GD = np.zeros((NH, NW, 2), np.float32); gry = lambda im: cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), 1.2).astype(np.float32); r5 = .025; wn, sn = int(.6 / r5), int(.35 / r5)
    def ext(F, k):
        mk = ((lab == k) & ~blank).astype(np.float32); G = lambda a, q: cv2.GaussianBlur(a.astype(np.float32), (0, 0), q); dn = G(mk, 1.2) + 1e-4 * G(mk, 6) + 1e-9; return np.stack([(G(F[..., c] * mk, 1.2) + 1e-4 * G(F[..., c] * mk, 6)) / dn for c in range(F.shape[-1])], -1)
    def gdat(k, x, h): t = EX[k]; return cv2.remap(t, (x / TL - .5).astype(np.float32), ((TOP - h) / TL - .5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    for rnd in range(arg('--seamfix', 3)):
        EX = {k: ext(GD, k) for k in np.unique(lab[~blank])}; M_, seen, before = [], set(), []
        for dy, dx in ((0, 1), (1, 0)):
            a, b = lab[:NH - dy, :NW - dx], lab[dy:, dx:]; m = (a != b) & ~blank[:NH - dy, :NW - dx] & ~blank[dy:, dx:]
            for y, x in zip(*np.nonzero(m)):
                ky = (y // 3, x // 3, min(a[y, x], b[y, x]), max(a[y, x], b[y, x]))
                if ky in seen: continue
                seen.add(ky); cx, ch = (x + .5 + dx / 2) * TL, TOP - (y + .5 + dy / 2) * TL
                if cx < 1 or cx > L - 1 or ch > TOP - 1 or ch < 1: continue
                gx_, gh_ = np.meshgrid(cx + (np.arange(-wn - sn, wn + sn) + .5) * r5, ch - (np.arange(-wn - sn, wn + sn) + .5) * r5); im = []
                for k in (a[y, x], b[y, x]): g_ = gdat(k, gx_, gh_); im.append(gry(K.warp(CI[k], points(k, gx_ + g_[..., 0], gh_ + g_[..., 1]))[0]))
                t = im[0][sn:-sn, sn:-sn]
                if t.std() < 6: continue
                c = cv2.matchTemplate(im[1], t, cv2.TM_CCOEFF_NORMED); _, v, _, (mx, my) = cv2.minMaxLoc(c)
                if v < .65 or mx in (0, 2 * sn) or my in (0, 2 * sn): continue
                fx = .5 * (c[my, mx - 1] - c[my, mx + 1]) / (c[my, mx - 1] - 2 * v + c[my, mx + 1] - 1e-9); fy = .5 * (c[my - 1, mx] - c[my + 1, mx]) / (c[my - 1, mx] - 2 * v + c[my + 1, mx] - 1e-9); px_, py_ = c.max(0).copy(), c.max(1).copy(); px_[max(0, mx - 3):mx + 4] = -1; py_[max(0, my - 3):my + 4] = -1; M_.append((y, x, dy, dx, (mx - sn + fx) * r5, -(my - sn + fy) * r5, v - px_.max(), v - py_.max(), v)); before.append(np.hypot(mx - sn, my - sn) * r5)
        if len(M_) < 5: break
        M_ = np.array(M_); y, x, dy, dx = M_[:, :4].astype(int).T; ia, ib = id_[y, x], id_[y + dy, x + dx]; hz = np.r_[np.c_[id_[:, :-1].ravel(), id_[:, 1:].ravel()], np.c_[id_[:-1].ravel(), id_[1:].ravel()]]; sm_ = lab.ravel()[hz[:, 0]] == lab.ravel()[hz[:, 1]]; hz = hz[sm_]; ns = len(hz)
        for c in (0, 1):
            wm = np.clip(M_[:, 8] - .5, .1, .5) * 6 * np.where(M_[:, 6 + c] < .02, .1, 1); res = M_[:, 4 + c]; wr = np.ones(len(res))
            for _ in range(4): ww = np.r_[np.full(ns, 3.), wm * wr]; rw = np.r_[hz, np.c_[ia, ib]]; AA = sparse.vstack([sparse.csr_matrix((np.r_[-ww, ww], (np.tile(np.arange(len(ww)), 2), np.r_[rw[:, 0], rw[:, 1]])), (len(ww), NH * NW)), sparse.identity(NH * NW) * .05]); q = lsqr(AA, np.r_[np.zeros(ns), res * wm * wr, -.05 * GD[..., c].ravel()], iter_lim=500)[0]; wr = np.sqrt(np.minimum(1, .05 / np.maximum(np.abs(res - q[ib] + q[ia]), 1e-9)))
            GD[..., c] += q.reshape(NH, NW).astype(np.float32)
        print(f'이음매 {rnd + 1}: 창 {len(M_)} · 밀림 중앙 {np.median(before):.3f} · 90 % {np.percentile(before, 90):.3f} m · 변위 최대 {np.abs(GD).max():.2f} · {time.time() - t0:.0f}초', flush=True)
    EX = {k: ext(GD, k) for k in np.unique(lab[~blank])}
    print(f'고르기 {time.time() - t0:.0f}초 · 쓴 사진 {np.bincount(lab[~blank], minlength=N).tolist()} · 빈 칸 {blank.mean():.3f}', flush=True)
    # 굽기 (원본에서 한 번에 보간)
    X2, H2 = grid(RS); h2, w2 = X2.shape; Lb = cv2.resize(lab.astype(np.uint8), (w2, h2), interpolation=0); BL = cv2.resize(blank.astype(np.uint8), (w2, h2), interpolation=0) > 0; acc = np.zeros((h2, w2, 3), np.float32); ws = np.zeros((h2, w2), np.float32); hard = np.zeros((h2, w2, 3), np.uint8)
    for k in range(N):
        m = Lb == k
        if not m.any(): continue
        w = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .03 / RS); w[w < .02] = 0; ys, xs = np.nonzero(w); sl = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1)); g_ = gdat(k, X2[sl], H2[sl]) if k in EX else np.zeros(X2[sl].shape + (2,)); c, _ = K.warp(CI[k], points(k, X2[sl] + g_[..., 0], H2[sl] + g_[..., 1]), cv2.INTER_CUBIC); mk = ((lab == k) & ~blank).astype(np.float32); gw = cv2.GaussianBlur(mk, (0, 0), 1.2) + 1e-4 * cv2.GaussianBlur(mk, (0, 0), 6) + 1e-9; gk = np.stack([(cv2.GaussianBlur(GL[..., c] * mk, (0, 0), 1.2) + 1e-4 * cv2.GaussianBlur(GL[..., c] * mk, (0, 0), 6)) / gw for c in range(3)], -1); lf = np.exp((cv2.resize(LF[k], (w2, h2), interpolation=cv2.INTER_LINEAR) + cv2.resize(gk, (w2, h2), interpolation=cv2.INTER_LINEAR))[sl]) if arg('--color', 1) else 1; acc[sl] += c.astype(np.float32) * lf * w[sl][..., None]; ws[sl] += w[sl]
    out = np.clip(acc / np.maximum(ws, 1e-6)[..., None] + .5, 0, 255).astype(np.uint8); cv2.imwrite(f'{OUT}/{NM}.png', np.dstack([out, np.where(BL, 0, 255).astype(np.uint8)])); cv2.imwrite(f'{OUT}/{NM}_src.png', np.where(blank, 0, lab + 1).astype(np.uint8)); np.save(f'{OUT}/{NM}_px.npy', g(FT).astype(np.float32)); np.savez(f'{WK}/{NM}_lab.npz', lab=lab, blank=blank, sup=sup, valid=VAL, GD=GD, LF=LF[:, ::ds, ::ds])
    m3 = (TOP - (np.arange(NH) + .5) * TL) > 3; px = g(FT)[m3[:, None] & ~blank]; js = dict(tower_wall=NM, m_per_px=RS, width_m=round(L, 3), bottom_m=0., top_m=TOP, ground_z=W.z0, left=(W.a + W.n * W.off).tolist(), right=(W.a + W.u * L + W.n * W.off).tolist(), outward=W.n.tolist(), photos=[str(p) for p in z['pids']], filled_above_3m=round(float((~blank & VAL)[m3].sum() / VAL[m3].sum()), 4), source_px_m=dict(p10=round(float(np.percentile(px, 10)), 3), median=round(float(np.median(px)), 3), p90=round(float(np.percentile(px, 90)), 3)), pose=os.path.abspath(pose)); json.dump(js, open(f'{OUT}/{NM}.json', 'w'), ensure_ascii=False, indent=1); print({k: js[k] for k in ('filled_above_3m', 'source_px_m')}, f'{time.time() - t0:.0f}초')
