"""벽 정면 원근 보기. 203동 네 방향에서 먼 사진. v1_front.py <출력> 동 [거리범위]"""
from clib import *; from PIL import Image, ImageDraw; import cv2
def Ry(a): a = math.radians(a); return np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1.]])
AX = {}                                                   # 면 → (오른쪽, 아래, 앞) 을 파노라마 축 (오른쪽, 앞, 위) 으로
for i, f in enumerate(('front', 'right', 'back', 'left')): h = math.radians(90 * i); AX[f] = np.array([[math.cos(h), -math.sin(h), 0], [0, 0, -1], [math.sin(h), math.cos(h), 0]])
AX['top'] = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1.]]); AX['bottom'] = np.array([[1, 0, 0], [0, -1, 0], [0, 0, -1.]])
_F = {}
def face(p, f):
    if (p, f) not in _F: _F[p, f] = cv2.imread(R + f'panos/{p}/{f}.jpg')[:, :, ::-1]
    return _F[p, f]
def color(p, D):
    """파노라마 축 방향 D (N,3) → 색"""
    out = np.zeros((len(D), 3), np.float32)
    for f, M in AX.items():
        E = D @ M.T; z = E[:, 2]; m = (z > 1e-6) & (np.abs(E[:, 0]) <= z * 1.0005) & (np.abs(E[:, 1]) <= z * 1.0005)
        if not m.any(): continue
        im = face(p, f); s = im.shape[0] / 2; u = (E[m, 0] / z[m] * s + s - .5).astype(np.float32); v = (E[m, 1] / z[m] * s + s - .5).astype(np.float32); n = len(u); pad = (-n) % 1000; out[m] = cv2.remap(im, np.pad(u, (0, pad)).reshape(-1, 1000), np.pad(v, (0, pad)).reshape(-1, 1000), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).reshape(-1, 3)[:n]
    return out
def unproj(p, q, W):
    """세계 점 → 색"""
    return color(p, (W - np.array(q[1:4])) @ Rz(q[0]))
def view(p, q, az, x, y, sc):
    h = math.radians(az); X, Y = np.meshgrid(np.arange(x[0], x[1], 1 / sc), np.arange(y[1], y[0], -1 / sc)); W = np.stack([X * math.cos(h) + math.sin(h), -X * math.sin(h) + math.cos(h), Y], -1).reshape(-1, 3); return color(p, W @ Rz(q[0])).reshape(X.shape + (3,)).clip(0, 255).astype('uint8')
if __name__ == '__main__':
    k = sys.argv[2]; r = V[k]; c = r.mean(0); u = np.linalg.svd(r - c)[2][0]; n = np.array([-u[1], u[0]]); n = n if n[1] < 0 else -n; T = []
    for s, lab in ((1, 'S'), (-1, 'N')):
        nr = n * s; f = ((r - c) @ nr).max(); C = [(abs((pos(p) - c) @ u), abs((pos(p) - c) @ nr - f - 38), p) for p in ROWS if 25 < (pos(p) - c) @ nr - f < 60]
        for a, b, p in sorted(C, key=lambda t: t[0] + t[1])[:1]: az = math.degrees(math.atan2(-nr[0], -nr[1])); I = Image.fromarray(view(p, pose0(p), az, (-1.35, 1.35), (-.15, 1.9), 420)); ImageDraw.Draw(I).text((5, 5), f'{k} {lab} {p[:8]} d{(pos(p)-c)@nr-f:.0f}', fill=(255, 0, 255)); T.append(np.asarray(I))
    h = max(t.shape[0] for t in T); Image.fromarray(np.hstack([np.pad(t, ((0, h - t.shape[0]), (0, 6), (0, 0))) for t in T])).save(sys.argv[1])
