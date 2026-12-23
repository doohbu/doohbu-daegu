"""잣대: 이음매 어긋남 · 세밀함 · 채움 · 눈 확인 표본. 사용: python -I fc_eval.py <자세> <작업> <동> <벽,…> <out> [--n 120] [--seed 0]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc import *
import subprocess
pose, WK, T, WL, OUT = sys.argv[1:6]; os.makedirs(OUT, exist_ok=True); rep = {}; cells = []; allseam = []; tot = fil = 0; dets = []
for j in WL.split(','):
    NM = f'{T}_{j}'; js = json.load(open(f'{T}/{NM}.json')); sys_argv = sys.argv; sys.argv = ['x', pose, WK, NM, T, '--top', str(js['top_m'])]; src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fc_make.py')).read().split("if __name__ == '__main__':")[0]; g = {'__name__': 'm', '__file__': os.path.abspath(__file__)}; exec(compile(src, 'fc_make', 'exec'), g); sys.argv = sys_argv
    A = cv2.imread(f'{T}/{NM}.png', -1); L = np.load(f'{WK}/{NM}_lab.npz'); lab, blank = L['lab'], L['blank']; GD = L['GD']; VAL = L['valid'] if 'valid' in L.files else np.ones_like(blank); P0 = g['points']
    def ext(k):
        mk = ((lab == k) & ~blank).astype(np.float32); G = lambda a, q: cv2.GaussianBlur(a.astype(np.float32), (0, 0), q); dn = G(mk, 1.2) + 1e-4 * G(mk, 6) + 1e-9; return np.stack([(G(GD[..., c] * mk, 1.2) + 1e-4 * G(GD[..., c] * mk, 6)) / dn for c in (0, 1)], -1)
    EX = {k: ext(k) for k in np.unique(lab[~blank])}
    def pts(k, xx, hh, EX=EX, P0=P0, tp=js['top_m']): q = cv2.remap(EX[k], (xx / .25 - .5).astype(np.float32), ((tp - hh) / .25 - .5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); return P0(k, xx + q[..., 0], hh + q[..., 1])
    g['points'] = pts
    NH, NW = lab.shape; K, CI = g['K'], g['CI']; TOP = js['top_m']; ht = TOP - (np.arange(NH) + .5) * .25; use = ht > 3; tot += VAL[use].sum(); fil += (~blank[use]).sum()
    # 1) 이음매: 양쪽 사진을 이음매 자리에서 1.5 m 창으로 다시 펴 정규상관
    r5 = .025; w = int(.75 / r5); s = int(.3 / r5); S = []; SP = []; weak = 0; gr = lambda im: cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), 1.2).astype(np.float32); seen = set()
    for (dy, dx) in ((0, 1), (1, 0)):
        a, b = lab[:NH - dy, :NW - dx], lab[dy:, dx:]; m = (a != b) & ~blank[:NH - dy, :NW - dx] & ~blank[dy:, dx:]
        for y, x in zip(*np.nonzero(m)):
            key = (y // 5, x // 5, min(a[y, x], b[y, x]), max(a[y, x], b[y, x]))
            if key in seen: continue
            seen.add(key); cx, ch = (x + .5 + dx / 2) * .25, TOP - (y + .5 + dy / 2) * .25
            if cx < 1.1 or cx > js['width_m'] - 1.1 or ch > TOP - 1.1 or ch < 1.1: continue
            xx, hh = np.meshgrid(cx + (np.arange(-w - s, w + s) + .5) * r5, ch - (np.arange(-w - s, w + s) + .5) * r5); p = gr(K.warp(CI[a[y, x]], g['points'](a[y, x], xx, hh))[0]); q = gr(K.warp(CI[b[y, x]], g['points'](b[y, x], xx, hh))[0]); t = p[s:-s, s:-s]
            if t.std() < 6: weak += 1; continue
            c = cv2.matchTemplate(q, t, cv2.TM_CCOEFF_NORMED); _, v, _, (mx, my) = cv2.minMaxLoc(c)
            if v < .6: weak += 1; continue
            fx = .5 * (c[my, mx - 1] - c[my, mx + 1]) / (c[my, mx - 1] - 2 * v + c[my, mx + 1] - 1e-9) if 0 < mx < 2 * s else 0; fy = .5 * (c[my - 1, mx] - c[my + 1, mx]) / (c[my - 1, mx] - 2 * v + c[my + 1, mx] - 1e-9) if 0 < my < 2 * s else 0; mx, my = mx + fx, my + fy; S.append((np.hypot(mx - s, my - s) * r5, abs(my - s) * r5, abs(mx - s) * r5)); SP.append((cx, ch, S[-1][1], S[-1][2], v, v - np.delete(c.max(1), range(max(0, int(round(my)) - 4), min(len(c), int(round(my)) + 5))).max(initial=-1)))
    np.save(f'{OUT}/{NM}_seams.npy', np.array(SP)); S = np.array(S).reshape(-1, 3); allseam.append(S)
    # 2) 세밀함: 고른 사진의 원본 화소 격자로 되돌려 고주파 퍼짐을 견준다
    n1 = n2 = 0.; G5 = [np.arange(2, NW - 14, 12), np.arange(2, NH - 14, 12)]; rng = np.random.default_rng(1); W = g['W']; B4 = [(y, x) for y in G5[1] for x in G5[0] if ht[y + 6] > 3 and not blank[y:y + 12, x:x + 12].any() and (lab[y:y + 12, x:x + 12] == lab[y, x]).mean() > .97]; rng.shuffle(B4)
    for y, x in B4[:40]:
        k = lab[y, x]; xx, hh = np.meshgrid((x + np.array([0, 12.])) * .25, TOP - (y + np.array([0, 12.])) * .25); P = g['points'](k, xx, hh); v = (P - K.C[CI[k]]) @ K.R[CI[k]].T; f = int(np.argmax([(v @ FR[q][2]).min() for q in range(6)])); q = v @ FR[f].T
        if q[..., 2].min() <= 0: continue
        uv = (q[..., :2] / q[..., 2:] + 1) * 1024 - .5; u0, v0 = np.floor(uv.reshape(-1, 2).min(0)).astype(int) + 2, np.ceil(uv.reshape(-1, 2).max(0)).astype(int) - 2; 
        if (u0 < 0).any() or (v0 > 2046).any() or (v0 - u0).min() < 12: continue
        H, _ = cv2.findHomography(uv.reshape(-1, 2).astype(np.float32), np.stack([(xx.ravel()) / js['m_per_px'] - .5, (TOP - hh.ravel()) / js['m_per_px'] - .5], 1).astype(np.float32)); uu, vv = np.meshgrid(np.arange(u0[0], v0[0]), np.arange(u0[1], v0[1])); m = np.stack([uu, vv, np.ones_like(uu)], -1) @ H.T; m = m[..., :2] / m[..., 2:]; o = K.face(CI[k], f)[u0[1]:v0[1], u0[0]:v0[0]]; e = cv2.remap(A[..., :3], m[..., 0].astype(np.float32), m[..., 1].astype(np.float32), cv2.INTER_CUBIC)
        l1, l2 = [cv2.cvtColor(t, cv2.COLOR_BGR2GRAY).astype(np.float32) for t in (o, e)]; hp = lambda l: ((l - cv2.GaussianBlur(l, (0, 0), 1.5)) / max(l.mean(), 10))[3:-3, 3:-3]; n1 += (hp(l1) ** 2).sum(); n2 += (hp(l2) ** 2).sum()
    d = float(np.sqrt(n2 / max(n1, 1e-9))); dets.append((d, (~blank[use]).sum())); px = np.load(f'{T}/{NM}_px.npy')
    rep[NM] = dict(width=js['width_m'], top=TOP, filled=round(float((~blank[use]).sum() / VAL[use].sum()), 3), seams=len(S), weak=weak, seam_median_cm=round(float(np.median(S[:, 0]) * 100), 1) if len(S) else None, seam_p90_cm=round(float(np.percentile(S[:, 0], 90) * 100), 1) if len(S) else None, detail=round(d, 3), photos=int(len(np.unique(lab[~blank]))), px_median_cm=round(float(np.median(px[~blank])) * 100, 1)); print(NM, rep[NM], flush=True)
    yy, xx = np.nonzero(~blank & use[:, None]); cells += [(j, y, x) for y, x in zip(yy, xx)]
S = np.concatenate(allseam); w = np.array([b for _, b in dets], float); rep['all'] = dict(filled=round(fil / tot, 4), seams=len(S), seam_median_cm=round(float(np.median(S[:, 0]) * 100), 1), seam_p90_cm=round(float(np.percentile(S[:, 0], 90) * 100), 1), vertical_p90_cm=round(float(np.percentile(S[:, 1], 90) * 100), 1), detail=round(float(np.sum([d * b for d, b in dets]) / w.sum()), 3)); print('전체', rep['all']); json.dump(rep, open(f'{OUT}/{T}_eval.json', 'w'), indent=1)
r = np.random.default_rng(arg('--seed', 0)); n = arg('--n', 120); pk = [cells[i] for i in r.choice(len(cells), n, replace=False)]; Sz = 170; q_ = {j: json.load(open(f'{T}/{T}_{j}.json'))['m_per_px'] for j in WL.split(',')}; o = np.zeros(((n + 11) // 12 * (Sz + 4), 12 * (Sz + 4), 3), np.uint8); IM = {j: cv2.imread(f'{T}/{T}_{j}.png', -1) for j in WL.split(',')}
for q, (j, y, x) in enumerate(pk):
    a = IM[j]; b = a[..., :3].copy() if q == 0 or j != last else b; last = j; b[a[..., 3] == 0] = (255, 0, 255); c = np.full((120, 120, 3), 90, np.uint8); m1 = .25 / q_[j]; cy, cx = int((y + .5) * m1), int((x + .5) * m1); y0, x0 = max(0, cy - 60), max(0, cx - 60); t = b[y0:cy + 60, x0:cx + 60]; c[y0 - cy + 60:y0 - cy + 60 + t.shape[0], x0 - cx + 60:x0 - cx + 60 + t.shape[1]] = t; c = cv2.resize(c, (Sz, Sz), interpolation=cv2.INTER_CUBIC); h = Sz // 2; cv2.rectangle(c, (h - 8, h - 8), (h + 8, h + 8), (0, 0, 255), 1); cv2.putText(c, str(q), (3, 13), 0, .45, (0, 0, 255), 1); o[q // 12 * (Sz + 4):q // 12 * (Sz + 4) + Sz, q % 12 * (Sz + 4):q % 12 * (Sz + 4) + Sz] = c
cv2.imwrite(f'{OUT}/{T}_cells.jpg', o, [1, 92]); json.dump([[j, int(y), int(x)] for j, y, x in pk], open(f'{OUT}/{T}_cells.json', 'w'))
