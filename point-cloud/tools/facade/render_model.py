"""walls.json 의 72면에 판 그림을 붙여 정한 시점에서 그린다 (z-버퍼). 사용: python -I render_model.py <walls.json> <동> <판 폴더> <out.jpg> <방위°> <내려본각°> <거리> [가로 화각]"""
import json, os, sys, cv2, numpy as np
wj, T, P, out, az, el, dist = sys.argv[1:8]; az, el, dist = np.radians(float(az)), np.radians(float(el)), float(dist); W = json.load(open(wj))['towers'][T]['walls']; C = np.array([q['corners'] for q in W], float); ct = np.array([C[..., 0].mean(), C[..., 1].mean(), 20.]); d = np.array([np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)]); cam = ct + dist * d; z = -d; x = np.cross(z, [0, 0, 1.]); x /= np.linalg.norm(x); y = np.cross(z, x); R = np.stack([x, y, z]); w, h = 2000, 1300; f = w / 2 / np.tan(np.radians(float(sys.argv[8]) if len(sys.argv) > 8 else 50) / 2); img = np.full((h, w, 3), 245, np.uint8); zb = np.full((h, w), np.inf); jj, ii = np.meshgrid(np.arange(w) + .5, np.arange(h) + .5); D = np.stack([(jj - w / 2) / f, (ii - h / 2) / f, np.ones_like(jj)], -1) @ R
for q, c in zip(W, C):
    n = np.array(q['normal'], float); 
    if (cam - c[0]) @ n <= 0: continue
    t = ((c[0] - cam) @ n) / (D @ n); X = cam + D * t[..., None]; e1, e2 = c[1] - c[0], c[3] - c[0]; u = (X - c[0]) @ e1 / (e1 @ e1); v = (X - c[0]) @ e2 / (e2 @ e2); m = (t > 0) & (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1) & (t < zb)
    if not m.any(): continue
    fn = f'{P}/{q["id"]}.png'; col = np.full((int(m.sum()), 3), 205 if q['kind'] != 'jog' else 188, np.uint8)
    if os.path.exists(fn):
        a = cv2.imread(fn, -1); a[a[..., 3] == 0] = (205, 205, 205, 255); k = max(1, int(np.sqrt(a.shape[0] * a.shape[1] / m.sum()) + .3)); a = cv2.resize(a, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA) if k > 1 else a; col = cv2.remap(a[..., :3], (np.clip(u, -1, 2) * a.shape[1] - .5).astype(np.float32), ((1 - np.clip(v, -1, 2)) * a.shape[0] - .5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[m]
    img[m] = col; zb[m] = t[m]
cv2.imwrite(out, img, [1, 93])
