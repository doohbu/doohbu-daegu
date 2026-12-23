"""카메라 높이 (파노라마 중심 − 그 아래 길 면) 를 MVS 점에서 잰다. 촬영 날짜마다 차 · 거치대가 같으면 높이도 같으니, 축척을 모르는 조각의 축척을 정하는 자로 쓴다.
사용: ~/apt-recon/venv/bin/python -I tools/cam_height.py <out.json> <이름>=<points.npz>:<aligned.npz> [<이름>=… …]
- points.npz 의 P 는 v5 좌표 (m), aligned.npz 의 pano_C · pano_pids 는 같은 좌표의 파노라마 중심.
- 땅: 카메라에서 수평 1.5–8 m, 높이 카메라 − 4 m … − 0.8 m 의 점에 평면 z = a x + b y + c 를 맞춘다
  (처음 c = 낮은 20 % 분위, 잔차 0.3 m → 0.1 m 안 점으로 두 번 다시 맞춤). 카메라 바로 아래 평면 높이를 땅으로 본다.
- 거름: 평면에 붙은 점 200개 미만, 기울기 15 % 넘음, 점이 카메라 둘레 네 방향 중 세 방향 미만에만 있으면 뺀다.
- 촬영 날짜 (meta.json photodate_naver) 마다 중앙값 · 사분위 범위 · 파노라마 수. 네이버 메시가 있는 파노라마는 메시 땅 깊이도 함께 (같은 규칙).
"""
import json, os, sys
import numpy as np
from scipy.spatial import cKDTree
PN = '/home/doohbu/lightlab/runs/streetview/naver/panos'
outp = sys.argv[1]; res = {'note': '카메라 높이 m (파노라마 중심 − 길 면). mesh = 네이버 메시 땅 깊이 (같은 규칙, 메시 좌표 = 실제 m 로 가정).', 'sets': {}}


def ground(P, c, tree):
    idx = tree.query_ball_point(c[:2], 8.0)
    if len(idx) < 200:
        return None
    Q = P[idx]; d = Q[:, :2] - c[:2]; r = np.hypot(d[:, 0], d[:, 1])
    Q = Q[(r > 1.5) & (Q[:, 2] < c[2] - 0.8) & (Q[:, 2] > c[2] - 4.0)]
    if len(Q) < 200:
        return None
    A = np.c_[Q[:, 0] - c[0], Q[:, 1] - c[1], np.ones(len(Q))]
    coef = np.array([0, 0, np.percentile(Q[:, 2], 20)])
    for tol in (0.3, 0.1):
        k = np.abs(A @ coef - Q[:, 2]) < tol
        if k.sum() < 200:
            return None
        coef = np.linalg.lstsq(A[k], Q[k, 2], rcond=None)[0]
    k = np.abs(A @ coef - Q[:, 2]) < 0.1
    ang = np.arctan2(Q[k, 1] - c[1], Q[k, 0] - c[0]); quad = len(set(((ang + np.pi) // (np.pi / 2)).astype(int).tolist()))
    slope = float(np.hypot(coef[0], coef[1]))
    if k.sum() < 200 or slope > 0.15 or quad < 3:
        return None
    return float(c[2] - coef[2]), int(k.sum()), slope


def mesh_h(pid):
    f = os.path.join(PN, pid, 'model.npz')
    if not os.path.exists(f):
        return None
    V = np.load(f)['vertices'].astype(np.float64)
    P = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1)            # 메시 규약 → (오른쪽 −x, 앞 z, 위 y) 를 (x, y, z 위) 로; 수평 회전은 높이에 상관없음
    g = ground(P, np.zeros(3), cKDTree(P[:, :2]))
    return None if g is None else g[0]


for spec in sys.argv[2:]:
    name, rest = spec.split('=', 1); pf, af = rest.split(':')
    P = np.load(pf)['P'].astype(np.float64); al = np.load(af)
    tree = cKDTree(P[:, :2]); rows = []
    for pid, c in zip(al['pano_pids'], al['pano_C']):
        pid = str(pid); g = ground(P, np.asarray(c, float), tree)
        if g is None:
            continue
        date = json.load(open(os.path.join(PN, pid, 'meta.json'))).get('photodate_naver', '')[:10]
        rows.append({'pid': pid, 'date': date, 'h': round(g[0], 3), 'n': g[1], 'slope': round(g[2], 3), 'mesh_h': mesh_h(pid)})
    by = {}
    for r in rows:
        by.setdefault(r['date'], []).append(r)
    summ = {}
    for dte, rs in sorted(by.items()):
        h = np.array([r['h'] for r in rs]); mh = np.array([r['mesh_h'] for r in rs if r['mesh_h'] is not None])
        both = [(r['h'], r['mesh_h']) for r in rs if r['mesh_h'] is not None]
        summ[dte] = {'panos': len(rs), 'h_median': round(float(np.median(h)), 3), 'h_p25': round(float(np.percentile(h, 25)), 3), 'h_p75': round(float(np.percentile(h, 75)), 3),
                     'mesh_h_median': round(float(np.median(mh)), 3) if len(mh) else None, 'mesh_panos': int(len(mh)),
                     'ratio_mvs_over_mesh': round(float(np.median([a / b for a, b in both])), 4) if both else None}
    res['sets'][name] = {'summary': summ, 'panos': rows}
    print(name, json.dumps(summ, ensure_ascii=False))
json.dump(res, open(outp, 'w'), ensure_ascii=False, indent=1)
