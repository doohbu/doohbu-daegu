"""walls.json 의 정면 판 (panel · end) 을 면마다 '접힌 벽' 으로 묶는다. 자세도 도구 형식으로 바꾼다. 공식 높이는 읽지 않는다.
사용: python -I faces_from_walls.py <walls.json> <동> <height-eval 자세 npz> <out 면 json> <out 자세 npz>"""
import json, sys, numpy as np
wj, T, ps, of, op = sys.argv[1:6]; t = json.load(open(wj))['towers'][T]; F = {}
for f in 'SNEW':
    P = [q for q in t['walls'] if q['id'].startswith(f'{T}_{f}') and q['kind'] in ('panel', 'end')]; c = [np.array(q['corners']) for q in P]; n = np.array(P[0]['normal'][:2]); n /= np.linalg.norm(n); u = np.array([-n[1], n[0]]); o = c[0][0, :2]; X = [(q[:2, :2] - o) @ u for q in c]; d = [float(((q[:2, :2] - o) @ n).mean()) for q in c]; gz = t['ground_z'][f]; x0 = min(x.min() for x in X); i = np.argsort([x[0] for x in X])
    F[f] = dict(a=(o + u * x0).tolist(), b=(o + u * max(x.max() for x in X)).tolist(), n=n.tolist(), gz=gz, tab=[[float(X[q][0] - x0), float(X[q][1] - x0), d[q], P[q]['z_top'] - gz] for q in i], ids=[P[q]['id'] for q in i], status=[P[q]['status'] for q in i], zb=[P[q]['z_bottom'] for q in i], zt=[P[q]['z_top'] for q in i]); print(f, len(P), '꼭대기', round(max(q[3] for q in F[f]['tab']), 2))
json.dump(F, open(of, 'w')); z = np.load(ps); np.savez(op, pids=z['ids'].astype(str), R=z['R'], C=z['pose'][:, 1:4])
