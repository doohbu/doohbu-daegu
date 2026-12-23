"""벽 타일 어긋남 → 구면 묶음 조정. b3_tiles.py <시험 동> <처음 자세> <출력 자세> [되풀이]. 출력 자세 = (방향, 동, 북, 위, 회전행렬 9) — 작은 기울기까지"""
from flib import *; from v1_front import AX; import cv2, sba, time; from concurrent.futures import ProcessPoolExecutor; from collections import defaultdict
K = sys.argv[1]; SG_ = float(os.environ.get('SG', '.5')); TS, TZ, ST, MG = 3., 4., .05, 14; AN = list(AX.items()); _I = {}
import gray as GM
def gray(p, f): return GM.get(p, f)
def look(p, Rw, C, W):
    D = ((W - C) @ Rw.T).reshape(-1, 3); m = np.abs(D).argmax(1); f = np.where(m == 2, np.where(D[:, 2] > 0, 4, 5), np.where(m == 1, np.where(D[:, 1] > 0, 0, 2), np.where(D[:, 0] > 0, 1, 3))); o = np.zeros(len(D), np.float32)
    for i in np.unique(f): k = np.flatnonzero(f == i); E = D[k] @ AN[i][1].T; g = gray(p, AN[i][0]); s = g.shape[0] / 2; o[k] = cv2.remap(g, (E[:, 0] / E[:, 2] * s + s - .5).astype(np.float32)[:, None], (E[:, 1] / E[:, 2] * s + s - .5).astype(np.float32)[:, None], cv2.INTER_LINEAR).ravel()
    return o.reshape(W.shape[:2])
def tiles(P, ids, fit):
    """메시 점으로 타일 자리와 보이는 파노라마. → [(동, 면, 중심, t, n, {pano})]"""
    A = defaultdict(list)
    for p in ids:
        z = np.load(WK + 'cache/' + p + '.npz'); W = world(z['X'].astype(float), P[p]); N = z['N'] @ Rz(P[p][0]).T
        for ti in np.unique(z['t']):
            k = KS[ti]; c, u, w = FRM[k]; m = z['t'] == ti; X, n = W[m], N[m]
            for f, nr in (('S', -w), ('N', w), ('E', u), ('W', -u)):
                t = np.array([-nr[1], nr[0]]); g = (n[:, :2] @ nr > .9) & (X[:, 2] > 5) & (X[:, 2] < 45); 
                if g.sum() < 50: continue
                q = X[g]; s = (q[:, :2] - c) @ t; d = (q[:, :2] - c) @ nr; key = np.c_[np.floor(s / TS), np.floor(q[:, 2] / TZ)].astype(int); uq, inv, cn = np.unique(key, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel(); o = np.argsort(inv, kind='stable'); sp = np.split(d[o], np.cumsum(cn)[:-1])
                for (a, b), v in zip(uq, sp): len(v) >= 25 and np.subtract(*np.percentile(v, [80, 20])) < .5 and A[k, f, a, b].append((p, float(np.median(v))))
    out = []
    for (k, f, a, b), L in A.items():
        F_ = [d for p, d in L if p in fit]
        if len(F_) < 3: continue
        d = np.median(F_); c, u, w = FRM[k]; nr = dict(S=-w, N=w, E=u, W=-u)[f]; t = np.array([-nr[1], nr[0]]); ps = [p for p, e in L if abs(e - d) < .7]; ps = ps if k == K else sorted([p for p in ps if not held(p)], key=lambda p: np.linalg.norm(P[p][1:3] - (c + t * (a + .5) * TS + nr * d)))[:7] + sorted([p for p in ps if held(p)], key=lambda p: np.linalg.norm(P[p][1:3] - (c + t * (a + .5) * TS + nr * d)))[:5]; out.append((k, f, np.r_[c + t * (a + .5) * TS + nr * d, (b + .5) * TZ], t, nr, ps))
    return out
def shift(a, b):
    m = MG; r = cv2.matchTemplate(a, b[m:-m, m:-m], cv2.TM_CCOEFF_NORMED); i, j = np.unravel_index(r.argmax(), r.shape); q = lambda l, c, h: 0 if l + h - 2 * c == 0 else .5 * (l - h) / (l - 2 * c + h)
    if not (0 < i < 2 * m and 0 < j < 2 * m): return None
    return (j + q(r[i, j-1], r[i, j], r[i, j+1]) - m) * ST, -(i + q(r[i-1, j], r[i, j], r[i+1, j]) - m) * ST, float(r[i, j])
def work(a):
    tl, PR = a; out = []
    for j, (k, f, X, t, n, ps) in tl:
        H, L = int(TZ / ST) + 2 * MG, int(TS / ST) + 2 * MG; s = (np.arange(L) - (L - 1) / 2) * ST; z = -(np.arange(H) - (H - 1) / 2) * ST; W = np.zeros((H, L, 3)); W[..., :2] = X[:2] + t * s[None, :, None]; W[..., 2] = X[2] + z[:, None]; o = {}
        for p in ps:
            Rw, C = PR[p]; v = C[:2] - X[:2]; e = np.linalg.norm(v)
            if v @ n < .42 * e or e > 55: continue
            g = look(p, Rw, C, W); g = g - cv2.GaussianBlur(g, (0, 0), 15); o[p] = (g / (g.std() + 2)).astype(np.float32)
        fp = [p for p in o if not held(p)]
        if len(fp) < 3: continue
        ref = np.median([o[p] for p in fp], 0).astype(np.float32); h = lambda x, s_: cv2.warpAffine(x, np.float32([[1, 0, s_[0] / ST], [0, 1, -s_[1] / ST]]), x.shape[::-1], borderMode=cv2.BORDER_REFLECT)
        for _ in range(3): sh = {p: shift(ref, o[p]) for p in o}; G = [h(o[p], sh[p]) for p in fp if sh[p] and sh[p][2] > .45]; ref = np.mean(G, 0).astype(np.float32) if len(G) > 2 else ref
        for p, s_ in sh.items():
            if s_ and s_[2] > .6: Rw, C = PR[p]; b = Rw @ (np.r_[X[:2] - t * s_[0], X[2] - s_[1]] - C); out.append((j, p, *(b / np.linalg.norm(b)), s_[2]))
    return out
if __name__ == '__main__':
    t0 = time.time(); FRM = {k: frame(k) for k in V}; z = np.load(sys.argv[2], allow_pickle=True); P = {str(p): q for p, q in zip(z['ids'], z['pose'])}; ids = [p for p in P if os.path.exists(WK + 'cache/' + p + '.npz')]; fit = {p for p in ids if not held(p)}; TL = tiles(P, ids, fit); print('타일', len(TL), '동별', {k: sum(t[0] == k for t in TL) for k in KS}, '%.0f초' % (time.time() - t0), flush=True)
    PR = {p: ((z['R'][i] if 'R' in z.files else Rz(P[p][0]).T), np.array(P[p][1:4], float)) for i, p in enumerate(map(str, z['ids'])) if p in ids}; TM = [(t[2].copy(),) for t in TL]
    CP = {p: PR[p][1].copy() for p in PR}
    with ProcessPoolExecutor(NW) as ex:
        for it in range(int(sys.argv[4]) if len(sys.argv) > 4 else 2):
            E = list(enumerate(TL)); E.sort(key=lambda t: (t[1][0], t[1][1])); cs = [(E[i:i + 12], {p: PR[p] for _, t in E[i:i + 12] for p in t[5]}) for i in range(0, len(E), 12)]; O_ = [o for r in ex.map(work, cs) for o in r]; print(it, '관측', len(O_), '%.0f초' % (time.time() - t0), flush=True)
            # 잰 쪽 묶음 조정
            fo = [o for o in O_ if o[1] in fit]; tj, cn = np.unique([o[0] for o in fo], return_counts=True); good = set(tj[cn >= 3]); fo = [o for o in fo if o[0] in good]; fp = sorted({o[1] for o in fo}); pi = {j: i for i, j in enumerate(sorted(good))}; ci = np.array([fp.index(o[1]) for o in fo]); pj = np.array([pi[o[0]] for o in fo]); b = np.array([o[2:5] for o in fo]); Rs = np.stack([PR[p][0] for p in fp]); Cs = np.stack([PR[p][1] for p in fp]); X = sba.triang(Rs, Cs, ci, pj, b, np.ones(len(ci)), len(pi)); sC = np.tile([SG_, SG_, .4], (len(fp), 1)); C00 = np.stack([CP[p] for p in fp])
            Rn, Cn, Xn, e, _ = sba.solve(Rs, Cs, X, ci, pj, b, C00, sC, .3, np.stack([np.eye(3)] * len(fp)), 1.5, 40, XP=(np.array([TM[j][0] for j in sorted(good)]), np.array([np.r_[TL[j][4], 0] for j in sorted(good)]), .2)); r = np.hypot(*e.T); print('   타일 − 메시 벽 (법선) 중앙 %+.3f |중앙| %.3f m' % (lambda v: (np.median(v), np.median(abs(v))))(np.array([(Xn[i] - TM[j][0])[:2] @ TL[j][4] for j, i in pi.items()]))); print('   잰 쪽', len(fp), '타일', len(pi), '잔차 px 중앙 %.2f 90%% %.2f' % (np.median(r), np.percentile(r, 90)), '자리 바뀜 중앙 %.2f m 높이 %.2f' % (np.median(np.linalg.norm((Cn - Cs)[:, :2], axis=1)), np.median(np.abs((Cn - Cs)[:, 2]))), '기울기 중앙 %.2f°' % np.median(np.degrees(np.arccos(np.clip(Rn[:, 2, 2], -1, 1)))), flush=True)
            for p, a, c in zip(fp, Rn, Cn): PR[p] = (a, c)
            for j, i in pi.items():
                if np.linalg.norm(Xn[i] - TL[j][2]) < 1.2: TL[j] = (*TL[j][:2], TL[j][2] + TL[j][4][[0, 1]].dot((Xn[i] - TL[j][2])[:2]) * np.r_[TL[j][4], 0], *TL[j][3:])
            # 확인 쪽: 시험 동 타일을 빼고 뒤교회
            ok = []; er = []
            for p in {o[1] for o in O_} - fit:
                q = [o for o in O_ if o[1] == p and o[0] in pi and TL[o[0]][0] != K]
                if len(q) < 6: continue
                Rp, Cp = PR[p]; Y = Xn[[pi[o[0]] for o in q]]; b = np.array([o[2:5] for o in q]); T_ = sba.tang(b)
                for _ in range(15):
                    D = (Y - Cp) @ Rp.T; r_ = np.linalg.norm(D, axis=1); y = D / r_[:, None]; ee = 1024 * np.einsum('nij,nj->ni', T_, y); w = 1 / (1 + (ee ** 2).sum(1) / 4); Pm = 1024 * np.einsum('nij,njk->nik', T_, (np.eye(3) - y[:, :, None] * y[:, None]) / r_[:, None, None]); J = np.concatenate([-np.einsum('nij,njk->nik', Pm, sba.skew(D)), -np.einsum('nij,jk->nik', Pm, Rp)], 2); A = np.einsum('n,nji,njk->ik', w, J, J) + np.diag([(1 / math.radians(.3)) ** 2] * 3 + [(1 / (2 * SG_)) ** 2] * 3); g = -np.einsum('n,nji,nj->i', w, J, ee); d = np.linalg.solve(A, g); Rp = sba.rodr(d[:3]) @ Rp; Cp = Cp + d[3:]
                PR[p] = (Rp, Cp); ok.append(p); er.append(np.median(np.hypot(*ee.T)))
            print('   확인 쪽', len(ok), '잔차 px 중앙 %.2f' % (np.median(er) if er else np.nan), '%.0f초' % (time.time() - t0), flush=True)
    zz = np.mean([PR[p][0][2] for p in fp], 0); print('잰 쪽 공통 기울기° (동, 북)', np.degrees(zz[:2]).round(2))
    use = [p for p in PR if p in fp or p in ok]; q = [[math.degrees(math.atan2(PR[p][0][1, 0], PR[p][0][1, 1])), *PR[p][1]] for p in use]; np.savez(sys.argv[3], ids=np.array(use), pose=np.array(q), R=np.stack([PR[p][0] for p in use])); np.savez(WK + 'ba/tiles_' + os.path.basename(sys.argv[3]), X=Xn, k=np.array([TL[j][0] for j in pi]), f=np.array([TL[j][1] for j in pi])); print('저장', len(use), '확인 쪽', sum(map(held, use)))
