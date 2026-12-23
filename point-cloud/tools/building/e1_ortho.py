"""요철을 따라 편 앞면 (여러 파노라마의 가운데값, 색). e1_ortho.py <동> <자세> <면> <요철 npz> <출력> [z0 z1] : 가로 = s, 세로 = z, 20 px/m"""
from c2_sweep import *; from v1_front import AX as AX2; PX = 20
def colf(p, f): return cv2.imread(R + f'panos/{p}/{f}.jpg')
def rgb(a):
    p, q, W = a; D = ((W - np.array(q[1:4])) @ RW(q).T).reshape(-1, 3); m = np.abs(D).argmax(1); f = np.where(m == 2, np.where(D[:, 2] > 0, 4, 5), np.where(m == 1, np.where(D[:, 1] > 0, 0, 2), np.where(D[:, 0] > 0, 1, 3))); o = np.zeros((len(D), 3), np.uint8)
    for i in np.unique(f):
        k = np.flatnonzero(f == i); E = D[k] @ AN[i][1].T; g = colf(p, AN[i][0]); s = 1024; u = (E[:, 0] / E[:, 2] * s + s - .5).astype(np.float32); v = (E[:, 1] / E[:, 2] * s + s - .5).astype(np.float32); n = len(u); pad = (-n) % 2000; o[k] = cv2.remap(g, np.pad(u, (0, pad)).reshape(-1, 2000), np.pad(v, (0, pad)).reshape(-1, 2000), cv2.INTER_AREA).reshape(-1, 3)[:n]
    return o.reshape(W.shape)
def build(k, P, f, S0, dep, z0, z1, ex, grp='fit', nmax=10, px=PX):
    c, t, n = side(k, f); S = np.arange(S0[0], S0[-1], 1 / px); Z = np.arange(z1, z0, -1 / px); d = np.interp(S, S0, dep); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d[None, :, None]; W[..., 2] = Z[:, None]; C = choose(k, P, f, np.median(dep), grp, S[0], S[-1]); C = [C[i] for i in np.unique(np.linspace(0, len(C) - 1, nmax).round().astype(int))]; im = np.array(list(ex.map(rgb, [(p, P[p], W) for _, _, p in C]))); w = np.stack([np.abs(S - s) / dd for s, dd, p in C]); r = w.argsort(0)[:min(5, len(C))]; o = np.zeros(im.shape[1:], np.uint8)
    for j in range(len(S)): o[:, j] = np.median(im[r[:, j], :, j], 0)
    return o, S, Z, C
def mark(im, S, Z, px=PX, step=5):
    im = im.copy()
    for x in range(math.ceil(S[0]), int(S[-1]) + 1): X = int((x - S[0]) * px); cv2.line(im, (X, 0), (X, 4 if x % step else 12), (0, 0, 255), 1); x % step == 0 and cv2.putText(im, str(x), (X + 2, 12), 0, .4, (0, 0, 255))
    for z in range(math.ceil(Z[-1]), int(Z[0]) + 1): Y = int((Z[0] - z) * px); cv2.line(im, (0, Y), (4 if z % step else 12, Y), (0, 0, 255), 1); z % step == 0 and cv2.putText(im, str(z), (14, Y + 4), 0, .4, (0, 0, 255))
    return im
if __name__ == '__main__':
    k, pp, f, rl, out = sys.argv[1:6]; z0, z1 = map(float, sys.argv[6:8]) if len(sys.argv) > 7 else (-3, 58); P = load_poses(pp); r = np.load(rl)
    with ProcessPoolExecutor(NW) as ex: im, S, Z, C = build(k, P, f, r['S'], r['dfit'], z0, z1, ex)
    cv2.imwrite(out, mark(im, S, Z)); print(im.shape, len(C))
