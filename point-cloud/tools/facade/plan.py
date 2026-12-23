"""동마다 9 m 넘는 벽 목록과 빼 둘 사진 (가장 큰 벽 앞 25–40 m, 가운데 둘째로 가까운 것) 을 정한다. 사용: python -I plan.py <자세>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc import *
K = Cams(sys.argv[1]); o = {}
for t in ('201', '202', '205', '206', '207', '208'):
    E = edges(t, 9); q = None
    for a, b, n, L in E:
        D = (K.C[:, :2] - a) @ n; u = (b - a) / L; A = (K.C[:, :2] - a) @ u; i = np.flatnonzero((D > 22) & (D < 42) & (A > 3) & (A < L - 3))
        if len(i) > 5: q = K.P[i[np.argsort(abs(A[i] - L / 2) + .5 * abs(D[i] - 32))[1]]][:8]; break
    o[t] = dict(walls=list(range(len(E))), hold=q or '', desc=[(round(float(L), 1), int(round(np.degrees(np.arctan2(*n))))) for a, b, n, L in E]); print(t, o[t])
json.dump(o, open('work/plan.json', 'w'))
