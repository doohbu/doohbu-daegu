"""14절 평가: 섞은 판 19곳 (hyb19) 의 정합 · 위에서 본 판을 15-10 (spot_vo, DA3 판) 과 같은 잣대로 견준다 (내부 전용).
사용: ~/apt-recon/venv/bin/python -I work/spot_lab/tools/hyb19_eval.py <out.json>
- register.json: 깊이 일치 5 % 안 · 겹침 거리 중앙 · 다른 파노라마 점 → 네이버 메시 (중앙 · 0.5 m 안) · 같은 파노라마 점 → 메시.
- topdown_<판>/meta.json: 땅 판 밀림 (믿을 쌍의 |밀림| 중앙) · 땅 높이 차 (카메라 5 m 안 칸 중앙) · 덮인 칸.
- 판정 [14-1]: 섞은 판 G 대 15-10 G — 메시 거리 10 % 이상 작음 + 깊이 일치 상대 10 % 이상 높음 + 길 표시 밀림 0.05 m 넘게 커지지 않음 = '나음'.
"""
import json, os, sys
R0 = '/home/doohbu/lightlab/runs/streetview-recon/work'
SRC = {'15-10': os.path.join(R0, 'spot_vo'), 'hyb': os.path.join(R0, 'spot_lab', 'hyb19')}


def load(tag, var):
    r = json.load(open(os.path.join(SRC[tag], 'register', 'register.json')))['metrics'][var]
    out = dict(depth5=r['depth_within_5pct'], overlap_m=r['median_m'], mesh_others_m=r['naver_mesh']['others_median_m'],
               mesh_others_05=r['naver_mesh']['others_within_0_5'], mesh_own_m=r['naver_mesh']['own_median_m'], pairs=r['pairs'])
    td = os.path.join(SRC[tag], f'topdown_{var}', 'meta.json')
    if os.path.exists(td):
        m = json.load(open(td))
        ps = m.get('ground_shift') or {}
        out.update(shift_m=ps.get('shift_abs_median_m'), shift_reliable=ps.get('reliable'), shift_pairs=ps.get('pairs'),
                   ground_std5_m=(m.get('ground_std') or {}).get('within_5m_of_a_camera_median_m'),
                   cover={k: v['ground'] for k, v in m['cover'].items()}, cover_box=m.get('cover_box'))
    return out


res = {}
for tag, vars_ in (('15-10', ('A', 'B', 'E', 'G')), ('hyb', ('A', 'B', 'E', 'G'))):
    for v in vars_:
        try:
            res[f'{tag} {v}'] = load(tag, v)
        except (KeyError, FileNotFoundError) as e:
            res[f'{tag} {v}'] = dict(missing=str(e))
a, b = res['15-10 G'], res['hyb G']
mesh_rel = b['mesh_others_m'] / a['mesh_others_m'] - 1; dep_rel = b['depth5'] / a['depth5'] - 1
shift_ok = (b.get('shift_m') is not None and a.get('shift_m') is not None and b['shift_m'] - a['shift_m'] <= 0.05)
verdict = '나음' if (mesh_rel <= -0.10 and dep_rel >= 0.10 and shift_ok) else ('나쁨' if (mesh_rel >= 0.10 and dep_rel <= -0.10) else '가르지 못함')
ab = dict(mesh_rel=round(res['hyb B']['mesh_others_m'] / res['hyb A']['mesh_others_m'] - 1, 4), depth5_rel=round(res['hyb B']['depth5'] / res['hyb A']['depth5'] - 1, 4))
res['verdict'] = dict(g_vs_g=dict(mesh_rel=round(mesh_rel, 4), depth5_rel=round(dep_rel, 4), shift_diff_m=round(b['shift_m'] - a['shift_m'], 3) if shift_ok or b.get('shift_m') else None,
                                  verdict=verdict), hyb_B_vs_A=ab)
json.dump(res, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
for k, v in res.items():
    print(k, v)
