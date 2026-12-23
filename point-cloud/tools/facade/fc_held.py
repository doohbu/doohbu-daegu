"""빼 둔 사진과 견주기: 입힌 벽을 그 사진 시점으로 그리고, 벽 위 2 m 조각의 정규상관과 밀림을 낸다. 사용: python -I fc_held.py <자세> <동> <벽> <사진 앞 8자> <out 접두>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc import *
from PIL import ImageDraw, ImageFont
pose, T, J, PH, OUT = sys.argv[1:6]; K = Cams(pose); i = [k for k, p in enumerate(K.P) if p.startswith(PH)][0]; js = json.load(open(f'{T}/{T}_{J}.json')); A = cv2.imread(f'{T}/{T}_{J}.png', -1); a, b, n = np.array(js['left']), np.array(js['right']), np.array(js['outward']); L = js['width_m']; u = (b - a) / L; r = js['m_per_px']; TOP = js['top_m']
D = float((K.C[i, :2] - a) @ n); Ac = float((K.C[i, :2] - a) @ u); print('사진 자리: 벽 앞', round(D, 1), 'm, 벽 따라', round(Ac, 1))
W = Wall(a, b, n, 0., js['ground_z'], 0., TOP)
if '--face' in sys.argv: W.tab = np.array(json.load(open(arg('--face', '')))[J]['tab'], float)
X, x, h = W.grid(.05); P = K.warp(i, X)[0]; S = cv2.resize(A, (P.shape[1], P.shape[0]), interpolation=cv2.INTER_AREA); g = lambda m: cv2.GaussianBlur(cv2.cvtColor(m, cv2.COLOR_BGR2GRAY), (0, 0), 1).astype(np.float32); gp, gs = g(P), g(S[..., :3]); ok = S[..., 3] == 255; V = []
for cy in range(35, len(h) - 35, 20):
    for cx in range(35, len(x) - 35, 20):
        if h[cy] < 10 or abs(x[cx] - Ac) > 25 or not ok[cy - 20:cy + 20, cx - 20:cx + 20].all(): continue
        t = gs[cy - 20:cy + 20, cx - 20:cx + 20]
        if t.std() < 8: continue
        c = cv2.matchTemplate(gp[cy - 32:cy + 32, cx - 32:cx + 32], t, cv2.TM_CCOEFF_NORMED); _, v, _, m = cv2.minMaxLoc(c); V.append((v, np.hypot(m[0] - 12, m[1] - 12) * .05))
V = np.array(V); res = dict(photo=K.P[i], patches=len(V), ncc_median=round(float(np.median(V[:, 0])), 3), ncc_p10=round(float(np.percentile(V[:, 0], 10)), 3), shift_median_m=round(float(np.median(V[:, 1])), 3), shift_p90_m=round(float(np.percentile(V[:, 1], 90)), 3)); print(res); json.dump(res, open(OUT + '.json', 'w'), indent=1)
# 시점 그림: 벽 가운데를 보는 가상 카메라 (원본에서 바로 편 것 / 입힌 벽을 그린 것)
fw = -n; zc = K.C[i][2]; tgt = np.r_[a + u * np.clip(Ac, 10, L - 10), js['ground_z'] + 23]; z = tgt - K.C[i]; z /= np.linalg.norm(z); xr = np.cross(z, [0, 0, 1.]); xr /= np.linalg.norm(xr); yd = np.cross(z, xr); WW, HH = 1300, 1500; f = 880; jj, ii = np.meshgrid(np.arange(WW) + .5, np.arange(HH) + .5); R = (jj - WW / 2)[..., None] / f * xr + (ii - HH / 2)[..., None] / f * yd + z; o1 = K.warp(i, K.C[i] + R * 30, cv2.INTER_CUBIC)[0]
t = ((np.r_[a, 0] - K.C[i])[:2] @ n) / (R[..., :2] @ n); Pw = K.C[i] + R * t[..., None]; sx = (Pw[..., :2] - a) @ u; sh = Pw[..., 2] - js['ground_z']; BG = A.copy(); BG[A[..., 3] == 0] = (225, 225, 225, 255); o2 = cv2.remap(cv2.GaussianBlur(BG[..., :3], (0, 0), .8), (sx / r - .5).astype(np.float32), ((TOP - sh) / r - .5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(245, 245, 245)); cv2.imwrite(OUT + '_photo.png', o1); cv2.imwrite(OUT + '_wall.png', o2)
