"""15-10절: 한 파노라마 둘레 반지름 안의 파노라마 (모든 수집 묶음) 를 골라 색인 · 목록을 만든다 (내부 전용).
사용: ~/apt-recon/venv/bin/python -I tools/spot_select.py <가운데 pano_id> <반지름 m> <out 폴더> [--from work/spot_SXE/ids.txt]
- 수집 묶음 색인 넷 (naver · naver-more · naver-hist · naver-hist2, 머리줄이 같다) 을 합친다. 항공 (naver-air) 은 넣지 않는다.
- 거리는 네이버 위경도의 v5 수평 거리다. --from 을 주면 그 목록 안에서만 고른다. 가까운 순서로 적는다.
- 나오는 것: <out>/index.csv (ffm_chunks.py 가 읽는 형식), <out>/ids.txt (쉼표 목록)
"""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
CEN, RAD, OUT = sys.argv[1], float(sys.argv[2]), sys.argv[3]
SRC = os.path.expanduser('~/lightlab/runs/streetview')
rows, hdr = [], None
for f in ('naver', 'naver-more', 'naver-hist', 'naver-hist2'):
    rd = csv.DictReader(open(os.path.join(SRC, f, 'index.csv'), encoding='utf-8'))
    hdr = hdr or rd.fieldnames; assert rd.fieldnames == hdr, f
    rows += list(rd)
by = {}
for r in rows:
    if r.get('폴더') and r['pano_id'] not in by:
        by[r['pano_id']] = r
xy = lambda p: np.array(cube.local_xy(float(by[p]['경도']), float(by[p]['위도'])), float)
c = xy(CEN)
cand = open(arg('--from', '')).read().strip().split(',') if '--from' in sys.argv else list(by)
dist = {p: float(np.linalg.norm(xy(p) - c)) for p in cand if p in by}
sel = sorted([p for p in dist if dist[p] < RAD], key=lambda p: dist[p])
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, 'index.csv'), 'w', encoding='utf-8', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=hdr); w.writeheader()
    for p in sel:
        w.writerow(by[p])
open(os.path.join(OUT, 'ids.txt'), 'w').write(','.join(sel))
print(f'{CEN} 둘레 {RAD} m 안 {len(sel)}곳 → {OUT}/index.csv · ids.txt')
