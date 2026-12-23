"""탑의 뒷면 자리: 난간 위 메시 점의 w. y6_twr.py <동> <난간 z> u0:u1 …"""
from clib import *; X = np.load(WK + f'top_{sys.argv[1]}.npy'); zp = float(sys.argv[2])
for a in sys.argv[3:]:
    u0, u1 = map(float, a.split(':')); m = (X[:, 2] > zp + 1.5) & (X[:, 0] > u0 - .7) & (X[:, 0] < u1 + .7); n = m & (X[:, 4] > .8); h = np.histogram(X[n, 1], np.arange(-14, 10, .5)); print(a, '점', m.sum(), 'w 5–95%%', np.percentile(X[m, 1], [2, 5, 50, 95, 98]).round(2) if m.sum() > 50 else '-', '앞뒤 벽 봉우리', [(round(float(h[1][i]) + .25, 2), int(h[0][i])) for i in np.argsort(-h[0])[:5]])
