"""4절 격자 정리: fov_eval.py 결과 (sweep + grid, --base ref_c4r1008) 에서 4-1 의 미리 정한 판정을 계산한다 (내부 전용).
사용: ~/apt-recon/venv/bin/python -I work/spot_lab/tools/grid_report.py <grid_eval.json> <out.json>
- 표: 화각 (행) × 크기 (열) 의 공통 광선 모양 오차 · 뷰 전체 모양 오차 · 깊이 폭 줄임 (거리 곡선 1–3 m 칸 − 20–40 m 칸) · DA3 초점 비.
- 무너짐 [미리 정함]: 같은 화각에서 크기를 키울 때 공통 광선 오차가 72뷰 중앙으로 10 % 이상 나빠지고, 6곳 중 5곳 이상에서 나빠진다.
- 늘리기: 같은 화각에서 사진 화소 크기 판 (854 · 1176 · 1568) 과 늘린 판 (1008 · 1512 · 1764 중 사진보다 큰 것) 을 같은 규칙으로 견준다.
- 기준 대비 (ref_c4r1008): fov_eval.py 의 vs_base 를 옮긴다.
"""
import json, sys
import numpy as np

E = json.load(open(sys.argv[1])); OUT = sys.argv[2]
S = E['summary']; V = [v for v in E['views'] if 'skip' not in v]
SPOTS = sorted({v['pano'] for v in V})
FOVS = [45, 60, 75, 90, 105, 120]; SIZES = [854, 1008, 1176, 1512, 1568, 1764, 2016]
NATIVE = {45: 854, 60: 1176, 75: 1568, 90: 2016}
name = lambda f, r: f'f{f:03d}r{r}'


def compress(c):
    cr = S[c]['curve_range']
    return round(cr[0] - cr[4], 3) if cr[0] is not None and cr[4] is not None else None


def compare(a, b):
    """b 가 a 보다 나쁜가 (같은 규칙): 72뷰 중앙 비, 곳마다 비교."""
    if a not in S or b not in S:
        return None
    pa, pb = S[a]['shape_common_per_spot'], S[b]['shape_common_per_spot']
    worse = sum(1 for s in SPOTS if pb[s] > pa[s]); better = sum(1 for s in SPOTS if pb[s] < pa[s])
    rel = S[b]['shape_common'] / S[a]['shape_common'] - 1
    if worse >= 5 and rel >= 0.10:
        v = '나빠짐'
    elif better >= 5 and rel <= -0.10:
        v = '나아짐'
    else:
        v = '가르지 못함'
    return dict(a=a, b=b, rel=round(rel, 4), spots_worse=worse, spots_better=better, verdict=v)


table = {}
for f in FOVS:
    for r in SIZES:
        c = name(f, r)
        if c in S:
            table[c] = dict(fov=f, res=r, shape_common=S[c]['shape_common'], shape_all=S[c]['shape_all'], compress=compress(c), f_ratio=S[c]['f_ratio'],
                            scale=S[c]['scale'], edge_bias=S[c]['edge_bias'], edge_prec_1px=S[c]['edge_prec_1px'], vs_ref=S[c].get('vs_base'))
size_steps = []
for f in (45, 60, 75, 90):
    rs = [r for r in (1008, 1512, 1764, 2016) if name(f, r) in S]
    for r1, r2 in zip(rs[:-1], rs[1:]):
        size_steps.append(dict(fov=f, **compare(name(f, r1), name(f, r2))))
upsample = []
for f, rn in NATIVE.items():
    for r in (1008, 1512, 1764, 2016):
        if r > rn and name(f, r) in S and name(f, rn) in S:
            upsample.append(dict(fov=f, native=rn, up=r, **compare(name(f, rn), name(f, r))))
fov_at_size = {}
for r in (1008, 1512, 1764, 2016):
    row = {f: S[name(f, r)]['shape_common'] for f in FOVS if name(f, r) in S}
    if row:
        fov_at_size[r] = dict(by_fov=row, best=min(row, key=row.get))
ranked = sorted([(c, S[c]['shape_common']) for c in S], key=lambda x: x[1])
res = dict(table=table, size_steps=size_steps, upsample=upsample, fov_at_size=fov_at_size, ranked=ranked[:8],
           ref=dict(shape_common=S['ref_c4r1008']['shape_common'], shape_all=S['ref_c4r1008']['shape_all'], compress=compress('ref_c4r1008')))
json.dump(res, open(OUT, 'w'), ensure_ascii=False, indent=1)
print('공통 광선 오차 % (행 화각, 열 크기):')
print('화각 | ' + ' | '.join(str(r) for r in SIZES))
for f in FOVS:
    print(f'{f}° | ' + ' | '.join((f"{table[name(f, r)]['shape_common'] * 100:.1f}" if name(f, r) in table else '–') for r in SIZES))
print('뷰 전체 오차 %:')
for f in FOVS:
    print(f'{f}° | ' + ' | '.join((f"{table[name(f, r)]['shape_all'] * 100:.1f}" if name(f, r) in table else '–') for r in SIZES))
print('깊이 폭 줄임 (1–3 m − 20–40 m):')
for f in FOVS:
    print(f'{f}° | ' + ' | '.join((str(table[name(f, r)]['compress']) if name(f, r) in table else '–') for r in SIZES))
print('DA3 초점 비:')
for f in FOVS:
    print(f'{f}° | ' + ' | '.join((str(table[name(f, r)]['f_ratio']) if name(f, r) in table else '–') for r in SIZES))
print('크기를 키울 때:'); [print(' ', s) for s in size_steps]
print('늘리기:'); [print(' ', s) for s in upsample]
print('크기마다 가장 좋은 화각:', {r: v['best'] for r, v in fov_at_size.items()})
print('기준 대비 (ref_c4r1008 공통 %.1f %%):' % (S['ref_c4r1008']['shape_common'] * 100))
for c, v in ranked[:8]:
    vb = S[c].get('vs_base', {})
    print(f'  {c}: {v * 100:.1f} % · {vb.get("verdict", "기준")} (낮은 곳 {vb.get("spots_lower", "")}, 비 {vb.get("rel_shape_common", "")})')
