"""6절 평가: 합친 면 깊이 (tools/depth_to_faces.py 결과, 면 2048×2048 · 사진과 1:1) 를 자기 메시 (큰 모양) 와 사진 경계 (세부) 로 견준다 (내부 전용).
사용: taskset -c 16-23 ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/fused_eval.py <out.json> [--workers 7]
- 판: fused/faces_s75 · faces_s75ref · faces_s90 (7곳), ref_c4 = 15-10 의 4장 묶음 90° (work/spot_vo/faces/, 메시 6곳),
  SXE 의 15-8 판 둘 (work/spot_SXE/da3_faces1008 · da3_faces_guided).
- 큰 모양 (메시 6곳): 면 여섯의 화소를 8 칸 간격으로 골라, 파노라마 틀의 광선으로 자기 메시에 쏜다 (메시는 (−x, z, y) 로 틀에 놓인다).
  면 깊이의 거리 r = depth × |광선|. 남긴 화소 (가림판 0 · 퍼짐 ≤ 0.05 · 표본 ≥ 3) 와 깊이 있는 화소 (가림판 0) 를 따로 잰다.
  L = log(r / 메시 거리). 자리마다 축척 m = 중앙(L). 파노라마 모양 오차 = 중앙 |L − m|. 메시 거리 1–80 m 광선만 쓴다.
  곡선: 메시 거리 · 올려본각 칸마다 중앙 (L − m). 땅 − 수평 = 칸 (−90, −30) − 칸 (−10, 10).
- 세부 (7곳): 옆면 넷 (앞 · 오른쪽 · 뒤 · 왼쪽) 에 15-8 규칙 (tools/fig_face_depth.py) 을 쓴다.
  깊이 경계 = 로그 깊이 이웃 차 > 0.1 (하늘 · 표본 없음과 닿은 화소는 뺌). 사진 경계 = 밝기 Sobel 크기가 그 면의 상위 10 %.
  깊이 경계 화소 가운데 사진 경계가 1 화소 안에 있는 화소 수와 비율을, 그 화소의 거리 칸 (10 m 안 · 10–25 m · 25 m 밖) 별로 센다.
  차 · 사람 자리도 깊이를 쓴다 (15-8 과 같다). 옆면에서 25 m 밖 남긴 화소의 비율도 낸다.
  덧붙임 (7절과 같은 보조 잣대, 6절 결과를 보기 전): 덮은 사진 경계 = 사진 경계 화소 (하늘과 닿지 않은 것) 가운데 1 화소 안에 깊이 경계가 있는 수.
  깊이 경계 두께에 덜 민감하다. 거리 칸은 faces_s90 면 깊이로 나눈다 (모든 판에 같은 모음). 판정 규칙은 바꾸지 않는다.
- 판정 [6-1 에 미리 정함]: 큰 모양은 6곳 중 5곳 이상 + 6곳 중앙 10 %, 세부는 25 m 밖 1 화소 안 깊이 경계 수가 6곳 중 5곳 이상 + 6곳 합 10 %.
"""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import multiprocessing as mp
import numpy as np
from PIL import Image
import spotlib, cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
OUTJ = sys.argv[1]; WORKERS = arg('--workers', 7)
R0 = spotlib.R0; F = os.path.join(R0, 'work', 'spot_lab', 'fused')
MESH6 = ['5_zHRfaM17xovyoDA4qsuw', 'q5rT7C_T0qpY1nyhiWLQpA', 'TtDz9GvalXchPlRtixbaaw', 'gJDgd5gdh-6TMaoqItirVQ', 'ZQIJzN62lVLIyWlRhCUpjw', '8Jv2_DeAbHRybQZS0u7j-g']
SXE = 'SXE-8TBCNqMLn0QonR2xRg'
SIDES = ['front', 'right', 'back', 'left']
R_BINS = [1, 3, 5, 10, 20, 40, 80]; E_BINS = [-90, -30, -10, 10, 30, 90]; D_BINS = [(0, 10), (10, 25), (25, 1e9)]
FN = 2048
fj, fi = np.meshgrid(np.arange(FN) + 0.5, np.arange(FN) + 0.5)
FRAY = np.stack([(fj - FN / 2) / (FN / 2), (fi - FN / 2) / (FN / 2), np.ones_like(fj)], -1)
NRM = np.linalg.norm(FRAY, axis=-1).astype(np.float32)
del fj, fi


def src_dir(var, pid):
    if var == 'ref_c4':
        return os.path.join(R0, 'work', 'spot_vo', 'faces', pid)
    if var in ('sxe_faces1008', 'sxe_guided'):
        return os.path.join(R0, 'work', 'spot_SXE', {'sxe_faces1008': 'da3_faces1008', 'sxe_guided': 'da3_faces_guided'}[var])
    return os.path.join(F, var, pid)


def binmed(x, v, bins):
    return [round(float(np.median(v[(x >= a) & (x < b)])), 4) if ((x >= a) & (x < b)).sum() >= 200 else None for a, b in zip(bins[:-1], bins[1:])]


def large_shape(sd, pid):
    import open3d as o3d
    mz = np.load(os.path.join(R0, 'work', 'panos_all', pid, 'model.npz')); V = mz['vertices'].astype(np.float64)
    P = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1).astype(np.float32)
    sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
    tm.vertex.positions = o3d.core.Tensor(P); tm.triangle.indices = o3d.core.Tensor(mz['faces'].astype(np.int32)); sc.add_triangles(tm)
    S = 8; Lk, Lv, Tk, Tv, Ek, Ev = [], [], [], [], [], []
    for f in cube.FACES:
        d = np.load(os.path.join(sd, f'depth_{f}.npy'))[S // 2::S, S // 2::S]
        sp = np.load(os.path.join(sd, f'spread_{f}.npy'))[S // 2::S, S // 2::S].astype(np.float32)
        n = np.load(os.path.join(sd, f'n_{f}.npy'))[S // 2::S, S // 2::S]
        m = np.asarray(Image.open(os.path.join(sd, f'mask_{f}.png')))[S // 2::S, S // 2::S]
        ray = FRAY[S // 2::S, S // 2::S].reshape(-1, 3); nr = NRM[S // 2::S, S // 2::S].reshape(-1)
        dun = (ray @ spotlib.FR[f]) / nr[:, None]
        t = sc.cast_rays(o3d.core.Tensor(np.concatenate([np.zeros_like(dun), dun], 1).astype(np.float32)))['t_hit'].numpy()
        r = d.reshape(-1) * nr
        valid = (m.reshape(-1) == 0) & np.isfinite(r) & (r > 0) & np.isfinite(t) & (t >= 1) & (t <= 80)
        kept = valid & (sp.reshape(-1) <= 0.05) & (n.reshape(-1) >= 3)
        L = np.log(np.where(valid, r, 1) / np.where(valid, t, 1)); el = np.degrees(np.arcsin(np.clip(dun[:, 2], -1, 1)))
        Lk.append(L[kept]); Tk.append(t[kept]); Ek.append(el[kept]); Lv.append(L[valid]); Tv.append(t[valid]); Ev.append(el[valid])
    out = {}
    for tag, L, T, E in (('kept', Lk, Tk, Ek), ('valid', Lv, Tv, Ev)):
        L, T, E = np.concatenate(L), np.concatenate(T), np.concatenate(E)
        m_ = float(np.median(L)); dev = L - m_
        ce = binmed(E, dev, E_BINS)
        out[tag] = dict(n=int(len(L)), scale=round(math.exp(m_), 4), shape=round(float(np.median(np.abs(dev))), 5), within5=round(float((np.abs(dev) < 0.05).mean()), 4),
                        curve_range=binmed(T, dev, R_BINS), curve_elev=ce,
                        ground_minus_horizontal=round(ce[0] - ce[2], 4) if ce[0] is not None and ce[2] is not None else None)
    return out


def detail(sd, pid):
    from scipy import ndimage
    res = {f'{a}-{b if b < 1e8 else "inf"}': dict(edges=0, within1=0, pool=0, covered=0) for a, b in D_BINS}
    far_kept, side_px = 0, 0
    for f in SIDES:
        d = np.load(os.path.join(sd, f'depth_{f}.npy')).astype(np.float32)
        m = np.asarray(Image.open(os.path.join(sd, f'mask_{f}.png')))
        sp = np.load(os.path.join(sd, f'spread_{f}.npy')).astype(np.float32); n = np.load(os.path.join(sd, f'n_{f}.npy'))
        d = d.copy(); d[(m == 1) | (m == 3)] = np.nan
        ld = np.log(d); gx = np.zeros_like(ld); gy = np.zeros_like(ld)
        gx[:, :-1] = np.abs(ld[:, 1:] - ld[:, :-1]); gy[:-1] = np.abs(ld[1:] - ld[:-1])
        g = np.fmax(gx, gy); bad = ndimage.binary_dilation(~np.isfinite(ld), iterations=1)
        de = (g > 0.1) & ~bad & np.isfinite(g)
        im = np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pid, f + '.jpg')).convert('RGB')).astype(np.float32)
        gr = im @ np.array([0.299, 0.587, 0.114], np.float32)
        mag = np.hypot(ndimage.sobel(gr, 1), ndimage.sobel(gr, 0)); pe = mag >= np.percentile(mag, 90)
        dist = ndimage.distance_transform_edt(~pe)
        r = d * NRM
        r90 = np.load(os.path.join(F, 'faces_s90', pid, f'depth_{f}.npy')).astype(np.float32) * NRM
        pool = pe & ~ndimage.binary_dilation(m == 1, iterations=1); cov = pool & (ndimage.distance_transform_edt(~de) <= 1)
        for a, b in D_BINS:
            s = de & (r >= a) & (r < b)
            k = f'{a}-{b if b < 1e8 else "inf"}'
            res[k]['edges'] += int(s.sum()); res[k]['within1'] += int((dist[s] <= 1).sum())
            sb = (r90 >= a) & (r90 < b); res[k]['pool'] += int((pool & sb).sum()); res[k]['covered'] += int((cov & sb).sum())
        keep = (m == 0) & (sp <= 0.05) & (n >= 3)
        far_kept += int((keep & (r > 25)).sum()); side_px += FN * FN
    for k in res:
        res[k]['precision'] = round(res[k]['within1'] / max(1, res[k]['edges']), 4); res[k]['coverage'] = round(res[k]['covered'] / max(1, res[k]['pool']), 4)
    return dict(bins=res, far_kept_share=round(far_kept / side_px, 5))


def job(args):
    var, pid = args
    sd = src_dir(var, pid)
    if not os.path.exists(os.path.join(sd, 'depth_front.npy')):
        return dict(var=var, pano=pid, skip='없음')
    rec = dict(var=var, pano=pid, src=sd)
    t0 = time.time()
    if pid in MESH6:
        rec['large'] = large_shape(sd, pid)
    rec['detail'] = detail(sd, pid)
    fj_ = os.path.join(sd, 'faces.json')
    if os.path.exists(fj_):
        rec['faces_checks'] = json.load(open(fj_)).get('checks')
    rec['seconds'] = round(time.time() - t0, 1)
    return rec


def verdict(per_a, per_b, higher_is_better, sums=None):
    """b 가 a 보다 나은가: 6곳 중 5곳 이상 + 중앙 (또는 합) 10 %."""
    ks = [k for k in per_a if per_a[k] is not None and per_b.get(k) is not None]
    if higher_is_better:
        better = sum(per_b[k] > per_a[k] for k in ks); worse = sum(per_b[k] < per_a[k] for k in ks)
        rel = sum(per_b[k] for k in ks) / max(1e-9, sum(per_a[k] for k in ks)) - 1
        v = '나음' if better >= 5 and rel >= 0.10 else ('나쁨' if worse >= 5 and rel <= -0.10 else '가르지 못함')
    else:
        better = sum(per_b[k] < per_a[k] for k in ks); worse = sum(per_b[k] > per_a[k] for k in ks)
        rel = float(np.median([per_b[k] for k in ks])) / float(np.median([per_a[k] for k in ks])) - 1
        v = '나음' if better >= 5 and rel <= -0.10 else ('나쁨' if worse >= 5 and rel >= 0.10 else '가르지 못함')
    return dict(better=better, worse=worse, rel=round(rel, 4), verdict=v)


def main():
    jobs = [(v, p) for v in ('faces_s75', 'faces_s75ref', 'faces_s90') for p in MESH6 + [SXE]] + [('ref_c4', p) for p in MESH6] + [('sxe_faces1008', SXE), ('sxe_guided', SXE)]
    with mp.get_context('fork').Pool(WORKERS) as pool:
        recs = pool.map(job, jobs, chunksize=1)
    R = {(r['var'], r['pano']): r for r in recs if 'skip' not in r}
    vars6 = ['faces_s75', 'faces_s75ref', 'faces_s90', 'ref_c4']
    summ = {}
    for v in vars6:
        rs = [R[(v, p)] for p in MESH6 if (v, p) in R]
        if not rs:
            continue
        summ[v] = dict(spots=len(rs),
                       shape_kept=round(float(np.median([r['large']['kept']['shape'] for r in rs])), 5),
                       shape_valid=round(float(np.median([r['large']['valid']['shape'] for r in rs])), 5),
                       ground_minus_horizontal=round(float(np.median([r['large']['kept']['ground_minus_horizontal'] for r in rs])), 4),
                       scale=round(float(np.median([r['large']['kept']['scale'] for r in rs])), 4),
                       far_edges_within1=int(sum(r['detail']['bins']['25-inf']['within1'] for r in rs)),
                       far_edges_precision=round(sum(r['detail']['bins']['25-inf']['within1'] for r in rs) / max(1, sum(r['detail']['bins']['25-inf']['edges'] for r in rs)), 4),
                       far_covered=int(sum(r['detail']['bins']['25-inf']['covered'] for r in rs)), far_pool=int(sum(r['detail']['bins']['25-inf']['pool'] for r in rs)),
                       mid_covered=int(sum(r['detail']['bins']['10-25']['covered'] for r in rs)), mid_pool=int(sum(r['detail']['bins']['10-25']['pool'] for r in rs)),
                       mid_edges_within1=int(sum(r['detail']['bins']['10-25']['within1'] for r in rs)),
                       near_edges_within1=int(sum(r['detail']['bins']['0-10']['within1'] for r in rs)),
                       far_kept_share=round(float(np.median([r['detail']['far_kept_share'] for r in rs])), 5),
                       per_spot_shape={p[:8]: R[(v, p)]['large']['kept']['shape'] for p in MESH6 if (v, p) in R},
                       per_spot_far_within1={p[:8]: R[(v, p)]['detail']['bins']['25-inf']['within1'] for p in MESH6 if (v, p) in R},
                       per_spot_far_covered={p[:8]: R[(v, p)]['detail']['bins']['25-inf']['covered'] for p in MESH6 if (v, p) in R})
    comps = {}
    for a, b in (('faces_s75', 'faces_s75ref'), ('faces_s90', 'faces_s75'), ('faces_s90', 'faces_s75ref'), ('ref_c4', 'faces_s75'), ('ref_c4', 'faces_s75ref'), ('ref_c4', 'faces_s90')):
        if a in summ and b in summ:
            comps[f'{b} 대 {a}'] = dict(large=verdict(summ[a]['per_spot_shape'], summ[b]['per_spot_shape'], False),
                                        detail=verdict(summ[a]['per_spot_far_within1'], summ[b]['per_spot_far_within1'], True),
                                        detail_covered_aux=verdict(summ[a]['per_spot_far_covered'], summ[b]['per_spot_far_covered'], True))
    sxe = {v: dict(detail=R[(v, SXE)]['detail'], checks=R[(v, SXE)].get('faces_checks')) for v in ('faces_s75', 'faces_s75ref', 'faces_s90', 'sxe_faces1008', 'sxe_guided') if (v, SXE) in R}
    json.dump(dict(summary=summ, comparisons=comps, sxe=sxe, records=recs), open(OUTJ, 'w'), ensure_ascii=False, indent=1)
    for v, s in summ.items():
        print(v, json.dumps({k: s[k] for k in s if not k.startswith('per_')}, ensure_ascii=False))
    for k, c in comps.items():
        print(k, '| 큰 모양', c['large'], '| 세부', c['detail'], '| 보조 덮음', c['detail_covered_aux'])
    for v, s in sxe.items():
        b = s['detail']['bins']; ch = s['checks'] or {}
        print('SXE', v, '| 1px 안 깊이 경계 (10 m 안 · 10–25 · 25 m 밖):', b['0-10']['within1'], b['10-25']['within1'], b['25-inf']['within1'],
              '| 정밀도', b['0-10']['precision'], b['10-25']['precision'], b['25-inf']['precision'], '| 덮은 비율', b['0-10']['coverage'], b['10-25']['coverage'], b['25-inf']['coverage'],
              '| 25 m 밖 남김', s['detail']['far_kept_share'],
              '| SfM 30 m 안', (ch.get('sfm_points_kept') or {}).get('ratio_within_30m_median'), '| 메시', (ch.get('naver_mesh_kept') or {}).get('dist_median_m'))


if __name__ == '__main__':
    main()
