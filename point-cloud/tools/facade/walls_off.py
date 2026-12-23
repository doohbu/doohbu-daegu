"""walls.json (height-eval) 의 판으로 내 벽마다 평면 밀림 · 땅 · 난간 높이를 낸다. 공식 높이는 읽지 않는다. 사용: python -I walls_off.py <동>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc import *
T = sys.argv[1]; w = json.load(open(B + 'buildings/walls.json'))['towers'][T]; o = {}
for j, (a, b, n, L) in enumerate(edges(T, 9)):
    u = (b - a) / L; P = []
    for p in w['walls']:
        if p['kind'] not in ('panel', 'wall') and '--all' not in sys.argv: continue
        c = np.array(p['corners']); nn = np.array(p['normal'][:2])
        if nn @ n < .98: continue
        x = np.sort((c[:2, :2] - a) @ u); ov = min(L, x[1]) - max(0, x[0]); d = float(((c[:2, :2] - a) @ n).mean())
        if ov > .5 and abs(d) < 4: P.append((d, ov, p['id'], p['z_top']))
    if P: d, ov = np.array([q[0] for q in P]), np.array([q[1] for q in P]); i = np.argsort(d); off = float(d[i][np.searchsorted(np.cumsum(ov[i]), ov.sum() / 2)]); f = {180: 'S'}; g = w['ground_z']['S' if n[1] < -.9 else 'N' if n[1] > .9 else 'E' if n[0] > 0 else 'W']; o[j] = dict(off=round(off, 3), gz=round(g, 3), top=round(max(q[3] for q in P) - g, 2)); print(j, round(float(L), 1), o[j], [(q[2], round(q[0], 2), round(q[1], 1)) for q in P])
json.dump(o, open(f'work/off_{T}.json', 'w'))
