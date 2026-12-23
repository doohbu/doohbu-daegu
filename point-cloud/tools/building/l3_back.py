"""탑 뒷면: 잰 쪽 메시의 난간 위 점 가운데 북쪽을 보는 것의 w. l3_back.py <동> <난간 z> <탑 z> u0,u1 …"""
import numpy as np, sys; X = np.load(f'../work/top_{sys.argv[1]}.npy'); zp, zt = float(sys.argv[2]), float(sys.argv[3])
for a in sys.argv[4:]:
    u0, u1 = map(float, a.split(':')); m = (X[:, 0] > u0 + .2) & (X[:, 0] < u1 - .2) & (X[:, 2] > zp + 2) & (X[:, 2] < zt - .5) & (X[:, 4] > .8); n = X[m & (X[:, 1] > -4) & (X[:, 1] < 5)]; s = X[m & (X[:, 1] < -8)]; print(a, '앞면 w %.2f (%d)' % (np.median(s[:, 1]), len(s)), '뒷면 w', ('%.2f [%.2f, %.2f] (%d)' % (np.median(n[:, 1]), *np.percentile(n[:, 1], [20, 80]), len(n))) if len(n) > 30 else '모름')
