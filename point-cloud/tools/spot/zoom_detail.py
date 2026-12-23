"""7절: 화각을 줄여 사진보다 촘촘하게 그린 뷰 (디지털 줌) 가 먼 세부를 낫게 하나 — 3 · 4 · 5절의 한 장씩 결과를 사진 해상도에서 견준다 (내부 전용).
사용: OMP_NUM_THREADS=1 taskset -c 0-7 ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/zoom_detail.py <out.json> [--workers 6]
- 자리 · 방향: 자기 메시가 있는 6곳 × 12방향 (3절과 같다). 조건: fov/sweep · fov/grid · fov/phone 의 모든 판 + 4장 묶음 ref_c4r1008.
- 기준 격자: 사진 큐브 면과 같은 세밀함 (초점 1024 px) 의 760×760 격자다. 광축에서 20° 안 (모든 조건에 있다) 만 쓴다.
  뷰 방향은 조건마다 같다 (R_view 같음). 사진은 큐브 면에서 쌍선형으로 그린다.
  조건의 깊이는 같은 광선을 그 뷰에 투영해 가장 가까운 화소로 읽는다 (경계를 흐리지 않게). 거리 = z × |광선| / z성분.
- 깊이 경계 = 로그 거리 이웃 차 > 0.1 (하늘 · 20° 밖과 닿은 화소는 뺌). 하늘 = SAM 3 하늘 ∪ 그 조건의 DA3 하늘.
  사진 경계 = 밝기 Sobel 크기가 20° 안 화소의 상위 10 % (15-8 규칙과 같다).
- 잣대 (거리 칸은 자기 메시 거리로 나눈다: 10 m 안 · 10–25 m · 25 m 밖 · 메시 없음. 조건과 상관없다):
  - 덮은 사진 경계 (주 잣대) = 사진 경계 화소 (SAM 3 하늘 · 20° 밖과 닿지 않은 것, 모든 조건에 같은 모음) 가운데 1 화소 안에 깊이 경계가 있는 화소 수.
    경계 두께에 덜 민감하다.
  - within1 = 깊이 경계 화소 가운데 1 화소 안에 사진 경계가 있는 화소 수 (6절 · 15-8 잣대). 깊이 경계가 두꺼울수록 커진다.
  - 정밀도 = within1 / 깊이 경계 화소 수.
- 판정 [RESULT 7-1 에 미리 정함]: 25 m 밖 덮은 사진 경계가 6곳 중 5곳 이상에서 많고 6곳 합이 10 % 이상 많으면 '낫다' (반대는 '나쁘다').
  25 m 밖 정밀도가 6곳 합으로 0.03 넘게 떨어지면 '낫다' 라 하지 않는다 (잡음 탓일 수 있음).
"""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import multiprocessing as mp
import numpy as np
from PIL import Image
import spotlib, cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
OUTJ = sys.argv[1]; WORKERS = arg('--workers', 6)
R0 = spotlib.R0; FOVD = os.path.join(R0, 'work', 'spot_lab', 'fov')
SPOTS = ['5_zHRfaM17xovyoDA4qsuw', 'q5rT7C_T0qpY1nyhiWLQpA', 'TtDz9GvalXchPlRtixbaaw', 'gJDgd5gdh-6TMaoqItirVQ', 'ZQIJzN62lVLIyWlRhCUpjw', '8Jv2_DeAbHRybQZS0u7j-g']
DIRS = [(float(y), 0.0) for y in range(0, 360, 60)] + [(float(y), -40.0) for y in range(30, 360, 60)]
dname = lambda y, p: f'y{int(y):03d}_p{int(p):+03d}'
FREF, N, CONE = 1024.0, 760, 20.0
D_BINS = [(0, 10), (10, 25), (25, 1e9)]
bkey = lambda a, b: f'{a}-{b if b < 1e8 else "inf"}'
BKEYS = [bkey(a, b) for a, b in D_BINS] + ['nomesh']
FAR = '25-inf'
# 판정 쌍 (a → b: b 가 a 보다 나은가) [7-1]
PAIRS = [('결정: 사진 크기 75°·1568 → 키운 45°·1512', 'f075r1568', 'f045r1512'),
         ('늘리기만 45°: 854 → 1008', 'f045r854', 'f045r1008'), ('늘리기만 45°: 854 → 1512', 'f045r854', 'f045r1512'),
         ('늘리기만 60°: 1176 → 1512', 'f060r1176', 'f060r1512'), ('늘리기만 75°: 1568 → 1764', 'f075r1568', 'f075r1764'),
         ('화각만 줄이기 1512 px: 90° → 45°', 'f090r1512', 'f045r1512'), ('화각만 줄이기 1008 px: 90° → 45°', 'f090r1008', 'f045r1008'),
         ('1/4 판 → 사진 크기: 90°·1008 한 장 → 75°·1568', 'f090r1008', 'f075r1568'), ('1/4 판 → 사진 크기: 4장 묶음 → 75°·1568', 'ref_c4r1008', 'f075r1568')]


def conditions():
    C = {}
    for sw in ('sweep', 'grid', 'phone'):
        d = os.path.join(FOVD, sw)
        for c in sorted(os.listdir(d)):
            if c.startswith('f') and os.path.isdir(os.path.join(d, c)):
                C[c] = os.path.join(d, c)
    C['ref_c4r1008'] = None
    return C


def face_lookup(dirs, imgs):
    res = np.zeros(len(dirs), bool); done = np.zeros(len(dirs), bool)
    for f in cube.FACES:
        d = dirs @ spotlib.FR[f].T
        ok = ~done & (d[:, 2] > 1e-6) & (np.abs(d[:, 0]) <= d[:, 2] * 1.0001) & (np.abs(d[:, 1]) <= d[:, 2] * 1.0001)
        img = imgs[f]; Hh, Ww = img.shape
        u = np.clip(((Ww / 2) * d[ok, 0] / d[ok, 2] + Ww / 2).astype(int), 0, Ww - 1); v = np.clip(((Hh / 2) * d[ok, 1] / d[ok, 2] + Hh / 2).astype(int), 0, Hh - 1)
        res[ok] = img[v, u]; done |= ok
    return res


def binned(mask, t):
    out = {bkey(a, b): int((mask & np.isfinite(t) & (t >= a) & (t < b)).sum()) for a, b in D_BINS}
    out['nomesh'] = int((mask & ~np.isfinite(t)).sum())
    return out


def spot_job(pid):
    import open3d as o3d
    from scipy import ndimage
    t0 = time.time(); C = conditions()
    faces = spotlib.load_faces(pid)
    sky_imgs = {f: np.asarray(Image.open(os.path.join(R0, 'work', 'spot_vo', 'cube_mask_sky', f, pid + '.png'))) > 0 for f in cube.FACES}
    mz = np.load(os.path.join(R0, 'work', 'panos_all', pid, 'model.npz')); V = mz['vertices'].astype(np.float64)
    sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
    tm.vertex.positions = o3d.core.Tensor(np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1).astype(np.float32))
    tm.triangle.indices = o3d.core.Tensor(mz['faces'].astype(np.int32)); sc.add_triangles(tm)
    a = np.load(os.path.join(R0, 'work', 'spot_vo', 'da3', pid, 'da3.npz'))
    yaw, pit = np.round(a['yaw']).astype(int), np.round(a['pitch']).astype(int)
    sel = [int(np.where((yaw == int(y)) & (pit == int(p)))[0][0]) for y, p in DIRS]
    REF = dict(D=a['depth'][sel].astype(np.float32), S=a['sky'][sel].astype(bool), R=a['R_view'][sel], K=a['K'])
    del a
    jj, ii = np.meshgrid(np.arange(N) + 0.5, np.arange(N) + 0.5)
    ray = np.stack([(jj - N / 2) / FREF, (ii - N / 2) / FREF, np.ones_like(jj)], -1).reshape(-1, 3); nr = np.linalg.norm(ray, axis=1)
    cone = (np.degrees(np.arccos(1 / nr)) <= CONE).reshape(N, N)
    out = {c: dict(bins={k: dict(pool=0, covered=0, de=0, within1=0) for k in BKEYS}, views=0) for c in C}
    for k, (y, p) in enumerate(DIRS):
        z0 = np.load(os.path.join(C['f090r1008'], pid, dname(y, p) + '.npz')); R = z0['R_view']
        w = (ray @ R) / nr[:, None]
        col, _ = spotlib.sample(faces, w); gray = (col @ np.array([0.299, 0.587, 0.114], np.float32)).reshape(N, N)
        sam_sky = face_lookup(w, sky_imgs).reshape(N, N)
        t = sc.cast_rays(o3d.core.Tensor(np.concatenate([np.zeros_like(w), w], 1).astype(np.float32)))['t_hit'].numpy().reshape(N, N)
        mag = np.hypot(ndimage.sobel(gray, 1), ndimage.sobel(gray, 0)); pe = cone & (mag >= np.percentile(mag[cone], 90))
        pool = pe & ~ndimage.binary_dilation(sam_sky | ~cone, iterations=1)
        dist_pe = ndimage.distance_transform_edt(~pe)
        pool_b = binned(pool, t)
        for c, path in C.items():
            if c == 'ref_c4r1008':
                d, sky, K, Rc = REF['D'][k], REF['S'][k], REF['K'], REF['R'][k]
            else:
                fz = os.path.join(path, pid, dname(y, p) + '.npz')
                if not os.path.exists(fz):
                    continue
                z = np.load(fz); sh = tuple(z['sky_shape'])
                d = z['depth'].astype(np.float32); sky = np.unpackbits(z['sky'])[:sh[0] * sh[1]].reshape(sh).astype(bool); K, Rc = z['K_true'], z['R_view']
            H, W = d.shape
            cam = w @ Rc.T; cz = np.maximum(cam[:, 2], 1e-9)
            u = K[0, 0] * cam[:, 0] / cz + K[0, 2]; v = K[1, 1] * cam[:, 1] / cz + K[1, 2]
            ix = np.floor(u).astype(np.int64); iy = np.floor(v).astype(np.int64)
            inside = (cam[:, 2] > 0) & (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
            ixc, iyc = np.clip(ix, 0, W - 1), np.clip(iy, 0, H - 1)
            zz = d[iyc, ixc]; r = zz * np.linalg.norm(cam, axis=1) / cz
            valid = (inside & (zz > 0) & np.isfinite(zz) & ~sky[iyc, ixc]).reshape(N, N) & ~sam_sky & cone
            ld = np.full((N, N), np.nan, np.float32); ld[valid] = np.log(r.reshape(N, N)[valid])
            gx = np.zeros_like(ld); gy = np.zeros_like(ld)
            gx[:, :-1] = np.abs(ld[:, 1:] - ld[:, :-1]); gy[:-1] = np.abs(ld[1:] - ld[:-1])
            g = np.fmax(gx, gy); bad = ndimage.binary_dilation(~np.isfinite(ld), iterations=1)
            de = (g > 0.1) & ~bad & np.isfinite(g)
            dist_de = ndimage.distance_transform_edt(~de)
            covered = pool & (dist_de <= 1); within1 = de & (dist_pe <= 1)
            b_cov, b_de, b_w1 = binned(covered, t), binned(de, t), binned(within1, t)
            ob = out[c]['bins']
            for kk in BKEYS:
                ob[kk]['pool'] += pool_b[kk]; ob[kk]['covered'] += b_cov[kk]; ob[kk]['de'] += b_de[kk]; ob[kk]['within1'] += b_w1[kk]
            out[c]['views'] += 1
            out[c]['meta'] = dict(fov=float(2 * math.degrees(math.atan(W / 2 / K[0, 0]))), res=int(W), height=int(H), zoom=round(float(K[0, 0] / FREF), 3))
        print(f'{pid[:8]} {dname(y, p)} {time.time() - t0:.0f}초', flush=True)
    return dict(pano=pid, conds=out, seconds=round(time.time() - t0, 1))


def verdict(per_a, per_b, prec_a, prec_b):
    ks = [k for k in SPOTS if k in per_a and k in per_b]
    better = sum(per_b[k] > per_a[k] for k in ks); worse = sum(per_b[k] < per_a[k] for k in ks)
    rel = sum(per_b[k] for k in ks) / max(1, sum(per_a[k] for k in ks)) - 1
    v = '나음' if better >= 5 and rel >= 0.10 else ('나쁨' if worse >= 5 and rel <= -0.10 else '가르지 못함')
    note = None
    if v == '나음' and prec_b < prec_a - 0.03:
        v, note = '가르지 못함', '정밀도 0.03 넘게 떨어짐 (잡음 탓일 수 있음)'
    return dict(verdict=v, spots_more=better, spots_fewer=worse, rel_sum=round(rel, 4), precision_a=prec_a, precision_b=prec_b, note=note)


def main():
    t0 = time.time()
    with mp.get_context('fork').Pool(min(WORKERS, len(SPOTS))) as pool:
        recs = pool.map(spot_job, SPOTS, chunksize=1)
    per = {}
    for rec in recs:
        for c, v in rec['conds'].items():
            if v['views']:
                per.setdefault(c, {})[rec['pano']] = v
    S = {}
    for c, d in per.items():
        tot = {kk: {m: sum(d[p]['bins'][kk][m] for p in d) for m in ('pool', 'covered', 'de', 'within1')} for kk in BKEYS}
        for kk in BKEYS:
            tot[kk]['coverage'] = round(tot[kk]['covered'] / max(1, tot[kk]['pool']), 4); tot[kk]['precision'] = round(tot[kk]['within1'] / max(1, tot[kk]['de']), 4)
        meta = next(iter(d.values()))['meta']
        S[c] = dict(meta=meta, views=sum(d[p]['views'] for p in d), bins=tot,
                    far_covered_per_spot={p: d[p]['bins'][FAR]['covered'] for p in d}, far_within1_per_spot={p: d[p]['bins'][FAR]['within1'] for p in d})
    V = []
    for name, a, b in PAIRS:
        if a in S and b in S:
            V.append(dict(pair=name, a=a, b=b, covered=verdict(S[a]['far_covered_per_spot'], S[b]['far_covered_per_spot'], S[a]['bins'][FAR]['precision'], S[b]['bins'][FAR]['precision']),
                          within1=verdict(S[a]['far_within1_per_spot'], S[b]['far_within1_per_spot'], S[a]['bins'][FAR]['precision'], S[b]['bins'][FAR]['precision'])))
    json.dump(dict(rule=dict(grid=f'초점 {FREF:.0f} px · {N}×{N} · 광축 {CONE:.0f}° 안', primary='25 m 밖 덮은 사진 경계 (5/6곳 + 합 10 %, 정밀도 −0.03 막이)', bins=BKEYS),
                   summary=S, pairs=V, seconds=round(time.time() - t0, 1)), open(OUTJ, 'w'), ensure_ascii=False, indent=1)
    print('조건 | 배율 | 25m밖 사진경계 | 덮음 | 덮은 비율 | 깊이경계 | within1 | 정밀도 | 10-25m 덮은 비율 | 10m안 덮은 비율')
    for c in sorted(S, key=lambda c: (S[c]['meta']['zoom'])):
        f = S[c]['bins'][FAR]; m = S[c]['bins']['10-25']; n = S[c]['bins']['0-10']
        print(c, '|', S[c]['meta']['zoom'], '|', f['pool'], '|', f['covered'], '|', f['coverage'], '|', f['de'], '|', f['within1'], '|', f['precision'], '|', m['coverage'], '|', n['coverage'])
    for v in V:
        print(v['pair'], '| 덮음:', v['covered']['verdict'], v['covered']['spots_more'], v['covered']['rel_sum'], '| within1:', v['within1']['verdict'], v['within1']['rel_sum'], '| 정밀도', v['covered']['precision_a'], '→', v['covered']['precision_b'])
    print(f'끝 {time.time() - t0:.0f}초', flush=True)


if __name__ == '__main__':
    main()
