"""동 틀: u = 긴 축 (동쪽), w = 그 왼쪽 (북쪽), 원점 = 윤곽 중심"""
from clib import *
KS = sorted(V)
def frame(k): r = V[k]; e = np.roll(r, -1, 0) - r; L = np.hypot(*e.T); i = L.argmax(); u = e[i] / L[i]; u = u if u[0] > 0 else -u; return r.mean(0), u, np.array([-u[1], u[0]])
def pts(k, P, side=None):
    """그 동의 벽 점을 동 틀로. side: 'fit' 잰 쪽 / 'held' 확인 쪽. → (u,w,z), 법선(u,w), 파노라마 번호, 목록"""
    c, u, w = frame(k); X, N, I, ids = [], [], [], []
    for p, q in P.items():
        if side == 'fit' and held(p) or side == 'held' and not held(p): continue
        z = np.load(WK + 'cache/' + p + '.npz'); m = z['t'] == KS.index(k)
        if m.sum() < 200: continue
        W = world(z['X'][m].astype(float), q); n = z['N'][m] @ RW(q); X.append(np.c_[(W[:, :2] - c) @ u, (W[:, :2] - c) @ w, W[:, 2]]); N.append(np.c_[n[:, :2] @ u, n[:, :2] @ w]); I.append(np.full(len(W), len(ids))); ids.append(p)
    return np.vstack(X), np.vstack(N), np.concatenate(I), ids
