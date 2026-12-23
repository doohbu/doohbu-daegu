"""입면 점의 높이 분포 주기 (층높이) 를 자기상관으로 잰다. facade_check 와 같은 변 · 같은 벽 앞 땅 규칙.
사용: ~/apt-recon/venv/bin/python -I floor_period.py <points.npz> <facade.json> <out.json> [--band 6,36]
- 변마다: 입면 자리 (facade.json offset) ± 0.8 m 안, 벽 앞 땅 위 band 높이 점의 z 히스토그램 (5 cm 칸) → 1.5 m 이동 평균 빼기 → 자기상관 → 2.2–3.6 m 에서 가장 높은 봉우리.
- 동마다: 변 값의 점 수 무게 중앙값. 봉우리 세기 (자기상관 값) 도 적는다 (0.1 아래는 믿지 않음).
- --boot B (기본 0 = 끔): 벽을 따라 3 m 토막으로 나눠 토막째 복원추출 (block bootstrap) 을 B 번 해 변 · 동 값의 90 % 구간을 적는다.
  점 하나씩 뽑으면 이웃 화소의 MVS 점이 서로 엮여 있어 구간이 좁게 나온다. 토막은 세로 기둥을 통째로 담아 층 무늬는 그대로 둔다.
  변마다 boot_period · boot_peak (B 개) 를 남겨 mvs_full_summary.py 가 조각을 모은 동 값의 구간도 같은 방식으로 낸다.
  (2026-11-08 05:4x 에 넣음: 같은 점의 70 % 표본으로 봉우리 0.18–0.20 인 벽이 2.54 ↔ 2.35 m 로 갈렸다.)
- 변마다 아래 · 위 반쪽 높이 구간 (6–21 · 21–36 m) 의 주기도 따로 적는다 (period_lower · period_upper, 값에는 안 씀; 08:5x 에 넣음).
"""
import json, os, sys, zlib
import numpy as np

a = np.load(sys.argv[1]); fc = json.load(open(sys.argv[2])); outp = sys.argv[3]
band = tuple(map(float, sys.argv[sys.argv.index('--band') + 1].split(','))) if '--band' in sys.argv else (6.0, 36.0)
P = a['P'].astype(np.float64)
_mx = int(sys.argv[sys.argv.index('--max-points') + 1]) if '--max-points' in sys.argv else 4_000_000
if len(P) > _mx:
    P = P[np.sort(np.random.default_rng(0).choice(len(P), _mx, replace=False))]
res = {'segments': [], 'towers': {}}
B = int(sys.argv[sys.argv.index('--boot') + 1]) if '--boot' in sys.argv else 0
BLK = 3.0
rng = np.random.default_rng(zlib.crc32(os.path.basename(outp).encode()))   # 파일마다 다른 씨앗 (조각끼리 같은 벽의 뽑기가 엮이지 않게), 다시 돌리면 같은 값
edges = np.arange(band[0], band[1] + 0.05, 0.05)
lags = np.arange(len(edges) - 1) * 0.05
win = (lags >= 2.2) & (lags <= 3.6)
k_tr = int(1.5 / 0.05)


def period_of(hist, win=win):
    """히스토그램 → (주기 m, 봉우리 세기): 1.5 m 이동 평균 빼기 → 자기상관 → 2.2–3.6 m 에서 가장 높은 봉우리 (포물선으로 다듬음).
    win 은 히스토그램 칸 수에 맞춘 지연 창 (반쪽 높이 구간은 halves 에서 따로 만든다)."""
    hist = hist.astype(float)
    trend = np.convolve(hist, np.ones(k_tr) / k_tr, 'same')
    x = hist - trend; x -= x.mean()
    ac = np.correlate(x, x, 'full')[len(x) - 1:]; ac /= ac[0] if ac[0] > 0 else 1
    i = np.argmax(np.where(win, ac, -9))
    if 0 < i < len(ac) - 1:
        y0, y1, y2 = ac[i - 1], ac[i], ac[i + 1]; dl = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0
        dl = min(0.5, max(-0.5, dl))      # 창 끝에 걸린 최댓값은 포물선 꼭짓점이 멀리 나간다 (반쪽 구간에서 2.065 m 가 나옴; 08:5x)
    else:
        dl = 0
    return float((i + dl) * 0.05), float(ac[i])


def wmed(vals, w):
    """점 수 무게 (정수) 중앙값 = 값을 무게만큼 되풀이한 배열의 np.median (동 값과 같은 규칙; 무게가 반반이면 가운데 둘의 평균).
    (08:5x 고침: 전에는 반반일 때 아래 값을 골라 109동이 동 값 2.47 · 모으기 2.30 으로 달랐다.)"""
    return float(np.median(np.repeat(np.asarray(vals, float), np.asarray(w, int))))


hmid = (band[0] + band[1]) / 2
e_half = {'lower': np.arange(band[0], hmid + 0.05, 0.05), 'upper': np.arange(hmid, band[1] + 0.05, 0.05)}
w_half = {k: (np.arange(len(v) - 1) * 0.05 >= 2.2) & (np.arange(len(v) - 1) * 0.05 <= 3.6) for k, v in e_half.items()}
for s in fc['segments']:
    if s.get('ground_local_z') is None:
        continue
    m = np.array(s['mid']); n = np.array(s['n_dir']); u = np.array([-n[1], n[0]])
    rel = P[:, :2] - m
    along = rel @ u; dist = rel @ n
    h = P[:, 2] - s['ground_local_z']
    mk = (np.abs(along) < s['len_m'] / 2 - 1) & (np.abs(dist - s['offset_m']) <= 0.8) & (h >= band[0]) & (h <= band[1])
    if mk.sum() < 2000:
        continue
    per, pk = period_of(np.histogram(h[mk], bins=edges)[0])
    row = {'tower': s['tower'], 'n': int(mk.sum()), 'period_m': round(per, 3), 'peak_ac': round(pk, 3),
           'len_m': s['len_m'], 'mid': s['mid'], 'n_dir': s['n_dir']}          # 어느 벽인지 (값에는 안 씀)
    # 아래 · 위 반쪽 높이 구간을 따로 (값에는 안 씀): 높이에 따라 세로 축척이 바뀌면 (비스듬한 광선의 깊이 치우침 등) 두 값이 갈린다
    for nm, lo, hi in (('lower', band[0], hmid), ('upper', hmid, band[1])):
        mh = mk & (h >= lo) & (h <= hi)
        if mh.sum() >= 1000:
            ph, kh = period_of(np.histogram(h[mh], bins=e_half[nm])[0], win=w_half[nm])
            row[f'period_{nm}'] = round(ph, 3); row[f'peak_{nm}'] = round(kh, 3)
    if B:
        blk = np.floor((along[mk] + s['len_m'] / 2) / BLK).astype(int); ub = np.unique(blk)
        Hb = np.stack([np.histogram(h[mk][blk == b], bins=edges)[0] for b in ub])
        bp, bk = [], []
        for _ in range(B):
            pb, kb = period_of(Hb[rng.integers(0, len(ub), len(ub))].sum(0)); bp.append(round(pb, 3)); bk.append(round(kb, 3))
        row.update({'blocks': int(len(ub)), 'period_ci90': [round(float(np.percentile(bp, 5)), 3), round(float(np.percentile(bp, 95)), 3)],
                    'boot_period': bp, 'boot_peak': bk})
    res['segments'].append(row)
for t in sorted({q['tower'] for q in res['segments']}, key=lambda q: (q.startswith('S'), q)):
    q = [r for r in res['segments'] if r['tower'] == t and r['peak_ac'] >= 0.1]
    if not q:
        continue
    ps = np.repeat([r['period_m'] for r in q], [max(1, r['n'] // 1000) for r in q])
    res['towers'][t] = {'segments': len(q), 'period_m': round(float(np.median(ps)), 3), 'peak_ac_max': max(r['peak_ac'] for r in q)}
    if B:
        allq = [r for r in res['segments'] if r['tower'] == t]
        tb = []
        for b in range(B):
            v = [(r['boot_period'][b], max(1, r['n'] // 1000)) for r in allq if r['boot_peak'][b] >= 0.1]
            if v:
                tb.append(wmed([a for a, _ in v], [w for _, w in v]))
        if tb:
            res['towers'][t]['period_ci90'] = [round(float(np.percentile(tb, 5)), 3), round(float(np.percentile(tb, 95)), 3)]
            res['towers'][t]['boot_valid'] = len(tb)
res['boot'] = {'B': B, 'block_m': BLK} if B else None
json.dump(res, open(outp, 'w'), ensure_ascii=False, indent=1)
for t, v in res['towers'].items():
    print(t, {kk: vv for kk, vv in v.items()})
print('변', len(res['segments']))
