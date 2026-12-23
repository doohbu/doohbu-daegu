"""14절 채움 검증: 같은 Depth Pro 2 뷰 · 같은 미터 축척에서 위 · 아래 채움 DA3 만 다른 두 판 (hyb_m = s75ref, hyb_m_vo = 15-10 DA3) 을 견준다 (내부 전용).
사용: taskset -c 0-15 ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/cap_check.py <out.json>
- 메시 6곳: fused_eval.large_shape 의 깊이 있는 화소 전부 (valid) 모양 · 절대 축척 · 땅 − 수평. SXE: SfM 비 (30 m 안) · 같은 날 NCC.
- 판정 [14-1]: 모양 중앙 차가 상대 5 % 안이고, 절대 축척 |로그| 중앙 차가 1 % 안이면 15-10 DA3 채움을 19곳에 쓴다.
"""
import importlib.util, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv; sys.argv = ['x', '/dev/null']
sp = importlib.util.spec_from_file_location('fused_eval', os.path.join(HERE, 'fused_eval.py')); FE = importlib.util.module_from_spec(sp); sp.loader.exec_module(FE)
sys.argv = _argv
L = os.path.join(FE.R0, 'work', 'spot_lab', 'hyb')
res = {}
for v in ('hyb_m', 'hyb_m_vo'):
    per = {}
    for p in FE.MESH6:
        lg = FE.large_shape(os.path.join(L, f'faces_{v}', p), p)['valid']
        per[p[:8]] = dict(shape=lg['shape'], scale=lg['scale'], gmh=lg['ground_minus_horizontal'])
    fj = json.load(open(os.path.join(L, f'faces_{v}', FE.SXE, 'faces.json')))
    cj = json.load(open(os.path.join(L, f'compare_{v}_r1024', 'compare.json')))
    res[v] = dict(per=per, shape_median=round(float(np.median([x['shape'] for x in per.values()])), 5),
                  abs_log_median=round(float(np.median([abs(math.log(x['scale'])) for x in per.values()])), 4),
                  gmh_median=round(float(np.median([x['gmh'] for x in per.values()])), 4),
                  sxe_sfm30=fj['checks']['sfm_points_kept']['ratio_within_30m_median'], sxe_ncc_same=cj['summary']['같은 날 (2025-09-11)']['ncc']['da3'])
a, b = res['hyb_m'], res['hyb_m_vo']
d_shape = b['shape_median'] / a['shape_median'] - 1; d_abs = b['abs_log_median'] - a['abs_log_median']
res['verdict'] = dict(shape_rel_diff=round(d_shape, 4), abs_log_diff=round(d_abs, 4), use_spot_vo_caps=bool(abs(d_shape) <= 0.05 and abs(d_abs) <= 0.01))
json.dump(res, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
for v in ('hyb_m', 'hyb_m_vo'):
    print(v, {k: res[v][k] for k in ('shape_median', 'abs_log_median', 'gmh_median', 'sxe_sfm30', 'sxe_ncc_same')})
print('판정', res['verdict'])
