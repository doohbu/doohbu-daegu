"""접힌 벽 다듬기 (지우기만): 판 위 끝 · 탑 옆의 하늘, 아래층의 나뭇잎 칸, 떨어진 조각을 투명으로 만든다.
사용: clean.py <면 json> <면> <들어온 이름> <나갈 이름> [손 목록 json] [--low 12] [--notop: 판 꼭대기에 하늘이 없는 동, 지붕 판의 위를 지우지 않음] [--only id,…: 이 판만 남김]   이름 = 폴더 이름 (예: 203w → 203c)
손 목록: [[x0, x1, h0, h1], …] m (벽 왼끝에서, 땅 위)"""
import cv2, json, os, shutil, sys, numpy as np
fj, f, A0, B0 = sys.argv[1:5]; hand = json.load(open(sys.argv[5])) if len(sys.argv) > 5 and sys.argv[5].endswith('.json') else []; LOW = float(sys.argv[sys.argv.index('--low') + 1]) if '--low' in sys.argv else 12.
F = json.load(open(fj))[f]; J = json.load(open(f'{A0}/{A0}_{f}.json')); r, T = J['m_per_px'], J['top_m']; A = cv2.imread(f'{A0}/{A0}_{f}.png', -1); H, W = A.shape[:2]; I = A[..., :3].astype(np.float32); al = A[..., 3] > 0; was = al.copy()
row = lambda h: int(round((T - h) / r)); bl = cv2.GaussianBlur(I[..., 0] - I[..., 2], (0, 0), 1.5); lum = cv2.GaussianBlur(I.mean(-1), (0, 0), 1.5); sky = (bl > 14) & (lum > 130); q = lambda m: round(float(m.sum()) * r * r, 2); rep = {}
mx = max(t[3] for t in F['tab']); base = float(np.median([t[3] for t in F['tab']])); tall = [t[3] > base + 3 for t in F['tab']]; edge = {}
def edgecut(B, S):          # B, S: [깊이 방향, 줄] — 바깥에서 안쪽으로 첫 '벽' (하늘색이 아닌 0.1 m) 이 나오는 곳
    n = int(.10 / r); ok = cv2.blur((~S).astype(np.float32), (max(3, int(.3 / r)), 1)) > .75; k = np.array([next((i for i in range(len(ok) - n) if ok[i:i + n, j].all()), 0) for j in range(ok.shape[1])]); return k
def line(k, lo, hi):       # 곧은 선 맞춤 (난간살 때문에 얕게 나온 곳과 꺾여 깊은 곳은 뺀다). 돌려주는 것: 줄마다의 깊이, 쓴 몫
    j = np.arange(len(k)); g = (k >= lo) & (k < hi)
    if g.sum() < 10: return np.zeros(len(k)), 0.
    c = np.array([0., np.percentile(k[g], 60)]); m = g
    for _ in range(12):
        e = k - np.polyval(c, j); m = g & (e > -2.5) & (e < 4)
        if m.sum() < 10: break
        c = np.polyfit(j[m], k[m], 1); c[0] = np.clip(c[0], -.03, .03); c[1] = np.median(k[m] - c[0] * j[m])
    return np.polyval(c, j), float(m.mean())
for t in F['tab']: al[:max(0, row(t[3])), int(round(t[0] / r)):int(round(t[1] / r))] = False
was = al.copy(); tone = {}      # 탑마다 가운데의 파란 정도 · 밝기 (탑이 회색이거나 푸르스름한 동이 있다)
for t, i, tl in zip(F['tab'], F['ids'], tall):
    if tl: m_ = np.s_[max(0, row(t[3] - 1)):row(base + 2.2), int((t[0] + .9) / r):int((t[1] - .9) / r)]; tone[i] = (float(np.median(bl[m_][al[m_]])), float(np.median(lum[m_][al[m_]]))) if al[m_].any() else (0., 245.)
for t, i, tl in zip(F['tab'], F['ids'], tall):
    x0, x1, y0 = int(round(t[0] / r)), min(W, int(round(t[1] / r))), max(0, row(t[3])); d = int(.7 / r); s = np.s_[y0:y0 + d, x0:x1]; S = sky[s] | ~al[s]; k = edgecut(None, S); ln, fr = line(k, 1, d - 6); notch = k * (k > ln + 4) * (k < d - 6) if fr > 0 else k; kk = np.maximum(np.where(ln > 0, ln + 3, 0), np.where(notch > 0, notch + 2, 0)).astype(int); kk = kk * (tl or '--notop' not in sys.argv); m = np.arange(d)[:, None] < kk[None]; al[s] &= ~m; edge[i] = [round(float(np.median(kk)) * r, 2), round(fr, 2)]
    if tl:                  # 탑 옆 끝: 지붕 위로 솟은 부분만. 바깥 3 화소는 이웃 판의 색이 섞이므로 늘 뺀다
        yb = row(base)
        for side in (0, 1):
            d2 = int(.6 / r); c = np.s_[y0:yb, x0:x0 + d2] if side == 0 else np.s_[y0:yb, x1 - d2:x1]; G = (bl[c] > max(16, tone[i][0] + 12)) | (lum[c] < min(215, tone[i][1] - 22)); live = al[c].any(1)
            if side: G = G[:, ::-1]
            G[:, :3] = True; k = np.array([next((a for a in range(3, d2 - 8) if G[y, a:a + 8].mean() < .15), 3) for y in range(len(G))]); up_ = np.arange(len(k)) < int(5.5 / r); ln, fr = line(np.where(live & up_, k, 0), 5, d2 - 9); share = (live & up_ & (k >= 5)).sum() / max(1, (live & up_).sum()); w_ = np.where(share > .4, ln + 4, 3) if fr > 0 else np.full(len(k), 3.); m = np.arange(d2)[None] < w_[:, None]; al[c] &= ~(m if side == 0 else m[:, ::-1]); edge[i] += [[round(float(np.median(w_)) * r, 2), round(float(share), 2)]]
rep['위 · 탑 옆 띠 m²'] = q(was & ~al); a1 = al.copy()
# 위 끝에 이어진 하늘 덩어리 (꺾인 자리로 깊이 들어온 것)
for t, i, tl in zip(F['tab'], F['ids'], tall):
    if '--notop' in sys.argv and not tl: continue
    b0 = max(25, tone[i][0] + 18) if tl else 25
    x0, x1, y0 = int(round(t[0] / r)), min(W, int(round(t[1] / r))), max(0, row(t[3])); s = np.s_[y0:y0 + int(3 / r), x0:x1]; S = ((bl[s] > b0) & (lum[s] > 140)) & al[s]; top = ~al[s]; n, c = cv2.connectedComponents((S | top).astype(np.uint8), connectivity=4); tid = np.unique(c[0][top[0]]) if top[0].any() else []; m = np.isin(c, tid) & S & (c > 0); m = cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0; al[s] &= ~m
rep['이어진 하늘 m²'] = q(a1 & ~al); a2 = al.copy()
# --white <밝기>: 하얗게 날아간 하늘. 판 위 0.9 m 와 판 옆 0.35 m (땅 위 30 m 위) 에서, 위 끝이나 옆 끝 · 빈 곳에 이어진 밝은 덩어리만 지운다
if '--white' in sys.argv:
    wt = float(sys.argv[sys.argv.index('--white') + 1]); b_ = al.copy()
    for t in F['tab']:
        x0, x1, y0 = int(round(t[0] / r)), min(W, int(round(t[1] / r))), max(0, row(t[3])); s = np.s_[y0:row(30), x0:x1]; S = cv2.GaussianBlur(I[s].min(-1), (0, 0), 1.) > wt; z = np.zeros_like(S); z[:int(.9 / r)] = True; z[:, :int(.35 / r)] = True; z[:, -int(.35 / r):] = True; S &= z; e = ~al[s] & z; e[0] = S[0]; e[:, 0] |= S[:, 0]; e[:, -1] |= S[:, -1]; n, c = cv2.connectedComponents((S | e).astype(np.uint8), connectivity=4); m = np.isin(c, np.unique(c[e])) & S & (c > 0); al[s] &= ~(cv2.dilate(m.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0)
    rep['흰 하늘 m²'] = q(b_ & ~al); a2 = al.copy()
# 나뭇잎: 0.25 m 칸에서 노랑-초록 화소의 몫 (청록 커튼 · 분홍 벽은 걸리지 않는다). 땅 위 LOW m 아래만
C = int(round(.25 / r * 2)) / 2; NH, NW = int(T / .25), int(J['width_m'] / .25); B_, G_, R_ = I[..., 0], I[..., 1], I[..., 2]; veg = ((np.minimum(G_, R_ + 12) - B_ > 16) & (G_ > R_ - 14)).astype(np.float32); cell = lambda m: cv2.resize(m, (NW, NH), interpolation=cv2.INTER_AREA); up = lambda m: cv2.resize(m.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0; v = cell(veg); ht = T - (np.arange(NH) + .5) * .25; low = (ht < LOW)[:, None]; core = (v > .30) & low; m = core | ((v > .12) & low & (cv2.dilate(core.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)); bk = cell((~al).astype(np.float32)) > .5; n, c = cv2.connectedComponents((m | bk).astype(np.uint8), connectivity=8); sz = np.bincount(c[bk], minlength=n) > 100; sz[0] = False; m &= sz[c]; al &= ~up(m); rep['나뭇잎 m²'] = q(a2 & ~al); a3 = al.copy()
for x0, x1, h0, h1 in hand: al[row(h1):row(h0), int(x0 / r):int(x1 / r)] = False
only = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else F['ids']
for t, i in zip(F['tab'], F['ids']):
    if i not in only: al[:, int(round(t[0] / r)):int(round(t[1] / r))] = False
rep['손으로 m²'] = q(a3 & ~al); a4 = al.copy()
# 떨어진 조각: 가장 큰 덩어리에 이어지지 않은 6 m² 미만, 그리고 폭 0.5 m 미만의 가지
lo = np.zeros_like(al); lo[row(LOW):] = True; o = cv2.morphologyEx(al.astype(np.uint8), cv2.MORPH_OPEN, np.ones((int(.6 / r),) * 2, np.uint8)) > 0; al &= o | ~lo; n, c, st, _ = cv2.connectedComponentsWithStats(al.astype(np.uint8), connectivity=4); sm = np.flatnonzero(st[:, 4] * r * r < 6); al &= ~(np.isin(c, sm) & lo); rep['조각 m²'] = q(a4 & ~al)
os.makedirs(B0, exist_ok=True); out = A.copy(); out[..., 3] = np.where(al, 255, 0); out[~al] = 0; cv2.imwrite(f'{B0}/{B0}_{f}.png', out); [shutil.copy(f'{A0}/{A0}_{f}{e}', f'{B0}/{B0}_{f}{e}') for e in ('_px.npy', '_src.png')]
L = dict(np.load(f'work/{A0}_{f}_lab.npz')); nb = cv2.resize(al.astype(np.float32), L['blank'].shape[::-1], interpolation=cv2.INTER_AREA) < .5; L['blank'] = L['blank'] | nb; vc = np.zeros_like(nb)
for t, i in zip(F['tab'], F['ids']): vc[(T - (np.arange(vc.shape[0]) + .5) * .25 < t[3]) if i in only else np.zeros(vc.shape[0], bool), int(round(t[0] / .25)):int(round(t[1] / .25))] = True
L['valid'] = vc; np.savez(f'work/{B0}_{f}_lab.npz', **L); shutil.copy(f'work/{A0}_{f}.npz', f'work/{B0}_{f}.npz')
hh = T - (np.arange(H) + .5) * r; VAL = np.zeros((H, W), bool)
for t, i in zip(F['tab'], F['ids']): VAL[max(0, row(t[3])) if i in only else H:, int(round(t[0] / r)):int(round(t[1] / r))] = True
VAL &= (hh > 3)[:, None]; J['filled_above_3m'] = round(float((al & VAL).sum() / VAL.sum()), 4); J['cleaned'] = rep; J['tower_wall'] = f'{B0}_{f}'; json.dump(J, open(f'{B0}/{B0}_{f}.json', 'w'), ensure_ascii=False, indent=1); print(rep, '채움', J['filled_above_3m'], '\n지운 위 띠 m', edge)
# 남은 하늘색: 판마다 남은 벽의 맨 위 6 cm
b = tot = 0
for t in F['tab']:
    for x in range(int(round(t[0] / r)), min(W, int(round(t[1] / r)))):
        y = np.flatnonzero(al[max(0, row(t[3])):row(t[3]) + int(3 / r), x])
        if len(y): y = y[0] + max(0, row(t[3])); tot += 1; b += (bl[y:y + 3, x].mean() > 25) and (lum[y:y + 3, x].mean() > 130)
print('위 끝에 하늘색이 남은 몫', round(b / tot, 4))
