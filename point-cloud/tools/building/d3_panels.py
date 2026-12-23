"""요철 → 조각(판). d3_panels.py <요철 npz> <출력 json>: 능선을 최소 폭 0.8 m, 깊이차 0.2 m 로 나누고, 깊이차 0.3 m 안의 이웃은 한 벽으로 묶는다(값은 따로 남김).
상관이 낮은 곳(전체 < 0.2) 은 '모름'."""
from clib import *
z = np.load(sys.argv[1]); S = z['S']; d = z['dfit']; q = z['qfit']; G = np.stack([z['d' + g] for g in '012']); QG = np.stack([z['q' + g] for g in '012']); ok = q > .2; st = S[1] - S[0]
def seg(x, w, mn=int(.8 / .05), pen=.06):
    """가중 절대편차 조각 상수 (동적 계획, 0.15 m 칸)"""
    b = 3; n = len(x) // b; y = np.array([np.median(x[i*b:i*b+b]) for i in range(n)]); v = np.array([w[i*b:i*b+b].mean() for i in range(n)]); m = max(2, mn // b); lv = np.arange(np.nanmin(y) - .05, np.nanmax(y) + .05, .04); c = np.minimum(np.abs(y[:, None] - lv[None]), .5) * v[:, None]; cs = np.vstack([np.zeros(len(lv)), np.cumsum(c, 0)]); D = np.full(n + 1, 1e9); D[0] = 0; B_ = np.zeros((n + 1, 2), int)
    for j in range(m, n + 1):
        i0 = max(0, j - 400); i = np.arange(i0, j - m + 1); e = cs[j][None] - cs[i]; a = e.argmin(1); t = D[i] + e[np.arange(len(i)), a] + pen * 6; g = t.argmin(); D[j] = t[g]; B_[j] = i[g], a[g]
    o = []; j = n
    while j > 0: i, a = B_[j]; o.append((i * b, j * b, lv[a])); j = i
    return o[::-1]
sg = seg(np.where(ok, d, np.nanmedian(d)), np.where(ok, np.clip(q, .2, .7), .02)); out = []
for i, j, l in sg:
    m = np.zeros(len(S), bool); m[i:j] = True; k = m & ok; f = k.sum() / m.sum()
    if f < .5: out.append(dict(s0=float(S[i]), s1=float(S[j - 1]), known=False)); continue
    g = [float(np.median(G[a][m & (QG[a] > .2)])) if (m & (QG[a] > .2)).sum() > 6 else None for a in range(3)]; v = [x for x in g if x is not None]; out.append(dict(s0=float(S[i]), s1=float(S[j - 1]), known=True, d=float(np.median(d[k])), groups=g, spread=float(max(v) - min(v)) if len(v) == 3 else None, corr=float(np.median(q[k]))))
json.dump(out, open(sys.argv[2], 'w'), indent=1)
for p in out: print('%.1f – %.1f' % (p['s0'], p['s1']), 'd %.2f 무리 %s 차 %s 상관 %.2f' % (p['d'], [None if x is None else round(x, 2) for x in p['groups']], None if p['spread'] is None else round(p['spread'], 2), p['corr']) if p['known'] else '모름')
v = [p['spread'] for p in out if p['known'] and p['spread'] is not None]; print('판 %d ' % len(out) + '세 무리 값 차 중앙 %.2f 최대 %.2f · 0.2 m 안 %d/%d' % (np.median(v), max(v), sum(x <= .2 for x in v), len(v)) if v else '판 %d, 세 무리로 잰 판 없음' % len(out))
