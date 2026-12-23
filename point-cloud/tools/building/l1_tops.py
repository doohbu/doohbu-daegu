"""판마다 윗선: 정면에 가까운(|옆| < 1.0 × 거리) 파노라마들의 값에서 가장 촘촘한 0.5 m 창. l1_tops.py <동> <면>"""
from clib import *; k, f = sys.argv[1:3]; z = np.load(f'../work/sky_{k}_{f}.npz'); S, T = z['S'], z['T']; A = json.load(open(f'../work/panels_{k}_{f}.json')); out = []
for a in A:
    m = (S > a['s0'] + .2) & (S < a['s1'] - .2); v = np.nanmedian(T[:, m], 1) if m.sum() > 2 else np.zeros(0); v = np.sort(v[np.isfinite(v) & (v < 58)])
    if len(v) < 3: a['top'] = None; continue
    n = [(v >= x) & (v <= x + .5) for x in v]; b = max(n, key=lambda q: q.sum()); a['top'] = float(np.median(v[b])); a['top_n'] = int(b.sum()); a['top_all'] = len(v); a['top_spread'] = float(np.ptp(v[b])); print(f, '%.1f–%.1f' % (a['s0'], a['s1']), 'd', round(a.get('d', np.nan), 2), '윗선 %.2f (0.5 m 안 %d / %d장)' % (a['top'], a['top_n'], a['top_all']))
json.dump(A, open(f'../work/panels_{k}_{f}.json', 'w'), indent=1)
