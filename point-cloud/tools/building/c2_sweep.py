"""벽을 따라 깊이 훑기 (사진 일치도). c2_sweep.py <동> <자세> <면 S|N|E|W> <출력.npz> [무리 0|1|2|held|all] [z0 z1]
면 좌표: s = 벽을 따라 (바깥에서 볼 때 왼→오른쪽), d = 바깥으로 (동 틀 원점에서). 창 0.6 m × 높이 전체의 쌍별 상관 평균"""
from flib import *; from v1_front import AX; import cv2, time; from concurrent.futures import ProcessPoolExecutor
def side(k, f): c, u, w = frame(k); n = dict(S=-w, N=w, E=u, W=-u)[f]; return c, np.array([-n[1], n[0]]), n     # s 방향 = 바깥에서 볼 때 오른쪽
_I = {}; OB = float(os.environ.get('OB', '1.5'))      # 비스듬함 한도 (옆 ÷ 거리)
import gray as GM
def gray(p, f): return GM.get(p, f)
AN = list(AX.items())
def grab(p, q, W):
    """세계 점 (H,L,3) → 밝기 (H,L)"""
    D = ((W - np.array(q[1:4])) @ RW(q).T).reshape(-1, 3); a = np.abs(D); m = a.argmax(1); f = np.where(m == 2, np.where(D[:, 2] > 0, 4, 5), np.where(m == 1, np.where(D[:, 1] > 0, 0, 2), np.where(D[:, 0] > 0, 1, 3))); o = np.zeros(len(D), np.float32)
    for i in np.unique(f):
        k = np.flatnonzero(f == i); E = D[k] @ AN[i][1].T; g = gray(p, AN[i][0]); s = g.shape[0] / 2; u = (E[:, 0] / E[:, 2] * s + s - .5).astype(np.float32); v = (E[:, 1] / E[:, 2] * s + s - .5).astype(np.float32); n = len(u); pad = (-n) % 2000; o[k] = cv2.remap(g, np.pad(u, (0, pad)).reshape(-1, 2000), np.pad(v, (0, pad)).reshape(-1, 2000), cv2.INTER_LINEAR).ravel()[:n]
    return o.reshape(W.shape[:2])
def choose(k, P, f, d0, grp, s0, s1, m=14):
    c, t, n = side(k, f); C = []
    for p, q in P.items():
        if grp == 'held' and not held(p) or grp in ('0', '1', '2', 'fit') and held(p): continue
        x = np.array(q[1:3]) - c; d = x @ n - d0; s = x @ t
        if 9 < d < 48 and s0 - 25 < s < s1 + 25: C.append((s, d, p))
    C.sort()
    if grp in ('0', '1', '2'): C = C[int(grp)::3]
    return C
def chunk(a):
    k, q_, f, d0, C, s0, s1, ds, z0, z1, win = a; c, t, n = side(k, f); st = .05; S = np.arange(s0 - win, s1 + win, st); Z = np.arange(z0, z1, .15); hw = int(round(win / 2 / st)); out = np.full((len(ds), len(S)), np.nan, np.float32); cnt = np.zeros((len(ds), len(S)), np.int16); box = lambda x: cv2.blur(x[None].astype(np.float64), (2 * hw + 1, 1), borderType=cv2.BORDER_REFLECT)[0]
    for j, d in enumerate(ds):
        W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * (d0 + d); W[..., 2] = Z[:, None]; A = np.zeros((len(Z), len(S))); B2 = np.zeros(len(S)); N_ = np.zeros(len(S))
        for sp, dp, p in C:
            ok = np.abs(S - sp) < OB * dp
            if ok.sum() < 20: continue
            i = np.flatnonzero(ok); i0, i1 = i[0], i[-1] + 1; g = grab(p, q_[p], W[:, i0:i1]).astype(np.float64); m = box(g.mean(0)); v = np.sqrt(np.maximum(box((g ** 2).mean(0)) - m ** 2, 4.)); g = (g - m) / v; A[:, i0:i1] += g; B2[i0:i1] += (g ** 2).mean(0); N_[i0:i1] += 1
        num = box((A ** 2).mean(0) - B2); den = N_ * (N_ - 1); out[j] = np.where(N_ >= 3, num / np.maximum(den, 1), np.nan); cnt[j] = N_
    e = int(round(win / st)); return S[e:-e], out[:, e:-e], cnt[0, e:-e]
def sweep(k, P, f, d0, grp, s0, s1, ds, z0=8., z1=28., win=.6, ex=None, maxn=12):
    C = choose(k, P, f, d0, grp, s0, s1)
    if len(C) > maxn: C = [C[i] for i in np.linspace(0, len(C) - 1, maxn).round().astype(int)]
    b = np.linspace(s0, s1, 7); J = [(k, P, f, d0, C, b[i], b[i + 1], ds, z0, z1, win) for i in range(6)]; r = list((ex.map if ex else map)(chunk, J)); return np.concatenate([x[0] for x in r]), np.concatenate([x[1] for x in r], 1), np.concatenate([x[2] for x in r]), [c[2] for c in C]
if __name__ == '__main__':
    k, pp, f, out = sys.argv[1:5]; grp = sys.argv[5] if len(sys.argv) > 5 else 'fit'; z = tuple(map(float, sys.argv[6:8])) or (8., 28.); P = load_poses(pp); c, t, n = side(k, f); r = V[k] - c; s0, s1 = (r @ t).min() - 1.5, (r @ t).max() + 1.5; d0 = dict(S=10.7, N=1.5, E=40.7, W=40.0).get(f) if k == '203' else (r @ n).max(); t0 = time.time(); ds = np.arange(-2.6, 2.61, .1)
    with ProcessPoolExecutor(NW) as ex: S, Q, cn, ids = sweep(k, P, f, d0, grp, s0, s1, ds, *z, ex=ex)
    np.savez(out, S=S, d=d0 + ds, Q=Q, n=cn, ids=np.array(ids)); print(k, f, grp, '파노라마', len(ids), '최고 상관 중앙 %.2f' % np.nanmedian(np.nanmax(Q, 0)), '%.0f초' % (time.time() - t0))
