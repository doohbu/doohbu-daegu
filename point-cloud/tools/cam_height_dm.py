"""카메라 높이 (파노라마 중심 − 그 아래 길 면) 를 MVS 깊이 지도 (2단계, geometric) 에서 잰다. 합친 점보다 길 면 점이 훨씬 많다.
촬영 날짜마다 차 · 거치대가 같으면 카메라 높이도 같으니, 축척을 모르는 조각의 축척을 정하는 자로 쓴다.
사용: ~/apt-recon/venv/bin/python -I tools/cam_height_dm.py <out.json> <이름>=<작업 폴더>:<조각 id> [<이름>=… …]
- 깊이 지도: COLMAP .bin (W&H&C& + float32, 열 우선), 값 = 카메라 z (SfM 단위 → eval 변환의 축척을 곱해 m). 자세 = 작업 폴더 sparse 모델, v5 좌표 = eval_<id>.json 변환.
- 파노라마마다 옆면 4장의 아래쪽 (수평선 아래 5° 넘게) 화소 중 깊이 1.5–15 m 를 v5 로 되돌려
  카메라에서 수평 1.5–8 m 점에 평면 z = a x + b y + c 를 맞춘다 (처음 c = 낮은 20 % 분위, 잔차 0.3 → 0.1 → 0.05 m).
  카메라 바로 아래 평면 높이를 땅으로 보고, 높이 = 파노라마 중심 z − 땅.
- 거름: 평면에 붙은 점 500개 미만, 기울기 15 % 넘음, 네 방향 (사분면) 중 세 방향 미만 → 뺀다.
- 날짜 (meta.json photodate_naver) 마다 중앙값 · 사분위 · 수. 네이버 메시가 있으면 메시에서 같은 규칙으로 잰 높이도 함께.
"""
import glob, json, os, sys
import numpy as np
import pycolmap
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); SFM = os.path.join(HERE, '..', 'work', 'sfm_full')
PN = '/home/doohbu/lightlab/runs/streetview/naver/panos'
outp = sys.argv[1]
res = {'note': '카메라 높이 m (파노라마 중심 − 길 면, v5 축척 = 조각의 GPS 맞춤 축척). mesh_h = 네이버 메시에서 같은 규칙.', 'sets': {}}


def read_array(path):
    with open(path, 'rb') as f:
        head = b''
        while head.count(b'&') < 3:
            head += f.read(1)
        w, h, c = map(int, head.decode().split('&')[:3])
        a = np.fromfile(f, np.float32)
    return a.reshape((w, h, c), order='F').transpose(1, 0, 2).squeeze()


def fit_ground(Q, c, min_n=500):
    d = Q[:, :2] - c[:2]; r = np.hypot(d[:, 0], d[:, 1])
    Q = Q[(r > 1.5) & (r < 8) & (Q[:, 2] < c[2] - 0.8) & (Q[:, 2] > c[2] - 4.0)]
    if len(Q) < min_n:
        return None
    A = np.c_[Q[:, 0] - c[0], Q[:, 1] - c[1], np.ones(len(Q))]
    coef = np.array([0, 0, np.percentile(Q[:, 2], 20)])
    for tol in (0.3, 0.1, 0.05):
        k = np.abs(A @ coef - Q[:, 2]) < tol
        if k.sum() < min_n:
            return None
        coef = np.linalg.lstsq(A[k], Q[k, 2], rcond=None)[0]
    k = np.abs(A @ coef - Q[:, 2]) < 0.05
    ang = np.arctan2(Q[k, 1] - c[1], Q[k, 0] - c[0]); quad = len(set(((ang + np.pi) // (np.pi / 2)).astype(int).tolist()))
    slope = float(np.hypot(coef[0], coef[1]))
    if k.sum() < min_n or slope > 0.15 or quad < 3:
        return None
    return float(c[2] - coef[2]), int(k.sum()), slope


def mesh_h(pid):
    f = os.path.join(PN, pid, 'model.npz')
    if not os.path.exists(f):
        return None
    V = np.load(f)['vertices'].astype(np.float64)
    P = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1)
    g = fit_ground(P, np.zeros(3), min_n=30)                   # 메시는 정점이 성기다
    return None if g is None else round(g[0], 3)


for spec in sys.argv[2:]:
    name, rest = spec.split('=', 1); ws, mid = rest.rsplit(':', 1)
    ev = json.load(open(os.path.join(SFM, f'eval_{mid}.json'))); M = np.array(ev['transform']['M']); T = np.array(ev['transform']['T'])
    sc = float(np.cbrt(abs(np.linalg.det(M))))                # SfM 단위 → m
    al = np.load(os.path.join(SFM, f'aligned_{mid}.npz')); cen = {str(p): np.asarray(c, float) for p, c in zip(al['pano_pids'], al['pano_C'])}
    rec = pycolmap.Reconstruction(os.path.join(ws, 'sparse'))
    byname = {im.name: im for im in rec.images.values()}
    pts = {}
    for f in glob.glob(os.path.join(ws, 'stereo', 'depth_maps', '*', '*.geometric.bin')):
        side = os.path.basename(os.path.dirname(f)); fn = os.path.basename(f)[:-len('.geometric.bin')]; nm = f'{side}/{fn}'
        if side == 'top' or nm not in byname:
            continue
        im = byname[nm]; cam = rec.cameras[im.camera_id]
        D = read_array(f); H, W = D.shape
        s = W / cam.width; fx, fy, cx, cy = cam.params[0] * s, cam.params[1] * s, cam.params[2] * s, cam.params[3] * s
        v, u = np.mgrid[0:H, 0:W]; u = u + 0.5; v = v + 0.5
        k = (D * sc > 1.5) & (D * sc < 15) & ((v - cy) / fy > np.tan(np.radians(5)))
        z = D[k]; Xc = np.stack([(u[k] - cx) / fx * z, (v[k] - cy) / fy * z, z], 1)
        cfw = im.cam_from_world() if callable(im.cam_from_world) else im.cam_from_world
        R = np.asarray(cfw.rotation.matrix()); t = np.asarray(cfw.translation)
        Xw = (Xc - t) @ R                                        # R^T (Xc − t)
        pts.setdefault(fn[:-4], []).append(Xw @ M.T + T)
    rows = []
    for pid, L in pts.items():
        if pid not in cen:
            continue
        g = fit_ground(np.concatenate(L), cen[pid])
        if g is None:
            continue
        date = json.load(open(os.path.join(PN, pid, 'meta.json'))).get('photodate_naver', '')[:10]
        rows.append({'pid': pid, 'date': date, 'h': round(g[0], 3), 'n': g[1], 'slope': round(g[2], 3), 'faces': len(L), 'mesh_h': mesh_h(pid)})
    summ = {}
    for dte in sorted({r['date'] for r in rows}):
        rs = [r for r in rows if r['date'] == dte]; h = np.array([r['h'] for r in rs])
        both = [(r['h'], r['mesh_h']) for r in rs if r['mesh_h'] is not None]
        summ[dte] = {'panos': len(rs), 'h_median': round(float(np.median(h)), 3), 'h_p25': round(float(np.percentile(h, 25)), 3),
                     'h_p75': round(float(np.percentile(h, 75)), 3),
                     'mesh_h_median': round(float(np.median([b for _, b in both])), 3) if both else None, 'mesh_panos': len(both),
                     'ratio_mvs_over_mesh': round(float(np.median([a / b for a, b in both])), 4) if both else None}
    res['sets'][name] = {'workspace': os.path.relpath(ws, os.path.join(HERE, '..')), 'model': mid, 'summary': summ, 'panos': rows}
    print(name, f'파노라마 {len(pts)} 중 {len(rows)}', json.dumps(summ, ensure_ascii=False), flush=True)
json.dump(res, open(outp, 'w'), ensure_ascii=False, indent=1)
