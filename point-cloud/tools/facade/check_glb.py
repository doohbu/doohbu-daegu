"""묶은 GLB 를 다시 읽어 형상과 사진이 그대로인지 보고, 정한 시점에서 그린다. 사용: check_glb.py <glb> <형상.glb> <판 폴더> <out.jpg> <방위°> <내려본각°> <거리> [배경 0 = 분홍]"""
import sys, cv2, trimesh, numpy as np
g, g0, P, out = sys.argv[1:5]; az, el, dist = np.radians(float(sys.argv[5])), np.radians(float(sys.argv[6])), float(sys.argv[7]); S, S0 = trimesh.load(g), trimesh.load(g0); print('면 이름 같음', set(S.geometry) == set(S0.geometry), '· 꼭짓점 최대 차', max(float(np.abs(np.sort(S.geometry[n].vertices, 0) - np.sort(S0.geometry[n].vertices, 0)).max()) for n in S0.geometry)); w, h = 2000, 1300; ct = S.bounds.mean(0); d = np.array([np.sin(az) * np.cos(el), np.sin(el), -np.cos(az) * np.cos(el)]); cam = ct + dist * d; z = -d; x = np.cross(z, [0, 1., 0]); x /= np.linalg.norm(x); y = np.cross(z, x); f = w / 2 / np.tan(np.radians(25)); img = np.zeros((h, w, 3), np.uint8); img[:] = (255, 0, 255) if len(sys.argv) > 8 else 245; zb = np.full((h, w), np.inf); jj, ii = np.meshgrid(np.arange(w) + .5, np.arange(h) + .5); D = np.stack([(jj - w / 2) / f, (ii - h / 2) / f, np.ones_like(jj)], -1) @ np.stack([x, y, z]); same = tot = 0
for n, m in S.geometry.items():
    t_ = getattr(m.visual.material, 'baseColorTexture', None); a = None
    if t_ is not None:
        a = np.array(t_.convert('RGB'))[..., ::-1]; o = cv2.imread(f'{P}/{n}.png', -1); tot += 1
        if o.shape[:2] == a.shape[:2]: v = o[..., 3] > 0; same += bool((o[v][:, :3] == a[v]).all())
        k = max(1, int(.8 * dist / f / .02 / (o.shape[0] / a.shape[0])));  a = cv2.resize(a, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA) if k > 1 else a
    V, uv = m.vertices, m.visual.uv
    for fc in m.faces:
        p0, e1, e2 = V[fc[0]], V[fc[1]] - V[fc[0]], V[fc[2]] - V[fc[0]]; nr = np.cross(e1, e2)
        if (cam - p0) @ nr <= 0: continue
        q = ((V[fc] - cam) @ np.stack([x, y, z]).T); u_, v_ = q[:, 0] / q[:, 2] * f + w / 2, q[:, 1] / q[:, 2] * f + h / 2; sl = np.s_[max(0, int(v_.min()) - 1):max(0, int(v_.max()) + 2), max(0, int(u_.min()) - 1):max(0, int(u_.max()) + 2)]; Dq = D[sl]
        if Dq.size == 0: continue
        t = ((p0 - cam) @ nr) / (Dq @ nr); X = cam + Dq * t[..., None] - p0; g11, g12, g22 = e1 @ e1, e1 @ e2, e2 @ e2; b1, b2 = X @ e1, X @ e2; dt = g11 * g22 - g12 ** 2; a1, a2 = (g22 * b1 - g12 * b2) / dt, (g11 * b2 - g12 * b1) / dt; ok = (t > 0) & (a1 >= -1e-9) & (a2 >= -1e-9) & (a1 + a2 <= 1 + 1e-9) & (t < zb[sl])
        if not ok.any(): continue
        s = .75 + .25 * abs(nr @ d) / np.linalg.norm(nr)
        if a is None: c = np.full((ok.sum(), 3), 205 * s)
        else: U = uv[fc[0]] + a1[ok][:, None] * (uv[fc[1]] - uv[fc[0]]) + a2[ok][:, None] * (uv[fc[2]] - uv[fc[0]]); c = a[((1 - U[:, 1]) * a.shape[0]).astype(int).clip(0, a.shape[0] - 1), (U[:, 0] * a.shape[1]).astype(int).clip(0, a.shape[1] - 1)]
        img[sl][ok] = c; zb[sl][ok] = t[ok]
print('사진 판', tot, '· 화소까지 같은 판', same); cv2.imwrite(out, img, [1, 93])
if len(sys.argv) > 8:
    bg = np.isinf(zb).astype(np.uint8); n, c = cv2.connectedComponents(bg, connectivity=4); print('건물 안에 갇힌 배경 화소 (벽 틈)', int(((c > 0) & (c != c[0, 0]) & (c != c[-1, -1])).sum()))
