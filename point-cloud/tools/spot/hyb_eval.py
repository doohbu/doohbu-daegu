"""12절 평가: 섞은 판 (hyb) 을 11절 잣대 그대로 s75ref · s90 · Depth Pro 2 옆면 묶음 (dp2_H_c4) 과 견준다 (내부 전용).
사용: taskset -c 0-15 ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/hyb_eval.py <out.json>
- 큰 모양 · 세부: fused_eval.py 의 large_shape · detail (깊이 있는 화소 전부 = valid, 세부의 공통 거리 칸 = faces_s90).
- 모서리 거리 비: dp2_eval.py 의 seams (합친 판은 합친 면 깊이, dp2_H_c4 는 땅으로 맞추기 전 면 깊이).
- 미터: faces.json 의 예측 카메라 높이 · 메시 대비 축척 ÷ abs_scale. SXE: SfM 비 (30 m 안) · 같은 날 NCC (compare_*_r1024).
- 전환선 거리 비 (12-1 에 덧붙인 잣대): rgbd.npz (등장방형, 가림판 0 만 값) 에서 전환 올려본각 위 · 아래 1° 줄의 같은 방위 화소 거리 비 |로그| 중앙.
"""
import importlib.util, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

OUTJ = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv; sys.argv = ['x', '/dev/null']
def _load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
FE = _load('fused_eval'); DE = _load('dp2_eval')
sys.argv = _argv
L = os.path.join(FE.R0, 'work', 'spot_lab'); MESH6, SXE = FE.MESH6, FE.SXE; P7 = MESH6 + [SXE]
CAL = json.load(open(os.path.join(L, 'hyb', 'calib.json'))); ELO, EHI = CAL['e_low'], CAL['e_high']
VARS = {'s75ref': (os.path.join(L, 'fused', 'faces_s75ref'), os.path.join(L, 'fused', 'compare_faces_s75ref_r1024')),
        's90': (os.path.join(L, 'fused', 'faces_s90'), os.path.join(L, 'fused', 'compare_faces_s90_r1024')),
        'dp2_H_c4': (os.path.join(L, 'dp2', 'faces_H_c4'), os.path.join(L, 'dp2', 'compare_H_c4_r1024')),
        'hyb': (os.path.join(L, 'hyb', 'faces_hyb'), os.path.join(L, 'hyb', 'compare_hyb_r1024'))}


def switch_line(sd):
    z = np.load(os.path.join(sd, 'rgbd.npz')); r = z['depth']; GH, GW = r.shape
    out = {}
    for name, e in (('low', ELO), ('high', EHI)):
        row = lambda el: int(round((90.0 - el) / 180.0 * GH - 0.5))
        a, b = r[row(e + 1.0)], r[row(e - 1.0)]
        ok = np.isfinite(a) & np.isfinite(b) & (a > 0) & (b > 0) & (a < 80) & (b < 80)
        out[name] = dict(n=int(ok.sum()), abs_log_median=round(float(np.median(np.abs(np.log(a[ok] / b[ok])))), 4) if ok.sum() >= 200 else None)
    return out


def main():
    res = dict(e_low=ELO, e_high=EHI, per={}, sxe={})
    for v, (root, cmp_) in VARS.items():
        for pid in P7:
            sd = os.path.join(root, pid)
            rec = dict(detail=FE.detail(sd, pid))
            if pid in MESH6:
                rec['large'] = FE.large_shape(sd, pid)
            fj = json.load(open(os.path.join(sd, 'faces.json')))
            rec['ground_plane'] = fj['ground_plane']; rec['checks'] = fj.get('checks'); rec['hybrid'] = fj.get('hybrid')
            M = DE.masks(pid)
            if v.startswith('dp2_'):
                Dv = np.load(os.path.join(L, 'dp2', 'views_' + v[4:], pid, 'da3.npz'))['depth']; dep = {f: Dv[k].astype(np.float32) for k, f in enumerate(DE.FACES)}
            else:
                dep = {f: np.load(os.path.join(sd, f'depth_{f}.npy')).astype(np.float32) for f in DE.FACES}
            rec['seams'] = DE.seams(dep, M)
            rec['switch'] = switch_line(sd)
            res['per'][f'{v}|{pid[:8]}'] = rec
            print(v, pid[:8], '모양', rec.get('large', {}).get('valid', {}).get('shape'), '전환선', rec['switch'], flush=True)
        d = json.load(open(os.path.join(cmp_, 'compare.json')))
        res['sxe'][v] = dict(ncc_same=d['summary']['같은 날 (2025-09-11)']['ncc']['da3'], ncc_all=d['summary']['모두']['ncc']['da3'],
                             same_day={t['name']: t['da3']['ncc'] for t in d['targets'] if t['same_day']})
    m6 = [p[:8] for p in MESH6]; p7 = [p[:8] for p in P7]
    S = {}
    for v in VARS:
        g = lambda p: res['per'][f'{v}|{p}']
        S[v] = dict(shape_valid={p: g(p)['large']['valid']['shape'] for p in m6}, gmh={p: g(p)['large']['valid']['ground_minus_horizontal'] for p in m6},
                    raw_scale={p: round(g(p)['large']['valid']['scale'] / g(p)['ground_plane']['abs_scale'], 4) for p in m6},
                    h_pred={p: round(g(p)['ground_plane']['h_pred'], 3) for p in p7},
                    far_covered={p: g(p)['detail']['bins']['25-inf']['covered'] for p in m6}, far_pool={p: g(p)['detail']['bins']['25-inf']['pool'] for p in m6},
                    far_precision_sxe=g(SXE[:8])['detail']['bins']['25-inf']['precision'], far_coverage_sxe=g(SXE[:8])['detail']['bins']['25-inf']['coverage'],
                    seam={p: g(p)['seams']['abs_log_median'] for p in p7},
                    switch_low={p: g(p)['switch']['low']['abs_log_median'] for p in p7}, switch_high={p: g(p)['switch']['high']['abs_log_median'] for p in p7},
                    sfm30=(g(SXE[:8])['checks'] or {}).get('sfm_points_kept', {}).get('ratio_within_30m_median'),
                    mesh_dist=(g(SXE[:8])['checks'] or {}).get('naver_mesh_all_valid', {}).get('dist_median_m'),
                    ncc_same=res['sxe'][v]['ncc_same'], ncc_all=res['sxe'][v]['ncc_all'])
    res['summary'] = S
    med = lambda d: round(float(np.median([x for x in d.values() if x is not None])), 4)
    V = FE.verdict
    c = dict(large=V(S['s75ref']['shape_valid'], S['hyb']['shape_valid'], False), detail=V(S['s75ref']['far_covered'], S['hyb']['far_covered'], True),
             large_vs_dp2_H_c4=V(S['dp2_H_c4']['shape_valid'], S['hyb']['shape_valid'], False))
    a, b = res['sxe']['s75ref']['same_day'], res['sxe']['hyb']['same_day']
    c['ncc_lower'] = sum(b[k] < a[k] for k in a if k in b); c['ncc_n'] = len([k for k in a if k in b])
    gm = med(S['hyb']['gmh']); c['ground_ok'] = abs(gm) <= 0.10
    sx = S['hyb']['h_pred'][SXE[:8]]; rs = med(S['hyb']['raw_scale'])
    c['metric_ok'] = bool(abs(sx / 2.40 - 1) <= 0.10 and abs(rs - 1) <= 0.10)
    sw = float(np.median([x for x in list(S['hyb']['switch_low'].values()) + list(S['hyb']['switch_high'].values()) if x is not None]))
    c['switch_median'] = round(sw, 4); c['switch_ok'] = sw <= 0.05
    c['recommend'] = bool(c['large']['verdict'] == '나음' and c['ground_ok'] and c['detail']['verdict'] == '나음' and c['ncc_lower'] < 5)
    res['verdict'] = c
    json.dump(res, open(OUTJ, 'w'), ensure_ascii=False, indent=1)
    for v, s in S.items():
        print(f'[{v}] 모양 {med(s["shape_valid"])} · 땅−수평 {med(s["gmh"])} · 메시 축척 (맞추기 전) {med(s["raw_scale"])} · 카메라 높이 SXE {s["h_pred"][SXE[:8]]} · 6곳 {[s["h_pred"][p] for p in m6]} | '
              f'25 m 밖 덮은 경계 {sum(s["far_covered"].values()):,} (SXE 덮은 비율 {s["far_coverage_sxe"]} · 정밀도 {s["far_precision_sxe"]}) | 모서리 {med(s["seam"])} · 전환선 아래 {med(s["switch_low"])} 위 {med(s["switch_high"])} | '
              f'SXE SfM {s["sfm30"]} · 메시 {s["mesh_dist"]} m · 같은 날 NCC {s["ncc_same"]} (모두 {s["ncc_all"]})', flush=True)
    print('판정', json.dumps(c, ensure_ascii=False))


if __name__ == '__main__':
    main()
