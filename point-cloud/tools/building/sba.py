"""구면 묶음 조정 (청림동 height-eval/tools/ba.py 사본, 잔차 단위 = 각 x 1024 px)"""
import math, numpy as np
F = 1024.
def rodr(w):
    w = np.asarray(w, float); t = np.linalg.norm(w)
    if t < 1e-12: return np.eye(3)
    k = w / t; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]]); return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K
def tang(b):
    h = np.where(np.abs(b[:, 2:3]) < .9, [[0, 0, 1.]], [[1., 0, 0]]); u = np.cross(h, b); u /= np.linalg.norm(u, axis=1, keepdims=True)
    return np.stack([u, np.cross(b, u)], 1)          # (N,2,3)
def acc(idx, val, n):
    v = val.reshape(len(val), -1); return np.stack([np.bincount(idx, v[:, j], n) for j in range(v.shape[1])], 1).reshape((n,) + val.shape[1:])
def skew(v):
    z = np.zeros(len(v)); return np.stack([z, -v[:, 2], v[:, 1], v[:, 2], z, -v[:, 0], -v[:, 1], v[:, 0], z], 1).reshape(-1, 3, 3)
def triang(Rs, Cs, ci, pi, b, w, n):
    d = np.einsum('nji,nj->ni', Rs[ci], b); A = np.eye(3) - d[:, :, None] * d[:, None, :]; A = A * w[:, None, None]
    M = np.zeros((n, 3, 3)); v = np.zeros((n, 3)); M += acc(pi, A, n); v += acc(pi, np.einsum('nij,nj->ni', A, Cs[ci]), n)
    return np.linalg.solve(M + 1e-9 * np.eye(3), v[:, :, None])[:, :, 0]
def resid(Rs, Cs, X, ci, pi, b, T):
    Y = np.einsum('nij,nj->ni', Rs[ci], X[pi] - Cs[ci]); r = np.linalg.norm(Y, axis=1); y = Y / r[:, None]
    return F * np.einsum('nij,nj->ni', T, y), Y, r, y
def solve(Rs, Cs, X, ci, pi, b, gC, sC, tilt_s=1.0, Rref=None, scale=1.0, it=40, verbose=False, XP=None):
    """XP = (자리, 법선, σ): 점을 법선 방향으로만 메시 벽에 약하게 묶는다"""
    Rs, Cs, X = Rs.copy(), Cs.copy(), X.copy(); T = tang(b); nc = len(Rs); lam = 1e-3
    def cost(Rs, Cs, X):
        e, *_ = resid(Rs, Cs, X, ci, pi, b, T); s2 = (e ** 2).sum(1); up = Rs[:, :, 2]; ur = Rref[:, :, 2]
        xp = 0 if XP is None else ((((X - XP[0]) * XP[1]).sum(1) / XP[2]) ** 2).sum()
        return xp + scale ** 2 * np.log1p(s2 / scale ** 2).sum() + (((Cs - gC) / sC) ** 2).sum() + ((np.cross(ur, up) / math.radians(tilt_s)) ** 2).sum()
    c0 = cost(Rs, Cs, X)
    for k in range(it):
        e, Y, r, y = resid(Rs, Cs, X, ci, pi, b, T); w = 1 / (1 + (e ** 2).sum(1) / scale ** 2)
        P = F * np.einsum('nij,njk->nik', T, (np.eye(3) - y[:, :, None] * y[:, None, :]) / r[:, None, None])
        Jx = np.einsum('nij,njk->nik', P, Rs[ci]); Jw = -np.einsum('nij,njk->nik', P, skew(Y)); Jc = np.concatenate([Jw, -Jx], 2)
        wc = w[:, None, None] * Jc; wx = w[:, None, None] * Jx; ct = lambda A, B_: np.matmul(A.transpose(0, 2, 1), B_)
        U = acc(ci, ct(wc, Jc), nc); gc = -acc(ci, ct(wc, e[:, :, None])[:, :, 0], nc)
        Vv = acc(pi, ct(wx, Jx), len(X)); gx = -acc(pi, ct(wx, e[:, :, None])[:, :, 0], len(X))
        if XP is not None: Vv = Vv + np.einsum('ni,nj->nij', XP[1], XP[1]) / XP[2] ** 2; gx = gx - XP[1] * (((X - XP[0]) * XP[1]).sum(1) / XP[2] ** 2)[:, None]
        W = np.zeros((nc, len(X), 6, 3)); W[ci, pi] = ct(wc, Jx)
        H_ = np.zeros((6 * nc, 6 * nc)); g = gc.reshape(-1).copy()
        for i in range(nc):
            H_[6*i:6*i+6, 6*i:6*i+6] += U[i]; q = slice(6*i+3, 6*i+6); H_[q, q] += np.diag(1 / sC[i] ** 2); g[q] -= (Cs[i] - gC[i]) / sC[i] ** 2
            a, u = Rref[i][:, 2], Rs[i][:, 2]; J = skew(a[None])[0] @ -skew(u[None])[0] / math.radians(tilt_s); er = np.cross(a, u) / math.radians(tilt_s)
            q = slice(6*i, 6*i+3); H_[q, q] += J.T @ J; g[q] -= J.T @ er
        while True:
            Vi = np.linalg.inv(Vv + lam * np.einsum('nii->n', Vv)[:, None, None] * np.eye(3) / 3 + 1e-12 * np.eye(3))
            WV = np.matmul(W, Vi[None]); S = H_ - (WV.transpose(0, 2, 1, 3).reshape(6 * nc, -1) @ W.transpose(0, 2, 1, 3).reshape(6 * nc, -1).T) + lam * np.diag(np.diag(H_))
            dc = np.linalg.solve(S, g - np.einsum('cnij,nj->ci', WV, gx).reshape(-1)).reshape(nc, 6); dx = np.einsum('nij,nj->ni', Vi, gx - np.einsum('cnij,ci->nj', W, dc))
            Rn = np.stack([rodr(d[:3]) @ R for d, R in zip(dc, Rs)]); Cn, Xn = Cs + dc[:, 3:], X + dx; c1 = cost(Rn, Cn, Xn)
            if c1 < c0 or lam > 1e6: break
            lam *= 5
        done = c0 - c1 < 1e-6 * c0; Rs, Cs, X, c0, lam = Rn, Cn, Xn, c1, max(lam / 5, 1e-9)
        if done: break
    return Rs, Cs, X, resid(Rs, Cs, X, ci, pi, b, T)[0], c0
