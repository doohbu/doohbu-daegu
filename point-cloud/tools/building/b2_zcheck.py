"""벽 평면에 편 사진끼리의 (가로, 세로) 어긋남을 높이 두 구간에서 잰다. 기준 = 그 면의 다른 파노라마들의 평균 (되풀이)"""
from c2_sweep import *
def strips(a):
    k, P, f, d, C, s0, s1, z0, z1 = a; c, t, n = side(k, f); S = np.arange(s0, s1, .06); Z = np.arange(z1, z0, -.06); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; o = []
    for sp, dp, p in C: g = grab(p, P[p], W); g = g - cv2.GaussianBlur(g, (0, 0), 20); o.append(g / (g.std() + 1e-3))
    return o
def shift(a, b, m=12):
    """b 를 a 에 맞추는 (ds, dz) 화소: 틀 맞춤"""
    r = cv2.matchTemplate(a.astype(np.float32), b[m:-m, m:-m].astype(np.float32), cv2.TM_CCOEFF_NORMED); i, j = np.unravel_index(r.argmax(), r.shape); q = lambda l, c, h: 0 if l + h - 2 * c == 0 else .5 * (l - h) / (l - 2 * c + h)
    if not (0 < i < 2 * m and 0 < j < 2 * m): return None
    return (j + q(r[i, j-1], r[i, j], r[i, j+1]) - m) * .06, -(i + q(r[i-1, j], r[i, j], r[i+1, j]) - m) * .06, float(r[i, j])
if __name__ == '__main__':
    k, pp, f = sys.argv[1:4]; d, s0, s1 = map(float, sys.argv[4:7]); P = load_poses(pp); C = [x for x in choose(k, P, f, d, 'fit', s0, s1) if s0 - 12 < x[0] < s1 + 12]; C = [C[i] for i in np.unique(np.linspace(0, len(C) - 1, 14).round().astype(int))]; print('파노라마', len(C))
    A = [strips((k, P, f, d, C, s0, s1, z0, z1)) for z0, z1 in ((7, 17), (17, 27))]
    for z, o in zip(('낮은 쪽', '높은 쪽'), A):
        ref = np.median(o, 0); 
        for _ in range(2): sh = [shift(ref, x) for x in o]; ref = np.mean([cv2.warpAffine(x, np.float32([[1, 0, s[0] / .06], [0, 1, -s[1] / .06]]), x.shape[::-1]) for x, s in zip(o, sh) if s and s[2] > .2] or [ref], 0)
        print(z, ' '.join(f'{x[2][:4]}({x[0]:.0f},{x[1]:.0f}):' + (f'{s[0]:+.2f},{s[1]:+.2f}/{s[2]:.2f}' if s else '—') for x, s in zip(C, sh)))
