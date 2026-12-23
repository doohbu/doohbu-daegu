"""단지 전체 MVS 결과 모으기: 조각마다 잰 층 간격 · 높이 · 벽 자리를 동별로 모으고, 같은 동을 본 조각끼리 견준다. 숫자만 (사진 없음).
사용: ~/apt-recon/venv/bin/python -I tools/mvs_full_summary.py [--out work/mvs_full/summary.json]
- 입력: work/mvs_full/check/m<id>_facade.json · m<id>_floor.json (mvs_full.py 가 조각마다 만든다), m<id>/mvs.json,
  축척 점검 work/mvs_full/scale/range_ratio_<id>.json (조각 0 은 work/sfm_full/range_ratio_colmap0.json).
- 층 간격: 변마다 잰 주기 (자기상관 봉우리 세기 0.1 이상) 를 점 수 무게 중앙값으로. 동 값 = 모든 조각의 변을 모은 무게 중앙값.
  조각 사이 차 = 같은 동을 두 조각 이상이 쟀을 때 조각 값의 최대 − 최소.
- 높이: 조각마다 facade_check 의 '보인 입면 꼭대기' (height_m) 와 99.5 분위 (height_p995_m). 동 값 = 조각 값 중 가장 높은 것 (덜 보인 조각은 낮게 나온다).
- 벽 자리: 같은 변 (동 + 가운데 자리 1 m 안) 을 두 조각 이상이 쟀으면 조각 사이 차를 적는다 (조각마다 따로 GPS 에 맞췄으니 맞춤 오차를 보여 준다).
- 축척: COLMAP 거리 ÷ 네이버 메시 거리 (같은 광선) 중앙값 (10–20 m). 네이버 메시가 있는 조각만.
- 조각 0 에 맞춘 고침 (frag_register.py → frag_apply.py, work/mvs_full/scale/register.json) 이 있으면 조각 0 밖은 고친 점검 (m<id>_reg_*) 을 쓴다.
- 동 값 (층 간격 · 높이 · 여러 조각이 잰 벽) 에는 축척을 믿을 수 있는 조각만 넣는다 = 조각 0 과, 조각 0 에 맞춰 받아들여진 (accepted) 조각.
  못 맞춘 조각의 값은 'untrusted' 칸에 따로 적는다 (작은 조각은 GPS 축척이 틀려 층 간격이 낮게 나온다). --include-untrusted 면 모두 넣는다 (비교용).
- 메시 축척 검증: 네이버 메시가 있는 조각 (파노라마 4곳 이상) 은 s_mesh = r0 / r_조각 (r = COLMAP ÷ 메시 거리 비, 10–20 m) 을 ICP 축척 s 와 견준다.
- 조각 0 자체는 메시보다 r0 (1.0113) 배 크다. 동 값 floor_m 은 조각 0 축척이고, floor_m_mesh_scale = floor_m / r0 은 메시 축척으로 바꾼 값이다.
- 90 % 구간: floor_period.py --boot 의 변별 붓스트랩 (벽 3 m 토막 복원추출) 을 회차마다 같은 규칙 (봉우리 0.1 이상 · 점 수 무게 중앙값) 으로 모아
  동 값 · 조각별 값 · 단지 전체 중앙값의 5–95 % 를 낸다. 붓스트랩이 없는 변이 섞인 동은 구간을 내지 않는다. 축척 불확실성 (약 1 %) 은 구간에 없다.
- 메시 축척 길 (2026-11-08 08:4x, 조각 3 · 4 결과를 보기 전에 정함): 조각 0 에 맞춤이 받아들여지지 않은 조각 중 메시 비율 (10–20 m) 을 잰 파노라마가
  10곳 이상이고 사분위 폭 (p75 − p25) 이 0.02 이하인 조각은, 층 간격 · 높이에 s_mesh = r0 / r_조각 을 곱해 조각 0 축척으로 바꿔 동 값에 넣는다.
  벽 자리는 GPS 자리 그대로라 넣지 않는다. 메시는 조각 0 축척을 검증한 실제 축척 자료다 (9절: COLMAP 과 메시 1 % 안).
- 벽별 값 (floor_walls_detail) 과 벽끼리 차 (floor_wall_spread_m = 봉우리 0.2 이상 벽 둘 이상일 때 최대 − 최소): 한 동의 층높이는 벽마다 같아야 하니,
  벽끼리 차는 붓스트랩이 못 담는 벽마다의 치우침 크기를 보여 준다 (2026-11-08 08:4x 에 넣음: 조각 0 에서 103동 벽 둘이 2.56 · 2.77 m).
"""
import glob, json, os, re, sys
import numpy as np
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'work'); M = os.path.abspath(os.environ.get('SV_MVS') or os.path.join(D, 'mvs_full')); SFM = os.path.abspath(os.environ.get('SV_SFM') or os.path.join(D, 'sfm_full'))   # SV_MVS · SV_SFM (2026-11-09)
outp = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(M, 'summary.json')
ALL = '--include-untrusted' in sys.argv
mids = sorted({mm.group(1) for f in glob.glob(os.path.join(M, 'check', 'm*_facade.json')) if (mm := re.fullmatch(r'm(\d+)_facade\.json', os.path.basename(f)))}, key=int)   # m<id>_reg_facade 는 빼고
res = {'fragments': {}, 'towers': {}, 'walls_multi': [], 'note': '층 간격 · 높이 m. 동 값은 모든 조각을 모은 것. 사진 · 텍스처 없음.'}
fl_seg, ht, walls = {}, {}, {}
fl_un, ht_un = {}, {}
boot = {}          # 동 → [(조각, boot_period, boot_peak, n)] (믿는 조각의 모든 변)
wdet = {}          # 동 → 믿는 조각의 변별 값 (봉우리 0.1 아래도 적되 used=False)
nob = set()        # 붓스트랩 없는 변이 있는 동
rg = os.path.join(M, 'scale', 'register.json'); REG = json.load(open(rg))['fragments'] if os.path.exists(rg) else {}
r0 = json.load(open(os.path.join(SFM, 'range_ratio_colmap0.json')))['summary']['10-20']['median_ratio']
res['r0_colmap0_over_mesh'] = r0; res['include_untrusted'] = ALL
for m in mids:
    rg_m = REG.get(f'm{m}') or {}
    use_reg = m != '0' and bool(rg_m.get('accepted')) and os.path.exists(os.path.join(M, 'check', f'm{m}_reg_facade.json'))
    rp = os.path.join(SFM, 'range_ratio_colmap0.json') if m == '0' else os.path.join(M, 'scale', f'range_ratio_{m}.json')
    rr = json.load(open(rp))['summary']['10-20'] if os.path.exists(rp) else {}
    mesh_ok = (m != '0' and not use_reg and (rr.get('panos') or 0) >= 10 and rr.get('p25') is not None and rr['p75'] - rr['p25'] <= 0.02)
    fs = round(r0 / rr['median_ratio'], 4) if mesh_ok else 1.0          # 메시 축척 길이면 층 간격 · 높이에 곱한다
    trusted = m == '0' or use_reg or mesh_ok or ALL
    path = '조각 0' if m == '0' else ('조각 0 에 맞춤' if use_reg else ('메시 축척' if mesh_ok else None))
    tag = f'm{m}_reg' if use_reg else f'm{m}'
    fc = json.load(open(os.path.join(M, 'check', f'{tag}_facade.json')))
    fp = os.path.join(M, 'check', f'{tag}_floor.json'); fl = json.load(open(fp)) if os.path.exists(fp) else {'segments': [], 'towers': {}}
    info = json.load(open(os.path.join(M, f'm{m}', 'mvs.json')))
    res['fragments'][m] = {'images': info.get('images'), 'refs': info.get('refs'), 'points': info.get('points'), 'seconds': info.get('seconds'),
                           'walls': fc.get('all', {}).get('segments'), 'wall_offset_abs_median_m': fc.get('all', {}).get('offset_abs_median_m'),
                           'wall_mad_median_m': fc.get('all', {}).get('mad_median_m'),
                           'scale_colmap_over_naver_mesh': rr.get('median_ratio'), 'scale_panos': rr.get('panos'),
                           'floor_towers': fl.get('towers', {}), 'used_registered': use_reg, 'scale_trusted': path is not None, 'scale_path': path,
                           'mesh_scale_factor': fs if mesh_ok else None, 'scale_panos_iqr': round(rr['p75'] - rr['p25'], 4) if rr.get('p25') is not None else None,
                           'register': {k: rg_m.get(k) for k in ('s', 'theta_deg', 't_m', 'pairs', 'median_abs_m', 'icp_passes', 'se', 'overlap_towers', 'big_towers',
                                                                  'leave_one_tower_out_s', 'leave_one_tower_out_range', 'leave_one_tower_out_failed',
                                                                  'gps', 'accepted', 'reject_reasons')} if rg_m else None}
    if m != '0' and rr.get('median_ratio') and (rr.get('panos') or 0) >= 4:
        sm_ = round(r0 / rr['median_ratio'], 4); res['fragments'][m]['s_mesh'] = sm_
        if rg_m.get('s'):
            res['fragments'][m]['s_minus_s_mesh'] = round(rg_m['s'] - sm_, 4)
    sc = lambda x: None if x is None else round(x * fs, 3)
    sh = lambda x: None if x is None else round(x * fs, 1)          # 높이는 0.1 m 까지
    for s in fl['segments']:
        if s['peak_ac'] >= 0.1:
            (fl_seg if trusted else fl_un).setdefault(s['tower'], []).append((m, sc(s['period_m']), s['n'], s['peak_ac']))
        if trusted:
            wdet.setdefault(s['tower'], []).append({'frag': m, 'scale_path': path, 'period_m': sc(s['period_m']), 'peak_ac': s['peak_ac'], 'n': s['n'], 'len_m': s.get('len_m'),
                                                    'mid': s.get('mid'), 'ci90': [sc(x) for x in s['period_ci90']] if s.get('period_ci90') else None, 'used': s['peak_ac'] >= 0.1,
                                                    'period_lower': sc(s.get('period_lower')), 'peak_lower': s.get('peak_lower'),
                                                    'period_upper': sc(s.get('period_upper')), 'peak_upper': s.get('peak_upper')})
            if 'boot_period' in s:
                boot.setdefault(s['tower'], []).append((m, [x * fs for x in s['boot_period']], s['boot_peak'], s['n']))
            else:
                nob.add(s['tower'])
    for k, v in fc['towers'].items():
        (ht if trusted else ht_un).setdefault(k, []).append((m, sh(v.get('height_m')), sh(v.get('height_p995_m')), v.get('ref_height_m'), v.get('floors'), v.get('ref_is_registered')))
    if trusted and not mesh_ok:        # 메시 축척 길 조각은 GPS 자리 그대로라 벽 자리를 넣지 않는다
        for s in fc['segments']:
            walls.setdefault(s['tower'], []).append((m, np.array(s['mid']), s['offset_m'], s['mad_m'], s['n'], s['len_m']))


def wmed(vals, w):
    """점 수 무게 (정수) 중앙값 = 값을 무게만큼 되풀이한 배열의 np.median (동 값과 같은 규칙; 무게가 반반이면 가운데 둘의 평균).
    (08:5x 고침: 전에는 반반일 때 아래 값을 골라 109동이 동 값 2.47 · 모으기 2.30 으로 달랐다.)"""
    return float(np.median(np.repeat(np.asarray(vals, float), np.asarray(w, int))))


def boot_tower(segs, keep_nan=False):
    """[(조각, boot_period, boot_peak, n)] → 회차마다 봉우리 0.1 이상 변의 점 수 무게 중앙값 (회차 길이가 다르면 짧은 쪽까지)."""
    if not segs:
        return []
    B = min(len(x[1]) for x in segs); out = []
    for b in range(B):
        v = [(x[1][b], max(1, x[3] // 1000)) for x in segs if x[2][b] >= 0.1]
        if v:
            out.append(wmed([a for a, _ in v], [w for _, w in v]))
        elif keep_nan:
            out.append(np.nan)
    return out


for k in sorted(set(fl_seg) | set(ht) | set(fl_un) | set(ht_un), key=lambda q: (q.startswith('S'), q)):
    r = {}
    if k in fl_seg:
        q = fl_seg[k]; w = [max(1, n // 1000) for _, _, n, _ in q]
        per_frag = {}
        for m, p, n, a in q:
            per_frag.setdefault(m, []).append((p, max(1, n // 1000)))
        pf = {m: round(wmed([p for p, _ in v], [x for _, x in v]), 3) for m, v in per_frag.items()}
        r['floor_m'] = round(wmed([p for _, p, _, _ in q], w), 3); r['floor_walls'] = len(q); r['floor_peak_max'] = round(max(a for *_, a in q), 2)
        r['floor_by_fragment'] = pf
        if len(pf) >= 2:
            r['floor_fragment_spread_m'] = round(max(pf.values()) - min(pf.values()), 3)
        r['floor_m_mesh_scale'] = round(r['floor_m'] / r0, 3)
        if k in boot and k not in nob:
            tb = boot_tower(boot[k])
            if tb:
                r['floor_ci90'] = [round(float(np.percentile(tb, 5)), 3), round(float(np.percentile(tb, 95)), 3)]; r['floor_boot_valid'] = len(tb)
            r['floor_ci90_by_fragment'] = {}
            for mm in sorted({x[0] for x in boot[k]}, key=int):
                tf = boot_tower([x for x in boot[k] if x[0] == mm])
                if tf:
                    r['floor_ci90_by_fragment'][mm] = [round(float(np.percentile(tf, 5)), 3), round(float(np.percentile(tf, 95)), 3)]
    if k in wdet:
        r['floor_walls_detail'] = wdet[k]
        st = [w['period_m'] for w in wdet[k] if w['peak_ac'] >= 0.2]
        if len(st) >= 2:
            r['floor_wall_spread_m'] = round(max(st) - min(st), 3)
    if k in fl_un:
        pu = {}
        for m, p, n, a in fl_un[k]:
            pu.setdefault(m, []).append((p, max(1, n // 1000)))
        r['floor_untrusted_by_fragment'] = {m: round(wmed([p for p, _ in v], [x for _, x in v]), 3) for m, v in pu.items()}
    if k in ht_un:
        r['height_untrusted_by_fragment'] = {m: h for m, h, *_ in ht_un[k] if h is not None}
    if k in ht:
        hs = [(m, h, p) for m, h, p, *_ in ht[k] if h is not None]
        r['height_by_fragment'] = {m: h for m, h, p in hs}
        r['height_p995_by_fragment'] = {m: p for m, _, p, *_ in ht[k] if p is not None}
        if hs:
            r['height_m'] = max(h for _, h, _ in hs)
    src = ht.get(k) or ht_un.get(k)
    if src:
        ref = src[0]; r['ref_height_m'] = ref[3]; r['floors'] = ref[4]; r['ref_is_registered'] = bool(ref[5])
        if r.get('floor_m') and ref[4]:
            r['floors_x_floor_m'] = round(ref[4] * r['floor_m'], 1)
    res['towers'][k] = r
# 같은 변을 여러 조각이 잰 경우
for k, ws in walls.items():
    used = [False] * len(ws)
    for i, a in enumerate(ws):
        if used[i]:
            continue
        grp = [a]; used[i] = True
        for j in range(i + 1, len(ws)):
            if not used[j] and ws[j][0] != a[0] and np.linalg.norm(ws[j][1] - a[1]) < 1.0:
                grp.append(ws[j]); used[j] = True
        if len({g[0] for g in grp}) >= 2:
            offs = [g[2] for g in grp]
            res['walls_multi'].append({'tower': k, 'mid': a[1].round(1).tolist(), 'len_m': a[5], 'by_fragment': {g[0]: g[2] for g in grp},
                                       'spread_m': round(max(offs) - min(offs), 2)})
sp = [w['spread_m'] for w in res['walls_multi']]
res['walls_multi_note'] = '조각 0 에 ICP 로 맞춘 조각은 겹친 벽이 맞춤에 쓰였으니 독립 대조가 아니라 맞춤 점검이다.'
res['walls_multi_summary'] = {'walls': len(sp), 'spread_median_m': round(float(np.median(sp)), 2) if sp else None,
                              'spread_within_1m': round(float(np.mean(np.array(sp) <= 1)), 3) if sp else None}
fv = [v['floor_m'] for k, v in res['towers'].items() if v.get('floor_m') and not k.startswith('S')]
if fv:
    res['floor_all'] = {'towers': len(fv), 'median_m': round(float(np.median(fv)), 3), 'min_m': min(fv), 'max_m': max(fv),
                        'median_mesh_scale_m': round(float(np.median(fv)) / r0, 3)}
    fs_ = [v['floor_m'] for k, v in res['towers'].items() if v.get('floor_m') and not k.startswith('S') and (v.get('floor_peak_max') or 0) >= 0.2]
    if fs_:                                  # 견줌: 쓴 벽 봉우리가 0.2 이상인 동만 (규칙은 0.1 이상 모두)
        res['floor_all'].update({'towers_peak02': len(fs_), 'median_peak02_m': round(float(np.median(fs_)), 3), 'min_peak02_m': min(fs_), 'max_peak02_m': max(fs_)})
    tw_b = [k for k, v in res['towers'].items() if v.get('floor_m') and not k.startswith('S') and k in boot and k not in nob]
    if tw_b and len(tw_b) == len(fv):
        M_ = np.array([boot_tower(boot[k], keep_nan=True) for k in tw_b], dtype=float)      # 동 × 회차
        med = np.nanmedian(M_, axis=0); med = med[np.isfinite(med)]
        res['floor_all']['median_ci90'] = [round(float(np.percentile(med, 5)), 3), round(float(np.percentile(med, 95)), 3)]
ws_ = {k: v['floor_wall_spread_m'] for k, v in res['towers'].items() if 'floor_wall_spread_m' in v}
res['floor_wall_spread'] = {'towers': ws_, 'median_m': round(float(np.median(list(ws_.values()))), 3) if ws_ else None,
                            'note': '봉우리 0.2 이상 벽이 둘 이상인 동의 벽끼리 최대 − 최소 (같은 동은 층높이가 같아야 한다)'}
res['registration_check'] = {m: {'s': (f.get('register') or {}).get('s'), 's_mesh': f.get('s_mesh'), 'diff': f.get('s_minus_s_mesh'), 'accepted': (f.get('register') or {}).get('accepted')}
                             for m, f in res['fragments'].items() if f.get('s_mesh')}
json.dump(res, open(outp, 'w'), ensure_ascii=False, indent=1)
print('조각', ' '.join(mids))
for k, v in res['towers'].items():
    print(k, {kk: v[kk] for kk in ('floor_m', 'floor_ci90', 'floor_walls', 'floor_peak_max', 'floor_by_fragment', 'floor_untrusted_by_fragment', 'height_m', 'ref_height_m', 'floors') if kk in v})
print('여러 조각이 잰 벽', res['walls_multi_summary']); print('층 간격 전체', res.get('floor_all')); print('메시 축척 검증', res['registration_check'])
print('벽끼리 차', res['floor_wall_spread'])
print('믿는 조각', {m: f['scale_path'] for m, f in res['fragments'].items() if f['scale_trusted']}, '· 못 맞춘 조각', [m for m, f in res['fragments'].items() if not f['scale_trusted']])
