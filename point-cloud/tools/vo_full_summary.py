"""VGGT 전체 실행 (4–9절) 과 VGGT-Ω 전체 실행 (vo_full_tmux.sh) 을 같은 수치로 한 표에 모은다 (내부 전용).

사용: ~/apt-recon/venv/bin/python -I vo_full_summary.py <out.json>   → 표준 출력에 마크다운 표
- VGGT 값은 그때 만든 파일을 읽는다 (work/vggt_full/*, work/sfm_full/*_vggt_vs_colmap0.json, figs/full_vggt_facade.json).
- VGGT-Ω 값은 work/vggt_omega_full/* 다. 11절 MVS 대조 (mvs_compare.json) 와 뷰 회전 일관성 (rig_views.json) 은 두 판을 함께 잰 파일이다.
- 거른 덩어리의 까닭은 vggt_graph.py 의 규칙 순서로 하나만 센다: 뷰 회전 > 20° → GPS (중앙 > 3 m 또는 최대 > 6 m) → 축척 (중앙값의 0.5–2 배 밖).
  REPORT 5절의 '회전 24 · GPS 11 · 그 밖 2' 와는 나누는 방식이 다르다 (같은 37개를 이 순서로 세면 24 · 1 · 12).
"""
import json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.join(os.path.dirname(HERE), 'work')
FIGS = os.path.join(os.path.dirname(HERE), 'figs')
VO = os.path.join(W, 'vggt_omega_full')
SRC = {
    'VGGT': {'d': os.path.join(W, 'vggt_full'), 'reproj': os.path.join(W, 'sfm_full', 'reproj_vggt_vs_colmap0.json'),
             'pose': os.path.join(W, 'sfm_full', 'pose_vggt_vs_colmap0.json'), 'facade': os.path.join(FIGS, 'full_vggt_facade.json')},
    'VGGT-Ω': {'d': VO, 'reproj': os.path.join(VO, 'reproj_vs_colmap0.json'), 'pose': os.path.join(VO, 'pose_vs_colmap0.json'),
               'facade': os.path.join(VO, 'facade.json')},
}
COLMAP_FACADE = os.path.join(FIGS, 'full_sfm_facade.json')


def load(p):
    return json.load(open(p)) if os.path.exists(p) else None


def walls_vs(A, B):
    ib = {(s['tower'], tuple(s['mid'])): s for s in B['segments']}
    pr = [(s['offset_m'], ib[(s['tower'], tuple(s['mid']))]['offset_m']) for s in A['segments']
          if (s['tower'], tuple(s['mid'])) in ib and not s['tower'].startswith('S')]
    a = np.array([p[0] for p in pr]); b = np.array([p[1] for p in pr]); d = a - b
    return {'common': len(pr), 'abs_median': round(float(np.median(np.abs(d))), 2), 'within_1m': round(float((np.abs(d) <= 1).mean()), 3),
            'corr': round(float(np.corrcoef(a, b)[0, 1]), 3)}


def summary(name, s, mvs, rig):
    d = s['d']; r = {}
    a = load(os.path.join(d, 'align_raw70.json'))
    if a:
        ch = a['chunks']; med = lambda k: float(np.median([c[k]['median'] for c in ch]))
        r['chunks'] = len(ch)
        r['good'] = sum(1 for c in ch if c['gps_res_m']['median'] < 2 and c['rig_rot_err_deg']['max'] < 15)
        r['gps_med'] = round(med('gps_res_m'), 2); r['rot_med'] = round(med('rig_rot_err_deg'), 2)
        r['spread_med'] = round(med('rig_center_spread_m'), 2)
        r['between'] = a.get('between_chunks_center_diff_m')
        fov = [c['fov_pred_deg']['median'] if isinstance(c['fov_pred_deg'], dict) else c['fov_pred_deg'] for c in ch]
        r['fov_med'] = round(float(np.median(fov)), 1)
        r['sec'] = round(float(np.median([c['seconds'] for c in ch])), 1); r['gib'] = round(float(max(c['peak_gib'] for c in ch)), 2)
    g = load(os.path.join(d, 'graph.json'))
    if g:
        why = {'회전': 0, 'GPS': 0, '축척': 0}
        for q in g['chunks_dropped']:
            why['회전' if q['rot_max'] > 20 else 'GPS' if (q['gps_med'] > 3 or q['gps_max'] > 6) else '축척'] += 1
        r['kept'] = g['chunks']; r['dropped'] = len(g['chunks_dropped']); r['drop_why'] = why
        r['panos'] = g['panos']; r['panos_total'] = g['panos_total']; r['panos_ratio'] = g['panos_ratio']
        r['before'] = g['before']; r['after'] = g['after']; r['gps_pano'] = g['gps_res_per_pano_m']; r['scale'] = g['scale_m_per_unit']
    fz = os.path.join(d, 'fused_graph.npz')
    if os.path.exists(fz):
        import zipfile
        with zipfile.ZipFile(fz) as z, z.open('P.npy') as f:
            v = np.lib.format.read_magic(f)
            r['points'] = int((np.lib.format.read_array_header_1_0 if v == (1, 0) else np.lib.format.read_array_header_2_0)(f)[0][0])
    rp = load(s['reproj'])
    if rp:
        r['reproj_med'] = rp['vggt_reproj_px']['median']; r['reproj_2px'] = rp['vggt_reproj_px']['within_2px']; r['reproj_colmap'] = rp['colmap_reproj_px_same_obs']['median']
    po = load(s['pose'])
    if po:
        r['pose'] = {'common': po['common_panos'], 'horiz': po['horiz_m']['median'], 'rot': po['rot_deg']['median'], 'yaw': po['abs_yaw_deg']['median']}
    fc = load(s['facade'])
    if fc:
        al = fc['all']
        r['facade'] = {k: al.get(k) for k in ('segments', 'offset_median_m', 'offset_abs_median_m', 'offset_within_1m', 'offset_within_2m', 'mad_median_m')}
        r['height_p995'] = al.get('height_p995_minus_v5_m'); r['height_drop'] = al.get('height_minus_v5_m')
        cf = load(COLMAP_FACADE)
        if cf:
            r['walls_vs_colmap'] = walls_vs(cf, fc)
    m = load(os.path.join(d, 'naver_mesh_check.json'))
    if m:
        r['mesh'] = {k: m['summary'][k] for k in ('panos', 'median_dist_m', 'within_0.5m_median', 'within_1m_median')}
    rr = load(os.path.join(d, 'range_ratio.json'))
    if rr:
        r['range'] = {k: v['median_ratio'] for k, v in rr['summary'].items()}
    if mvs and name in mvs:
        r['mvs'] = mvs[name]
    if rig and name in rig:
        r['rig'] = rig[name]
    return r


def main():
    mvs = load(os.path.join(VO, 'mvs_compare.json')); rig = load(os.path.join(VO, 'rig_views.json'))
    res = {n: summary(n, s, mvs, rig) for n, s in SRC.items()}
    json.dump(res, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
    V, O = res['VGGT'], res['VGGT-Ω']
    f = lambda r, fn: (fn(r) if r else '—')
    rows = [
        ('**덩어리마다 GPS 맞춤 (4절)**', None),
        ('쓸 만한 덩어리 (GPS 차 중앙 < 2 m, 뷰 회전 최대 < 15°)', lambda r: f"{r['good']}/{r['chunks']}"),
        ('GPS 차 중앙 m', lambda r: r['gps_med']),
        ('뷰 회전 오차 중앙 ° (덩어리 중앙의 중앙)', lambda r: r['rot_med']),
        ('한 파노라마 12뷰 중심 퍼짐 중앙 m', lambda r: r['spread_med']),
        ('같은 파노라마의 덩어리 사이 차 중앙 m (최대)', lambda r: f"{r['between']['median']} ({r['between']['max']})"),
        ('예측 화각 중앙 ° (참값 90°)', lambda r: r['fov_med']),
        ('덩어리당 초 · 최대 GPU GiB', lambda r: f"{r['sec']} · {r['gib']}"),
        ('**뷰 회전 일관성 (참값이 정확한 12뷰 회전)**', None),
        ('뷰 오차 중앙 ° · 15° 넘는 뷰 · 45° 넘는 뷰', lambda r: f"{r['rig']['median_deg']} · {r['rig']['over15']} · {r['rig']['over45']} (뷰 {r['rig']['views']})"),
        ('**덩어리 그래프 맞춤 (5절)**', None),
        ('거른 덩어리 (까닭: 뷰 회전 > 20° · GPS · 축척, 규칙 순서로 하나만)', lambda r: f"{r['dropped']}/{r['dropped'] + r['kept']} ({r['drop_why']['회전']} · {r['drop_why']['GPS']} · {r['drop_why']['축척']})"),
        ('등록 파노라마', lambda r: f"{r['panos']}/{r['panos_total']} ({r['panos_ratio'] * 100:.1f} %)"),
        ('맞춘 뒤 겹침 점 차 중앙 m', lambda r: r['after']['overlap_pt_m']['median']),
        ('맞춘 뒤 겹침 회전 차 중앙 °', lambda r: r['after']['overlap_rot_deg']['median']),
        ('맞춘 뒤 중력 차 중앙 °', lambda r: r['after']['gravity_deg']['median']),
        ('맞춘 뒤 땅 높이 차 중앙 m', lambda r: r['after']['ground_m']['median']),
        ('파노라마별 GPS 차 중앙 · 90 분위 · 최대 m (2 m 안)', lambda r: f"{r['gps_pano']['median']} · {r['gps_pano']['p90']} · {r['gps_pano']['max']} ({r['gps_pano']['within_2m'] * 100:.0f} %)"),
        ('덩어리 축척 중앙 m/단위 (범위)', lambda r: f"{r['scale']['median']} ({r['scale']['min']}–{r['scale']['max']})"),
        ('합친 점', lambda r: f"{r['points']:,}"),
        ('**COLMAP 대조 (6절, 가장 큰 조각 187곳)**', None),
        ('COLMAP 트랙 재투영 중앙 px (2 px 안)', lambda r: f"{r['reproj_med']} ({r['reproj_2px'] * 100:.1f} %)"),
        ('자세 차: 공통 파노라마 · 수평 m · 회전 ° · 방위 °', lambda r: f"{r['pose']['common']} · {r['pose']['horiz']} · {r['pose']['rot']} · {r['pose']['yaw']}"),
        ('**11절 MVS 대조 (365곳 30 m 안, 판마다 400만 점)**', None),
        ('MVS 3 m 안 중앙 m · 1 m 안 비율', lambda r: f"{r['mvs']['acc_near3m_median_m']} · {r['mvs']['acc_within_1m']}"),
        ('MVS 완전도 0.5 m · 1 m', lambda r: f"{r['mvs']['cmp_within_0.5m']} · {r['mvs']['cmp_within_1m']}"),
        ('**V-World 윤곽 대조 (7절)**', None),
        ('잰 벽 · 입면 − 윤곽 중앙 m · \\|차\\| 중앙 m', lambda r: f"{r['facade']['segments']} · {r['facade']['offset_median_m']} · {r['facade']['offset_abs_median_m']}"),
        ('1 m 안 · 2 m 안 · 입면 퍼짐 (MAD) m', lambda r: f"{r['facade']['offset_within_1m'] * 100:.0f} % · {r['facade']['offset_within_2m'] * 100:.0f} % · {r['facade']['mad_median_m']}"),
        ('COLMAP 과 같은 벽: 벽 수 · \\|차\\| 중앙 m · 1 m 안 · 상관', lambda r: f"{r['walls_vs_colmap']['common']} · {r['walls_vs_colmap']['abs_median']} · {r['walls_vs_colmap']['within_1m'] * 100:.0f} % · {r['walls_vs_colmap']['corr']}"),
        ('동 높이 − v5 (99.5 분위, 중앙 m · 동 수)', lambda r: f"{r['height_p995']['median']} ({r['height_p995']['n']})"),
        ('**네이버 3D 메시 대조 (9절)**', None),
        ('점 → 메시 거리 중앙 m · 0.5 m 안 · 1 m 안 (곳)', lambda r: f"{r['mesh']['median_dist_m']} · {r['mesh']['within_0.5m_median']} · {r['mesh']['within_1m_median']} ({r['mesh']['panos']})"),
        ('거리 비 (복원 ÷ 메시) 5–10 · 10–20 · 20–40 m', lambda r: ' · '.join(str(r['range'].get(k)) for k in ('5-10', '10-20', '20-40'))),
    ]
    print('| 항목 | VGGT | VGGT-Ω |\n|---|---|---|')
    for lab, fn in rows:
        if fn is None:
            print(f'| {lab} | | |'); continue
        cells = []
        for r in (V, O):
            try:
                cells.append(str(fn(r)))
            except (KeyError, TypeError):
                cells.append('—')
        print(f'| {lab} | {cells[0]} | {cells[1]} |')


if __name__ == '__main__':
    main()
