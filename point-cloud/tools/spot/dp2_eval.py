"""11절 평가: Depth Pro 2 판을 6절 잣대 그대로 s75ref · s90 과 견주고, 면 모서리의 축척 차와 미터 축척을 잰다 (내부 전용).
사용: taskset -c 0-11 ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/dp2_eval.py <out.json>
- 큰 모양 · 세부: fused_eval.py 의 large_shape · detail 을 그대로 쓴다 (세부의 공통 거리 칸 = faces_s90). Depth Pro 2 는 '깊이 있는 화소 전부' (valid) 로 견준다.
- 모서리 축척 차: 면 가장자리 화소와, 그 화소에서 1 화소 바깥 광선이 닿는 이웃 면 화소의 거리 비 |로그| 중앙 (하늘 · 차 · 사람 · 80 m 밖 뺌).
  Depth Pro 2 는 땅 평면으로 맞추기 전 면 깊이 (views_*/da3.npz) 를, DA3 판은 합친 면 깊이를 쓴다.
- 미터 축척: depth_to_faces.py 의 예측 카메라 높이 (땅 평면) 와 자기 메시 대비 축척 (맞추기 전 = 맞춘 뒤 축척 ÷ abs_scale) 을 낸다.
  메시 6곳의 실제 카메라 높이는 자기 메시에서 잰다: 카메라 아래 (올려본각 < −50°, 수평 8 m 안) 꼭짓점에 평면을 맞춘 거리.
- SXE: faces.json 의 SfM 비 (30 m 안), 다른 사진 자리 NCC (compare_*_r1024, 같은 날 8장).
"""
import importlib.util, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import spotlib, cube

OUTJ = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv; sys.argv = ['fused_eval', '/dev/null']
spec = importlib.util.spec_from_file_location('fused_eval', os.path.join(HERE, 'fused_eval.py')); FE = importlib.util.module_from_spec(spec); spec.loader.exec_module(FE)
sys.argv = _argv
R0 = spotlib.R0; L = os.path.join(R0, 'work', 'spot_lab')
MESH6, SXE = FE.MESH6, FE.SXE
P7 = MESH6 + [SXE]
DP2 = ['H_c1', 'H_c4', 'L_c1', 'L_c6']
VARS = {'s75ref': os.path.join(L, 'fused', 'faces_s75ref'), 's90': os.path.join(L, 'fused', 'faces_s90')}
VARS.update({f'dp2_{v}': os.path.join(L, 'dp2', f'faces_{v}') for v in DP2})
FACES = list(cube.FACES); FR = {f: cube.face_R(f, 0.0) for f in FACES}; N = 2048
SIDES = ['front', 'right', 'back', 'left']


def masks(pid):
    root = os.path.join(R0, 'work', 'spot_SXE' if pid == SXE else 'spot_vo')
    return {kind: {f: np.asarray(Image.open(os.path.join(root, kind, f, pid + '.png')).resize((N, N), Image.NEAREST)) > 0 for f in FACES}
            for kind in ('cube_mask_ignore', 'cube_mask_sky')}


def seams(depth, M):
    """depth: {면: (N,N) z 깊이 (0 · NaN = 없음)} → 모서리 |로그 거리 비| 중앙 · 90 분위 · 짝 수."""
    idx = np.arange(N); Ls = []; Lside = []; Ltb = []
    for f in FACES:
        for edge in 'LRTB':
            if edge == 'L':
                iu, iv, uc, vc = np.zeros(N, int), idx, np.full(N, -0.5), idx + 0.5
            elif edge == 'R':
                iu, iv, uc, vc = np.full(N, N - 1), idx, np.full(N, N + 0.5), idx + 0.5
            elif edge == 'T':
                iu, iv, uc, vc = idx, np.zeros(N, int), idx + 0.5, np.full(N, -0.5)
            else:
                iu, iv, uc, vc = idx, np.full(N, N - 1), idx + 0.5, np.full(N, N + 0.5)
            xi = (iu + 0.5 - N / 2) / (N / 2); yi = (iv + 0.5 - N / 2) / (N / 2)
            r_in = depth[f][iv, iu] * np.sqrt(1 + xi ** 2 + yi ** 2)
            ok = np.isfinite(r_in) & (r_in > 0) & (r_in < 80) & ~M['cube_mask_sky'][f][iv, iu] & ~M['cube_mask_ignore'][f][iv, iu]
            d = np.stack([(uc - N / 2) / (N / 2), (vc - N / 2) / (N / 2), np.ones(N)], 1) @ FR[f]
            r_out = np.full(N, np.nan); got = np.zeros(N, bool)
            for g in FACES:
                if g == f:
                    continue
                c = d @ FR[g].T
                h = ~got & (c[:, 2] > 1e-6) & (np.abs(c[:, 0]) <= c[:, 2]) & (np.abs(c[:, 1]) <= c[:, 2])
                if not h.any():
                    continue
                x, y = c[h, 0] / c[h, 2], c[h, 1] / c[h, 2]
                ug = np.clip(((x + 1) * N / 2).astype(int), 0, N - 1); vg = np.clip(((y + 1) * N / 2).astype(int), 0, N - 1)
                xg = (ug + 0.5 - N / 2) / (N / 2); yg = (vg + 0.5 - N / 2) / (N / 2)
                rr = depth[g][vg, ug] * np.sqrt(1 + xg ** 2 + yg ** 2)
                bad = M['cube_mask_sky'][g][vg, ug] | M['cube_mask_ignore'][g][vg, ug]
                rr[bad] = np.nan
                r_out[np.flatnonzero(h)] = rr; got |= h
                okg = h & ok & np.isfinite(r_out) & (r_out > 0) & (r_out < 80)
                (Lside if (f in SIDES and g in SIDES) else Ltb).append(np.log(r_out[okg] / r_in[okg]))
            ok &= np.isfinite(r_out) & (r_out > 0) & (r_out < 80)
            Ls.append(np.log(r_out[ok] / r_in[ok]))
    Ls = np.abs(np.concatenate(Ls)); Lside = np.abs(np.concatenate(Lside)); Ltb = np.abs(np.concatenate(Ltb))
    # 덧붙임 (첫 곳의 모서리 짝별 값을 본 뒤 더함): 옆면끼리 (4 모서리) 와 위 · 아래 면이 낀 모서리 (8) 를 따로 낸다.
    return dict(n=int(len(Ls)), abs_log_median=round(float(np.median(Ls)), 5), abs_log_p90=round(float(np.percentile(Ls, 90)), 5),
                sides_abs_log_median=round(float(np.median(Lside)), 5), top_bottom_abs_log_median=round(float(np.median(Ltb)), 5))


def face_raw_scale(D, pid, M):
    """덧붙임: 면마다 (땅 평면으로 맞추기 전) 깊이 ÷ 자기 메시 거리의 중앙 (8 화소 간격, 하늘 · 차 · 사람 뺌, 메시 1–80 m)."""
    import open3d as o3d
    mz = np.load(os.path.join(R0, 'work', 'panos_all', pid, 'model.npz')); Vv = mz['vertices'].astype(np.float64)
    P = np.stack([-Vv[:, 0], Vv[:, 2], Vv[:, 1]], 1).astype(np.float32)
    sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
    tm.vertex.positions = o3d.core.Tensor(P); tm.triangle.indices = o3d.core.Tensor(mz['faces'].astype(np.int32)); sc.add_triangles(tm)
    S8 = 8; out = {}
    for k, f in enumerate(FACES):
        d = D[k][S8 // 2::S8, S8 // 2::S8].reshape(-1).astype(np.float64)
        ray = FE.FRAY[S8 // 2::S8, S8 // 2::S8].reshape(-1, 3); nr = FE.NRM[S8 // 2::S8, S8 // 2::S8].reshape(-1)
        dun = (ray @ FR[f]) / nr[:, None]
        t = sc.cast_rays(o3d.core.Tensor(np.concatenate([np.zeros_like(dun), dun], 1).astype(np.float32)))['t_hit'].numpy()
        m = ~(M['cube_mask_sky'][f][S8 // 2::S8, S8 // 2::S8].reshape(-1) | M['cube_mask_ignore'][f][S8 // 2::S8, S8 // 2::S8].reshape(-1))
        ok = m & np.isfinite(d) & (d > 0) & np.isfinite(t) & (t >= 1) & (t <= 80)
        out[f] = round(float(np.exp(np.median(np.log(d[ok] * nr[ok] / t[ok])))), 4) if ok.sum() >= 200 else None
    return out


def mesh_cam_height(pid):
    mz = np.load(os.path.join(R0, 'work', 'panos_all', pid, 'model.npz')); V = mz['vertices'].astype(np.float64)
    P = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1)
    hd = np.hypot(P[:, 0], P[:, 1]); el = np.degrees(np.arctan2(P[:, 2], hd))
    G = P[(el < -50) & (hd < 8)]
    for _ in range(3):                                    # 평면 맞춤 → 1 m 넘게 떨어진 점 빼고 다시
        c = G.mean(0); nv = np.linalg.svd(G - c, full_matrices=False)[2][-1]
        r = np.abs((G - c) @ nv); G = G[r < max(0.1, np.percentile(r, 90))]
    return round(float(abs(c @ nv)), 3), int(len(G))


def main():
    res = dict(variants=list(VARS), per={}, seams={}, cam_h={}, sxe={})
    for v, root in VARS.items():
        for pid in P7:
            sd = os.path.join(root, pid)
            if not os.path.exists(os.path.join(sd, 'depth_front.npy')):
                continue
            rec = dict(detail=FE.detail(sd, pid))
            if pid in MESH6:
                rec['large'] = FE.large_shape(sd, pid)
            fj = json.load(open(os.path.join(sd, 'faces.json')))
            rec['ground_plane'] = fj.get('ground_plane'); rec['checks'] = fj.get('checks')
            res['per'][f'{v}|{pid[:8]}'] = rec
            M = masks(pid)
            if v.startswith('dp2_'):
                D = np.load(os.path.join(L, 'dp2', 'views_' + v[4:], pid, 'da3.npz'))['depth']
                dep = {f: D[k].astype(np.float32) for k, f in enumerate(FACES)}
                if pid in MESH6:
                    rec['face_raw_scale'] = face_raw_scale(D, pid, M)
            else:
                dep = {f: np.load(os.path.join(sd, f'depth_{f}.npy')).astype(np.float32) for f in FACES}
            res['seams'][f'{v}|{pid[:8]}'] = seams(dep, M)
            print(v, pid[:8], 'seam', res['seams'][f'{v}|{pid[:8]}'], flush=True)
    for pid in MESH6:
        res['cam_h'][pid[:8]] = mesh_cam_height(pid)
    res['cam_h'][SXE[:8]] = (2.40, None)
    for v in VARS:
        cj = os.path.join(L, 'fused', 'compare_faces_s75ref_r1024' if v == 's75ref' else 'compare_faces_s90_r1024', 'compare.json') if not v.startswith('dp2_') else os.path.join(L, 'dp2', f'compare_{v[4:]}_r1024', 'compare.json')
        if os.path.exists(cj):
            d = json.load(open(cj)); res['sxe'][v] = dict(summary=d['summary'], same_day={t['name']: t['da3']['ncc'] for t in d['targets'] if t['same_day']})
    # 요약 · 판정
    S = {}
    for v in VARS:
        rs = {p[:8]: res['per'].get(f'{v}|{p[:8]}') for p in P7}
        if any(x is None for x in rs.values()):
            continue
        m6 = [p[:8] for p in MESH6]
        tag = 'valid'
        S[v] = dict(shape_valid={p: rs[p]['large']['valid']['shape'] for p in m6},
                    shape_kept={p: rs[p]['large']['kept']['shape'] for p in m6} if not v.startswith('dp2_') else None,
                    gmh_valid={p: rs[p]['large']['valid']['ground_minus_horizontal'] for p in m6},
                    scale_after={p: rs[p]['large']['valid']['scale'] for p in m6},
                    abs_scale={p: rs[p]['ground_plane']['abs_scale'] for p in [x[:8] for x in P7]},
                    h_pred={p: round(rs[p]['ground_plane']['h_pred'], 3) for p in [x[:8] for x in P7]},
                    far_covered={p: rs[p]['detail']['bins']['25-inf']['covered'] for p in m6},
                    far_pool={p: rs[p]['detail']['bins']['25-inf']['pool'] for p in m6},
                    far_within1={p: rs[p]['detail']['bins']['25-inf']['within1'] for p in m6},
                    mid_covered={p: rs[p]['detail']['bins']['10-25']['covered'] for p in m6},
                    seam={p: res['seams'][f'{v}|{p}']['abs_log_median'] for p in [x[:8] for x in P7]},
                    seam_sides={p: res['seams'][f'{v}|{p}']['sides_abs_log_median'] for p in [x[:8] for x in P7]},
                    seam_tb={p: res['seams'][f'{v}|{p}']['top_bottom_abs_log_median'] for p in [x[:8] for x in P7]},
                    sxe_sfm30=(rs[SXE[:8]]['checks'] or {}).get('sfm_points_kept', {}).get('ratio_within_30m_median'),
                    sxe_ncc_same=(res['sxe'].get(v) or {}).get('summary', {}).get('같은 날 (2025-09-11)', {}).get('ncc', {}).get('da3'),
                    sxe_far_covered=rs[SXE[:8]]['detail']['bins']['25-inf']['covered'])
        S[v]['raw_scale'] = {p: round(S[v]['scale_after'][p] / S[v]['abs_scale'][p], 4) for p in m6}
    res['summary'] = S
    V = FE.verdict
    comps = {}
    for v in [x for x in S if x.startswith('dp2_')]:
        c = dict(large=V(S['s75ref']['shape_valid'], S[v]['shape_valid'], False), detail_covered=V(S['s75ref']['far_covered'], S[v]['far_covered'], True))
        a, b = res['sxe'].get('s75ref', {}).get('same_day', {}), res['sxe'].get(v, {}).get('same_day', {})
        c['sxe_same_day_lower'] = sum(b[k] < a[k] for k in a if k in b); c['sxe_same_day_n'] = len([k for k in a if k in b])
        comps[f'{v} 대 s75ref'] = c
    for a, b in (('dp2_H_c1', 'dp2_H_c4'), ('dp2_L_c1', 'dp2_L_c6')):
        if a in S and b in S:
            sa, sb = S[a]['seam'], S[b]['seam']
            smaller = sum(sb[p] < sa[p] for p in sa); rel = float(np.median(list(sb.values())) / np.median(list(sa.values())) - 1)
            comps[f'모서리 {b} 대 {a}'] = dict(smaller=smaller, rel=round(rel, 4), verdict='맞춤' if smaller >= 5 and rel <= -0.30 else '가르지 못함')
            for key in ('seam_sides', 'seam_tb'):
                sa, sb = S[a][key], S[b][key]
                comps[f'모서리 ({key}) {b} 대 {a}'] = dict(smaller=sum(sb[p] < sa[p] for p in sa), rel=round(float(np.median(list(sb.values())) / np.median(list(sa.values())) - 1), 4))
    res['comparisons'] = comps
    json.dump(res, open(OUTJ, 'w'), ensure_ascii=False, indent=1)
    for v, s in S.items():
        med = lambda d: round(float(np.median([x for x in d.values() if x is not None])), 4)
        print(f'[{v}] 모양 (깊이 있는 화소) {med(s["shape_valid"])} · 땅−수평 {med(s["gmh_valid"])} · 메시 축척 (맞추기 전) {med(s["raw_scale"]) } · '
              f'카메라 높이 SXE {s["h_pred"][SXE[:8]]} · 6곳 {[s["h_pred"][p[:8]] for p in MESH6]} | 25 m 밖 덮은 경계 {sum(s["far_covered"].values()):,}/{sum(s["far_pool"].values()):,} · '
              f'모서리 |로그| 중앙 {med(s["seam"])} (옆면끼리 {med(s["seam_sides"])} · 위아래 낀 {med(s["seam_tb"])}) | SXE SfM 비 {s["sxe_sfm30"]} · 같은 날 NCC {s["sxe_ncc_same"]}', flush=True)
    print('메시로 잰 실제 카메라 높이', res['cam_h'])
    for k, c in comps.items():
        print(k, c)


if __name__ == '__main__':
    main()
