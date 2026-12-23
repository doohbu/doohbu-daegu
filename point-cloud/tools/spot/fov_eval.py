"""화각 비교 실험 평가 (spot_lab 3절): 뷰마다 DA3 거리를 같은 광선의 자기 네이버 메시 거리와 견준다 (내부 전용).
사용: taskset -c 16-23 ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/fov_eval.py <sweep 폴더> <out.json> [--workers 6] [--no-edges] [--conds a,b]
- 메시: work/panos_all/<pano>/model.npz. 카메라 원점이고, 파노라마 틀 (x 오른쪽 · y 앞 · z 위) 로는 (−x, z, y) 다 (depth_to_faces.py 와 같다).
- 광선: 뷰 화소를 간격 s (한 변 약 252 칸) 로 고른다. 그린 내부값의 광선을 R_view 로 틀에 놓고, 원점에서 메시에 쏜다.
- 빼는 광선: 메시를 못 맞힌 것, 메시 거리 1 m 아래 · 80 m 위, DA3 하늘, SAM 3 하늘 · 차 · 사람 (work/spot_vo/cube_mask_*), DA3 깊이 0 이하.
- 뷰마다 잣대: L = log(DA3 거리 / 메시 거리).
  - 축척 m = 중앙(L). 모양 오차 = 중앙 |L − m|.
  - 공통 광선 (광축에서 20° 안, 모든 화각에 똑같이 있다) 은 그 안에서 축척을 따로 맞춰 잰다. 뷰 전체도 잰다.
  - 같은 값을 DA3 자신의 초점 거리로 읽은 거리 (z × √(1 + ρ²/f_pred²)) 로도 잰다.
  - 곡선: 광축 각 · 메시 거리 · 올려본각 칸마다 중앙 (L − m).
  - 가장자리 치우침: 중앙 (L − m | 광축 각 > 0.8 × 반화각) − 중앙 (L − m | 광축 각 < 0.3 × 반화각).
  - 깊이 경계 ↔ 사진 경계 (15-8 규칙을 뷰 안에서): 로그 깊이 이웃 차 > 0.1 인 화소 가운데, 밝기 Sobel 상위 10 % 화소가 1 화소 안에 있는 비율.
- 대조 판 ref_c4r1008: 15-10 의 4장 묶음 DA3 (1008 px · 90°, work/spot_vo/da3/<pano>/da3.npz) 에서 같은 방향 12개.
- 판정 [미리 정함]: 기준 f090r2016 보다 낫다 = 6곳 가운데 5곳 이상에서 공통 광선 모양 오차가 낮고, 72뷰 중앙이 10 % 이상 낮다.
  나쁘다 = 6곳 가운데 5곳 이상에서 높고, 72뷰 중앙이 10 % 이상 높다. 그 밖은 '가르지 못함'.
"""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import multiprocessing as mp
import numpy as np
from PIL import Image
import spotlib, cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
SWS, OUTJ = sys.argv[1].split(','), sys.argv[2]; WORKERS = arg('--workers', 6); EDGES = '--no-edges' not in sys.argv; CONDS_ONLY = arg('--conds', '')
# <sweep 폴더> 는 쉼표로 여럿 줄 수 있다 (4절: fov/sweep,fov/grid). --base 로 기준 판을 바꾼다 (3절 f090r2016, 4절 ref_c4r1008).
CMAP = {}
R0 = spotlib.R0
SPOTS = ['5_zHRfaM17xovyoDA4qsuw', 'q5rT7C_T0qpY1nyhiWLQpA', 'TtDz9GvalXchPlRtixbaaw', 'gJDgd5gdh-6TMaoqItirVQ', 'ZQIJzN62lVLIyWlRhCUpjw', '8Jv2_DeAbHRybQZS0u7j-g']
DIRS = [(float(y), 0.0) for y in range(0, 360, 60)] + [(float(y), -40.0) for y in range(30, 360, 60)]
dname = lambda y, p: f'y{int(y):03d}_p{int(p):+03d}'
BASE = arg('--base', 'f090r2016')
A_BINS = [0, 10, 20, 30, 40, 50, 60, 70]
R_BINS = [1, 3, 5, 10, 20, 40, 80]
E_BINS = [-90, -30, -10, 10, 30, 90]
_C = {}


def scene(pid):
    if ('scene', pid) not in _C:
        import open3d as o3d
        mz = np.load(os.path.join(R0, 'work', 'panos_all', pid, 'model.npz')); V = mz['vertices'].astype(np.float64)
        P = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1).astype(np.float32)
        sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
        tm.vertex.positions = o3d.core.Tensor(P); tm.triangle.indices = o3d.core.Tensor(mz['faces'].astype(np.int32)); sc.add_triangles(tm)
        for k in [k for k in _C if k[0] == 'scene']:
            del _C[k]
        _C[('scene', pid)] = sc
    return _C[('scene', pid)]


def masks(pid):
    if ('mask', pid) not in _C:
        mm = {kind: {f: np.asarray(Image.open(os.path.join(R0, 'work', 'spot_vo', kind, f, pid + '.png'))) > 0 for f in cube.FACES} for kind in ('cube_mask_ignore', 'cube_mask_sky')}
        for k in [k for k in _C if k[0] == 'mask']:
            del _C[k]
        _C[('mask', pid)] = mm
    return _C[('mask', pid)]


def faces(pid):
    if ('faces', pid) not in _C:
        for k in [k for k in _C if k[0] == 'faces']:
            del _C[k]
        _C[('faces', pid)] = spotlib.load_faces(pid)
    return _C[('faces', pid)]


def face_lookup(dirs, imgs):
    res = np.zeros(len(dirs), bool); done = np.zeros(len(dirs), bool)
    for f in cube.FACES:
        d = dirs @ spotlib.FR[f].T
        ok = ~done & (d[:, 2] > 1e-6) & (np.abs(d[:, 0]) <= d[:, 2] * 1.0001) & (np.abs(d[:, 1]) <= d[:, 2] * 1.0001)
        img = imgs[f]; Hh, Ww = img.shape
        u = np.clip(((Ww / 2) * d[ok, 0] / d[ok, 2] + Ww / 2).astype(int), 0, Ww - 1); v = np.clip(((Hh / 2) * d[ok, 1] / d[ok, 2] + Hh / 2).astype(int), 0, Hh - 1)
        res[ok] = img[v, u]; done |= ok
    return res


def binmed(x, v, bins):
    out = []
    for a, b in zip(bins[:-1], bins[1:]):
        s = (x >= a) & (x < b)
        out.append(round(float(np.median(v[s])), 4) if s.sum() >= 50 else None)
    return out


def edge_prec(img, d, sky):
    from scipy import ndimage
    ld = np.log(np.where((d > 0) & ~sky, d, np.nan))
    gx = np.zeros_like(ld); gy = np.zeros_like(ld)
    gx[:, :-1] = np.abs(ld[:, 1:] - ld[:, :-1]); gy[:-1] = np.abs(ld[1:] - ld[:-1])
    g = np.fmax(gx, gy); bad = ndimage.binary_dilation(~np.isfinite(ld), iterations=1)
    de = (g > 0.1) & ~bad & np.isfinite(g)
    gr = img.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    mag = np.hypot(ndimage.sobel(gr, 1), ndimage.sobel(gr, 0)); pe = mag >= np.percentile(mag, 90)
    dist = ndimage.distance_transform_edt(~pe)[de]
    return dict(depth_edge_share=round(float(de.mean()), 5), prec_1px=round(float((dist <= 1).mean()), 4) if len(dist) else None)


def eval_view(job):
    cond, pid, y, p, d, sky, Kt, Kp, R, res, fov, H = job          # res = 가로, H = 세로 (5절 직사각형 뷰)
    s = max(1, res // 252); iu = np.arange(s // 2, res, s); iv = np.arange(s // 2, H, s)
    uu, vv = np.meshgrid(iu + 0.5, iv + 0.5); f, cx, cy = Kt[0, 0], Kt[0, 2], Kt[1, 2]
    ray = np.stack([(uu - cx) / f, (vv - cy) / f, np.ones_like(uu)], -1).reshape(-1, 3)
    nr = np.linalg.norm(ray, axis=1); dirs = (ray @ R) / nr[:, None]
    import open3d as o3d
    rays = np.concatenate([np.zeros_like(dirs), dirs], 1).astype(np.float32)
    t = scene(pid).cast_rays(o3d.core.Tensor(rays))['t_hit'].numpy()
    z = d[np.ix_(iv, iu)].reshape(-1).astype(np.float64); sk = sky[np.ix_(iv, iu)].reshape(-1)
    mk = masks(pid); bad = face_lookup(dirs, mk['cube_mask_ignore']) | face_lookup(dirs, mk['cube_mask_sky'])
    ok = np.isfinite(t) & (t >= 1) & (t <= 80) & (z > 0) & np.isfinite(z) & ~sk & ~bad
    rho2 = ((uu - cx) ** 2 + (vv - cy) ** 2).reshape(-1)
    fp = Kp[0, 0]
    rd = z * nr; rdo = z * np.sqrt(1 + rho2 / fp ** 2)
    alpha = np.degrees(np.arccos(np.clip(1 / nr, -1, 1))); elev = np.degrees(np.arcsin(np.clip(dirs[:, 2], -1, 1)))
    rec = dict(cond=cond, pano=pid, dir=dname(y, p), yaw=y, pitch=p, fov=float(fov), res=int(res), n=int(ok.sum()), f_ratio=round(float(fp / f), 4))
    if ok.sum() < 200:
        rec['skip'] = '광선 부족'
        return rec
    t, al, el = t[ok], alpha[ok], elev[ok]
    half = fov / 2
    for tag, r_ in (('', rd[ok]), ('_own', rdo[ok])):
        L = np.log(r_ / t); m = float(np.median(L)); dev = L - m
        c = al <= 20
        Lc = L[c]; mc = float(np.median(Lc)) if c.sum() >= 50 else float('nan')
        rec.update({f'scale{tag}': round(math.exp(m), 4), f'shape_all{tag}': round(float(np.median(np.abs(dev))), 5),
                    f'shape_common{tag}': round(float(np.median(np.abs(Lc - mc))), 5) if c.sum() >= 50 else None,
                    f'scale_common{tag}': round(math.exp(mc), 4) if c.sum() >= 50 else None})
        if tag == '':
            ce, ed = al < 0.3 * half, al > 0.8 * half
            rec['edge_bias'] = round(float(np.median(dev[ed]) - np.median(dev[ce])), 4) if ce.sum() >= 50 and ed.sum() >= 50 else None
            rec['curve_alpha'] = binmed(al, dev, A_BINS); rec['curve_range'] = binmed(t, dev, R_BINS); rec['curve_elev'] = binmed(el, dev, E_BINS)
        else:
            ce, ed = al < 0.3 * half, al > 0.8 * half
            rec['edge_bias_own'] = round(float(np.median(dev[ed]) - np.median(dev[ce])), 4) if ce.sum() >= 50 and ed.sum() >= 50 else None
    rec['n_common'] = int((al <= 20).sum())
    if EDGES:
        img, _ = spotlib.render(faces(pid), y, p, res, fov, H)
        rec.update(edge_prec(img, d, sky))
    return rec


def jobs_for(cond):
    out = []
    if cond == 'ref_c4r1008':
        for pid in SPOTS:
            a = np.load(os.path.join(R0, 'work', 'spot_vo', 'da3', pid, 'da3.npz'))
            yaw, pit = np.round(a['yaw']).astype(int), np.round(a['pitch']).astype(int)
            D, SK, RV, K, KP = a['depth'], a['sky'], a['R_view'], a['K'], a['pred_intrinsic']
            for (y, p) in DIRS:
                k = int(np.where((yaw == int(y)) & (pit == int(p)))[0][0])
                out.append((cond, pid, y, p, D[k].astype(np.float32), SK[k].astype(bool), K, KP[k], RV[k], D.shape[2], 90.0, D.shape[1]))
        return out
    for pid in SPOTS:
        for (y, p) in DIRS:
            f = os.path.join(CMAP[cond], cond, pid, dname(y, p) + '.npz')
            if not os.path.exists(f):
                continue
            z = np.load(f); sh = tuple(z['sky_shape'])
            sky = np.unpackbits(z['sky'])[:sh[0] * sh[1]].reshape(sh).astype(bool)
            out.append((cond, pid, y, p, z['depth'].astype(np.float32), sky, z['K_true'], z['K_pred'], z['R_view'], int(z['res']), float(z['fov']),
                        int(z['height']) if 'height' in z.files else int(z['res'])))
    return out


def summarize(recs):
    by = {}
    for r in recs:
        if 'skip' in r:
            continue
        by.setdefault(r['cond'], []).append(r)
    S = {}
    med = lambda xs: round(float(np.median([x for x in xs if x is not None])), 5) if any(x is not None for x in xs) else None
    for c, rs in by.items():
        per_spot = {pid: med([r['shape_common'] for r in rs if r['pano'] == pid]) for pid in SPOTS}
        logs = np.log([r['scale'] for r in rs])
        curves = {k: [med([r[k][i] for r in rs]) for i in range(len(rs[0][k]))] for k in ('curve_alpha', 'curve_range', 'curve_elev')}
        S[c] = dict(views=len(rs), shape_common=med([r['shape_common'] for r in rs]), shape_all=med([r['shape_all'] for r in rs]),
                    shape_common_own=med([r['shape_common_own'] for r in rs]), shape_all_own=med([r['shape_all_own'] for r in rs]),
                    edge_bias=med([r['edge_bias'] for r in rs]), edge_bias_own=med([r['edge_bias_own'] for r in rs]),
                    f_ratio=med([r['f_ratio'] for r in rs]), scale=med([r['scale'] for r in rs]), scale_spread_mad=round(float(np.median(np.abs(logs - np.median(logs)))), 4),
                    edge_prec_1px=med([r.get('prec_1px') for r in rs]), depth_edge_share=med([r.get('depth_edge_share') for r in rs]),
                    shape_common_per_spot=per_spot, **curves)
    if BASE in S:
        b = S[BASE]
        for c, v in S.items():
            if c == BASE or v['shape_common'] is None:
                continue
            lower = sum(1 for pid in SPOTS if v['shape_common_per_spot'][pid] is not None and b['shape_common_per_spot'][pid] is not None and v['shape_common_per_spot'][pid] < b['shape_common_per_spot'][pid])
            higher = sum(1 for pid in SPOTS if v['shape_common_per_spot'][pid] is not None and b['shape_common_per_spot'][pid] is not None and v['shape_common_per_spot'][pid] > b['shape_common_per_spot'][pid])
            rel = v['shape_common'] / b['shape_common'] - 1
            verdict = '기준보다 나음' if lower >= 5 and rel <= -0.10 else ('기준보다 나쁨' if higher >= 5 and rel >= 0.10 else '가르지 못함')
            v['vs_base'] = dict(spots_lower=lower, spots_higher=higher, rel_shape_common=round(rel, 4), rel_shape_all=round(v['shape_all'] / b['shape_all'] - 1, 4), verdict=verdict)
    return S


def main():
    t0 = time.time()
    for sw in SWS:
        for d in os.listdir(sw):
            if os.path.isdir(os.path.join(sw, d)) and d.startswith('f'):
                CMAP[d] = sw
    conds = sorted(CMAP) + ['ref_c4r1008']
    if CONDS_ONLY:
        conds = [c for c in conds if c in CONDS_ONLY.split(',')]
    jobs = []
    for c in conds:
        jobs += jobs_for(c)
    jobs.sort(key=lambda j: (j[1], j[0]))                  # 자리끼리 모아 메시 · 사진을 다시 읽지 않게
    print(f'뷰 {len(jobs)}개 (조건 {len(conds)}) · 읽기 {time.time() - t0:.0f}초', flush=True)
    with mp.get_context('fork').Pool(WORKERS) as pool:
        recs = pool.map(eval_view, jobs, chunksize=6)
    S = summarize(recs)
    json.dump(dict(sweeps=SWS, rule=dict(base=BASE, primary='shape_common: 공통 광선 (광축 20° 안) 의 중앙 |L − m|', verdict='5/6곳 + 72뷰 중앙 10 %'),
                   bins=dict(alpha=A_BINS, range=R_BINS, elev=E_BINS), summary=S, views=recs), open(OUTJ, 'w'), ensure_ascii=False, indent=1)
    keys = ['views', 'shape_common', 'shape_all', 'shape_common_own', 'edge_bias', 'edge_bias_own', 'f_ratio', 'scale', 'scale_spread_mad', 'edge_prec_1px']
    print('조건 | ' + ' | '.join(keys) + ' | 판정')
    for c in sorted(S):
        v = S[c]; print(c, '|', ' | '.join(str(v.get(k)) for k in keys), '|', v.get('vs_base', {}).get('verdict', '기준'), v.get('vs_base', {}).get('spots_lower', ''), v.get('vs_base', {}).get('rel_shape_common', ''))
    print(f'끝 {time.time() - t0:.0f}초', flush=True)


if __name__ == '__main__':
    main()
