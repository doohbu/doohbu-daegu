"""두 단지 전체 MVS 판의 동 값 견주기 (2026-11-09, 12절: 11절 work/mvs_full ↔ 수집 전부 work/mvs_all). 숫자만.
사용: python3 tools/compare_mvs_runs.py <A summary.json> <B summary.json> [--out <json>] [--names A,B]
- 동마다 층 간격 (floor_m, 90 % 구간, 쓴 벽 수, 가장 센 봉우리) · 보인 꼭대기 (height_m) 를 두 판에서 나란히 적는다.
- 층 간격 차 = B − A. 두 판 모두 값이 있는 동만 센다.
- 단지 전체 (floor_all) 의 동 수 · 중앙값 · 범위 · 중앙값 90 % 구간도 나란히 적는다.
"""
import json, sys

a_p, b_p = sys.argv[1:3]
names = sys.argv[sys.argv.index('--names') + 1].split(',') if '--names' in sys.argv else ['A', 'B']
A, B = json.load(open(a_p)), json.load(open(b_p))
rows = []
for k in sorted(set(A['towers']) | set(B['towers']), key=lambda s: (len(s), s)):
    ta, tb = A['towers'].get(k, {}), B['towers'].get(k, {})
    r = {'tower': k}
    for nm, t in ((names[0], ta), (names[1], tb)):
        r[nm] = {'floor_m': t.get('floor_m'), 'floor_ci90': t.get('floor_ci90'), 'floor_walls': t.get('floor_walls'),
                 'floor_peak_max': t.get('floor_peak_max'), 'height_m': t.get('height_m')}
    fa, fb = r[names[0]]['floor_m'], r[names[1]]['floor_m']
    r['floor_diff_m'] = round(fb - fa, 3) if fa is not None and fb is not None else None
    ha, hb = r[names[0]]['height_m'], r[names[1]]['height_m']
    r['height_diff_m'] = round(hb - ha, 2) if ha is not None and hb is not None else None
    rows.append(r)
both = [r['floor_diff_m'] for r in rows if r['floor_diff_m'] is not None]
out = {'files': {names[0]: a_p, names[1]: b_p}, 'towers': rows,
       'floor_all': {names[0]: A.get('floor_all'), names[1]: B.get('floor_all')},
       'floor_towers': {names[0]: sum(r[names[0]]['floor_m'] is not None for r in rows), names[1]: sum(r[names[1]]['floor_m'] is not None for r in rows),
                        'both': len(both)},
       'floor_diff_m': {'median': sorted(both)[len(both) // 2] if both else None, 'min': min(both) if both else None, 'max': max(both) if both else None}}
if '--out' in sys.argv:
    json.dump(out, open(sys.argv[sys.argv.index('--out') + 1], 'w'), ensure_ascii=False, indent=1)
f = lambda v: '-' if v is None else (f'{v:.3f}' if isinstance(v, float) else str(v))
print(f"동 | {names[0]} 층 (90 %, 벽) | {names[1]} 층 (90 %, 벽) | 차 | {names[0]} 꼭대기 | {names[1]} 꼭대기")
for r in rows:
    a, b = r[names[0]], r[names[1]]
    if a['floor_m'] is None and b['floor_m'] is None and a['height_m'] is None and b['height_m'] is None:
        continue
    print(f"{r['tower']} | {f(a['floor_m'])} ({a['floor_ci90']}, {f(a['floor_walls'])}) | {f(b['floor_m'])} ({b['floor_ci90']}, {f(b['floor_walls'])}) | "
          f"{f(r['floor_diff_m'])} | {f(a['height_m'])} | {f(b['height_m'])}")
print('층 간격 잰 동', out['floor_towers'], '차 (B−A)', out['floor_diff_m'])
for nm in names:
    fa = out['floor_all'][nm] or {}
    print(nm, '단지:', {k: fa.get(k) for k in ('towers', 'median_m', 'min_m', 'max_m', 'median_ci90')})
