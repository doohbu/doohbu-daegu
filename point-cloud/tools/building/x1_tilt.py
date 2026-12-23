"""사진마다 기울기를 1–15층 층 줄로. x1_tilt.py <동> <입력 자세> <출력 자세>"""
from e1_ortho import *; import sba; PXT = 30; H = int(1.05 * PXT); M = int(1.0 * PXT)
def prof(a):
    p, q, c, t, n, sc, d0, zt = a; S = np.arange(sc - 1.2, sc + 1.2, 1 / 20); Z = np.arange(zt, 3.5, -1 / PXT); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d0; W[..., 2] = Z[:, None]; D = ((W - np.array(q[1:4])) @ RW(q).T).reshape(-1, 3); m = np.abs(D).argmax(1); f = np.where(m == 2, np.where(D[:, 2] > 0, 4, 5), np.where(m == 1, np.where(D[:, 1] > 0, 0, 2), np.where(D[:, 0] > 0, 1, 3))); o = np.zeros(len(D), np.float32)
    for i in np.unique(f): k = np.flatnonzero(f == i); E = D[k] @ AN[i][1].T; g = gray(p, AN[i][0]); u = (E[:, 0]/E[:, 2]*1024+1023.5).astype(np.float32); v = (E[:, 1]/E[:, 2]*1024+1023.5).astype(np.float32); m_ = len(u); pd = (-m_) % 2000; o[k] = cv2.remap(np.asarray(g), np.pad(u, (0, pd)).reshape(-1, 2000), np.pad(v, (0, pd)).reshape(-1, 2000), cv2.INTER_LINEAR).ravel()[:m_]
    y = np.median(o.reshape(W.shape[:2]), 1); return np.gradient(cv2.GaussianBlur(y[:, None], (0, 0), 1.6)[:, 0])
if __name__ == '__main__':
    k, pin, pout = sys.argv[1:4]; P = load_poses(pin); c, t, n = side(k, 'S'); T = json.load(open(B + 'walls.json'))['towers'][k]; L = np.array([z for z, m in zip(T['floor_lines_z'], T['floor_lines_measured']) if m]); low = L[L < 39]; zt = 42.; ST = []
    for a in T['walls']:
        if a['kind'] == 'panel' and a['face'] == 'S' and not a.get('tower_front') and a['width_m'] > 4: q = [np.array(a['corners'][i][:2]) - c for i in (0, 1)]; s0, s1 = q[0] @ t, q[1] @ t; ST += [(float(s), float(q[0] @ n)) for s in np.linspace(s0 + 2, s1 - 2, max(1, int((s1 - s0) / 4)))]
    J = [(p, j) for j, (sc, d) in enumerate(ST) for sp, dp, p in choose(k, P, 'S', d, 'all', sc, sc) if abs(sp - sc) < 1.1 * dp and dp > 10]; W0 = dict(P); w = {p: np.zeros(2) for p in P}; lines = low.copy(); ix = lambda z: int(round((zt - z) * PXT))
    with ProcessPoolExecutor(NW) as ex:
        for it in range(4):
            Y = list(ex.map(prof, [(p, P[p], c, t, n, *ST[j], zt) for p, j in J], chunksize=8)); unit = lambda x: x / (np.linalg.norm(x) + 1e-6); ref = {}
            for j in range(len(ST)): ref[j] = [unit(y[ix(z)-H:ix(z)+H+1]) for (p, jj), y in zip(J, Y) if jj == j and not held(p) for z in lines if ix(z)-H >= 0 and ix(z)+H+1 <= len(y)]; ref[j] = np.mean(ref[j], 0) if ref[j] else None
            O_ = {}
            for (p, j), y in zip(J, Y):
                if ref[j] is None: continue
                for i, z in enumerate(lines):
                    x = y[ix(z)-H-M:ix(z)+H+M+1]
                    if ix(z)-H-M < 0 or len(x) != 2*(H+M)+1: continue
                    cc = np.array([ref[j] @ x[a:a+2*H+1] / (np.linalg.norm(x[a:a+2*H+1]) * np.linalg.norm(ref[j]) + 1e-6) for a in range(2*M+1)]); a = cc.argmax(); cc[a] > .6 and 0 < a < 2*M and O_.setdefault(p, []).append((j, i, -(a - M) / PXT))
            new = {}
            for p, o in O_.items():
                if len(o) < 6: continue
                o = np.array(o); X = np.array([[*(c + t * ST[int(j)][0] + n * ST[int(j)][1]), lines[int(i)]] for j, i, _ in o]); C = np.array(P[p][1:4]); v = X - C; sh = o[:, 2]
                def app(q): vv = v @ sba.rodr([q[0], q[1], 0]).T; lam = (v[:, :2] @ n) / (vv[:, :2] @ n); return C[2] + lam * vv[:, 2] - X[:, 2]
                q = np.zeros(2)
                for _ in range(15):
                    r = app(q) - sh; Jc = np.stack([(app(q + e) - app(q - e)) / 2e-4 for e in (np.array([1e-4, 0]), np.array([0, 1e-4]))], 1); ww = 1 / (1 + (r / .12) ** 2); pr = 1 / math.radians(.5) ** 2 * .1 ** 2; A = (Jc * ww[:, None]).T @ Jc + pr * np.eye(2); q = q + np.linalg.solve(A, -(Jc * ww[:, None]).T @ r - pr * (q + w[p]))
                new[p] = (q, r, len(o))
            for p, (q, r, m) in new.items(): w[p] = w[p] + q; R_ = RW(P[p]) @ sba.rodr([q[0], q[1], 0]); P[p] = (*P[p][:4], R_)
            dl = [[] for _ in lines]; [dl[int(i)].append(r_) for p, (q, r, m) in new.items() if not held(p) for (j, i, _), r_ in zip(O_[p], -r)]; lines = lines + np.array([np.median(x) if len(x) > 8 else 0 for x in dl]); al = np.concatenate([[x[2] for x in O_[p]] for p in new]); print(it, '사진', len(new), '줄 어긋남 |중앙| %.3f 90%% %.3f' % (np.median(abs(al)), np.percentile(abs(al), 90)), '줄 바뀜', np.round(lines - low, 2)[[0, len(low)//2, -1]].tolist(), flush=True)
    for p in P: P[p] = P[p] if len(P[p]) > 4 else (*P[p], Rz(P[p][0]).T)
    a = {p: float(np.degrees(np.linalg.norm(w[p]))) for p in new}; print('고친 사진', len(a), '확인 쪽', sum(map(held, a)), '크기 중앙 %.2f° 90%% %.2f 최대 %.2f' % (np.median(list(a.values())), np.percentile(list(a.values()), 90), max(a.values())), '1.5° 넘음', {p[:6]: round(v, 2) for p, v in a.items() if v > 1.5}); print({p[:4]: round(a[p], 2) for p in a if p[:4] in ('0exh', 'ZAJK', 'KKXB', 'Tzxa')}); np.savez(pout, ids=np.array(list(P)), pose=np.array([P[p][:4] for p in P], float), R=np.stack([P[p][4] for p in P])); json.dump(dict(lines=lines.tolist(), tilt=a), open(pout.replace('.npz', '.json'), 'w'))
