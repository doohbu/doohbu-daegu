"""면마다 정면 자리 수: 벽을 따라 1 m 마다, 35° 안 · 벽에서 8–60 m · 다른 동(이웃 건물 포함) 윤곽에 안 가린 파노라마. 나무 · 높이 가림은 보지 않는다. 자리는 색인 위치"""
from flib import *; PO = {p: pos(p) for p in ROWS}; ids = list(PO); X = np.array([PO[p] for p in ids]); H = np.array([held(p) for p in ids]); SG = {k: (v, np.roll(v, -1, 0)) for k, v in V.items()}
for j, q in enumerate(OL['context']): v = np.array(q['xy']); v = v[:-1] if np.allclose(v[0], v[-1]) else v; SG[f'C{j}'] = (v, np.roll(v, -1, 0))
inside = [any(abs((v - v.mean(0)) @ np.eye(2)).max() > 0 and np.hypot(*(v.mean(0) - V[k].mean(0))) < 12 for k in V) for v, _ in SG.values()]; SG = {n: s for (n, s), i in zip(SG.items(), inside) if not (n[0] == 'C' and i)}
def blocked(p, q, skip):
    d = q - p
    for n, (A, B_) in SG.items():
        e = B_ - A; den = d[0]*e[:, 1] - d[1]*e[:, 0]; w = A - p; den = np.where(abs(den) < 1e-9, 1e-9, den); s = (w[:, 0]*e[:, 1] - w[:, 1]*e[:, 0]) / den; u = (w[:, 0]*d[1] - w[:, 1]*d[0]) / den
        if ((s > (.03 if n == skip else .001)) & (s < .999) & (u > 0) & (u < 1)).any(): return True
    return False
out = []
for k in sorted(V):
    c, u, w = frame(k); r = V[k] - c
    for f, n, nm in (('S', -w, '앞'), ('N', w, '뒤'), ('E', u, '옆E'), ('W', -u, '옆W')):
        t = np.array([-n[1], n[0]]); d0 = (r @ n).max(); s = r @ t; S = np.arange(s.min() + .5, s.max(), 1.); a, b, un = [], [], set()
        for x in S:
            y = c + t * x + n * (d0 + .3); v = X - y; d = v @ n; o = np.abs(v @ t); I = [i for i in np.flatnonzero((d > 8) & (d < 60) & (o < math.tan(math.radians(35)) * d)) if not blocked(y, X[i], k)]; a.append(len(I)); b.append(sum(not H[i] for i in I)); un |= set(I)
        a, b = np.array(a), np.array(b); out.append(dict(tower=k, face=f, kind=nm, total=len(un), median=float(np.median(a)), p10=float(np.percentile(a, 10)), fit_median=float(np.median(b)), fit_ge9=float((b >= 9).mean()))); print(k, f, nm, '전체 %d · 한 자리에서 중앙 %.0f 하위10%% %.0f · 잰 쪽 중앙 %.0f, 9곳 이상인 길이 %.0f%%' % (len(un), np.median(a), np.percentile(a, 10), np.median(b), 100 * (b >= 9).mean()))
json.dump(out, open('../work/view_counts.json', 'w'), ensure_ascii=False, indent=1)
