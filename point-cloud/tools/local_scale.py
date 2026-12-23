"""조각 0 안의 지역 축척 점검: 층 간격을 잰 벽 둘레의 파노라마로 COLMAP 축척을 잰다. 숫자만.
사용: ~/apt-recon/venv/bin/python -I tools/local_scale.py work/mvs_full/check/m0_floor.json work/mvs_full/local_scale_m0.json
- 메시 축척: work/sfm_full/range_ratio_colmap0.json 의 파노라마별 COLMAP ÷ 네이버 메시 거리 비 (10–20 m, 없으면 5–10 · 20–40 m).
  GPS 지역 축척과 같은 구역 (벽에서 60 m 안 · 벽 길이 ± 40 m 안) 파노라마의 중앙값이다. 메시가 있는 파노라마가 3곳 미만이면 비운다. 1 보다 크면 COLMAP 이 크다 (층 간격을 이 값으로 나눠야 한다).
- GPS 지역 축척: 벽 가운데에서 60 m 안 · 벽 길이 ± 40 m 안 파노라마로 2D 닮음 (GPS ≈ s R C + t) 을 맞춘 s (잔차 3 m 넘는 곳은 빼고 세 번).
  1 보다 크면 COLMAP 이 작다. 구간은 파노라마 붓스트랩 300번의 표준편차다. 짧은 구간의 GPS 는 매끈하게 틀어져 축척에 섞이니 참고로만 쓴다.
- 벽은 floor_period.py 가 적은 변 (봉우리 0.2 이상) 이다. 파노라마 자리 · 날짜는 work/sfm_full/aligned_0.npz · 수집 세션의 meta.json (읽기만).
"""
import json, os, sys
import numpy as np
from collections import Counter
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'work')
PN = os.environ.get('SV_PANOS') or '/home/doohbu/lightlab/runs/streetview/naver/panos'   # SV_PANOS · SV_SFM (2026-11-09)
SFM = os.path.abspath(os.environ.get('SV_SFM') or os.path.join(D, 'sfm_full'))
LON0, LAT0 = 126.95936, 37.492375          # v5 scene.json info.origin
fl_p, outp = sys.argv[1:3]
fl = json.load(open(fl_p))
a = np.load(os.path.join(SFM, 'aligned_0.npz')); pids = a['pano_pids']; C = a['pano_C'][:, :2]
meta = {p: json.load(open(os.path.join(PN, p, 'meta.json'))) for p in pids}
_a, _e2 = 6378137.0, 6.69437999014e-3; _la = np.radians(LAT0)
_N = _a / np.sqrt(1 - _e2 * np.sin(_la) ** 2); _M = _a * (1 - _e2) / (1 - _e2 * np.sin(_la) ** 2) ** 1.5
kx, ky = np.radians(1) * _N * np.cos(_la), np.radians(1) * _M
G = np.array([((meta[p]['lon'] - LON0) * kx, (meta[p]['lat'] - LAT0) * ky) for p in pids])
date = np.array([meta[p].get('photodate_naver', '')[:10] for p in pids])
rr = {q['pid']: (q.get('10-20') or q.get('5-10') or q.get('20-40')) for q in json.load(open(os.path.join(SFM, 'range_ratio_colmap0.json')))['panos']}
mr = np.array([rr.get(p) or np.nan for p in pids], dtype=float)


def sim2(X, Y):
    k = np.ones(len(X), bool)
    for _ in range(3):
        A = X[k] - X[k].mean(0); B = Y[k] - Y[k].mean(0); H = A.T @ B; U, _, Vt = np.linalg.svd(H); R = (U @ Vt).T
        if np.linalg.det(R) < 0:
            Vt[1] *= -1; R = (U @ Vt).T
        s = np.trace(R @ H) / np.sum(A ** 2); t = Y[k].mean(0) - s * (R @ X[k].mean(0))
        res = np.linalg.norm(Y - (s * X @ R.T + t), axis=1); k = res < 3
    rng = np.random.default_rng(0); idx = np.where(k)[0]; bs = []
    for _ in range(300):
        j = rng.choice(idx, len(idx)); A = X[j] - X[j].mean(0); B = Y[j] - Y[j].mean(0); H = A.T @ B; U, _, Vt = np.linalg.svd(H); R = (U @ Vt).T
        if np.linalg.det(R) < 0:
            Vt[1] *= -1; R = (U @ Vt).T
        bs.append(np.trace(R @ H) / np.sum(A ** 2))
    return float(s), float(np.std(bs)), int(k.sum()), float(np.median(res[k]))


out = {'walls': [], 'note': 'mesh_ratio = COLMAP ÷ 메시 (1 보다 크면 COLMAP 이 큼), gps_scale = GPS ÷ COLMAP (1 보다 크면 COLMAP 이 작음)'}
for s in fl['segments']:
    if s['peak_ac'] < 0.2 or 'mid' not in s:
        continue
    mid = np.array(s['mid']); n = np.array(s['n_dir']); u = np.array([-n[1], n[0]])
    rel = C - mid; near = (np.abs(rel @ n) < 60) & (np.abs(rel @ u) < s['len_m'] / 2 + 40)
    m40 = near & np.isfinite(mr)
    w = {'tower': s['tower'], 'len_m': s['len_m'], 'period_m': s['period_m'], 'peak_ac': s['peak_ac'], 'ci90': s.get('period_ci90'),
         'mesh_panos': int(m40.sum()), 'mesh_ratio': round(float(np.median(mr[m40])), 4) if m40.sum() >= 3 else None,
         'dates_near': {str(k): int(v) for k, v in Counter(date[near]).most_common()}}
    if w['mesh_ratio']:
        w['period_mesh_scale_m'] = round(s['period_m'] / w['mesh_ratio'], 3)
    if near.sum() >= 6:
        gs, gse, gn, gres = sim2(C[near], G[near]); w.update({'gps_scale': round(gs, 4), 'gps_scale_se': round(gse, 4), 'gps_panos': gn, 'gps_res_m': round(gres, 2)})
    out['walls'].append(w)
    print(w['tower'], w['len_m'], w['period_m'], '메시', w['mesh_ratio'], f"({w['mesh_panos']}곳)", 'GPS', w.get('gps_scale'), '±', w.get('gps_scale_se'), w['dates_near'])
both = [(w['mesh_ratio'], w['gps_scale']) for w in out['walls'] if w['mesh_ratio'] and w.get('gps_scale')]
if both:
    dd = [g * m - 1 for m, g in both]          # 둘이 맞으면 gps_scale ≈ 1 / mesh_ratio
    out['mesh_vs_gps'] = {'walls': len(both), 'gps_times_mesh_minus_1': {'median': round(float(np.median(dd)), 4), 'min': round(float(min(dd)), 4), 'max': round(float(max(dd)), 4)}}
    print('메시와 GPS 지역 축척 차 (gps × mesh − 1)', out['mesh_vs_gps'])
mm = [w['mesh_ratio'] for w in out['walls'] if w['mesh_ratio']]
if mm:
    out['mesh_ratio_range'] = [min(mm), max(mm)]
json.dump(out, open(outp, 'w'), ensure_ascii=False, indent=1)
