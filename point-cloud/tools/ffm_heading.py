"""덩어리마다 맞춘 방향을 10절 COLMAP 과 견준다 (MapAnything 시험 RESULT.md 의 '방향 − COLMAP' 칸과 같은 계산).

사용: ~/apt-recon/venv/bin/python -I ffm_heading.py <out.json> <폴더:이름> [<폴더:이름> ...]
- COLMAP 앞면 방위: work/sfm_full/aligned_0.npz (187곳) 의 pano_R.T @ (0, 1, 0) 의 방위. 이 규약에서 187곳이 네이버 방향과 |차| 중앙 1.3° 로 맞는다.
- 덩어리 기준값 = 덩어리 파노라마의 (COLMAP 방위 − 네이버 방향) 평균.
- 판마다 vggt_align 의 heading_minus_naver_deg (중앙값) − 기준값 → |값| 의 중앙 · 최대.
- 모든 판의 덩어리가 첫 판과 같아야 한다 (다르면 멈춘다).
"""
import csv, json, os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.expanduser('~/lightlab/runs/streetview/naver/index.csv')


def main():
    out = sys.argv[1]
    runs = [x.rsplit(':', 1) for x in sys.argv[2:]]
    z = np.load(os.path.join(ROOT, 'work', 'sfm_full', 'aligned_0.npz'))
    R = z['pano_R']; pids = [str(p) for p in z['pano_pids']]
    idx = {}
    for r in csv.DictReader(open(INDEX, encoding='utf-8')):
        if r.get('폴더') and r['pano_id'] not in idx:
            idx[r['pano_id']] = r
    az = lambda v: np.degrees(np.arctan2(v[0], v[1])) % 360
    wrap = lambda d: (d + 180) % 360 - 180
    cn = {p: wrap(az(R[i].T @ np.array([0, 1, 0.])) - float(idx[p]['방향_deg'])) for i, p in enumerate(pids)}   # COLMAP − 네이버
    chunks = None
    A = {}
    for d, name in runs:
        ch = json.load(open(os.path.join(d, 'chunks.json')))['chunks']
        if chunks is None:
            chunks = ch
        elif ch != chunks:
            raise SystemExit(f'{name}: 덩어리가 첫 판과 다르다')
        A[name] = json.load(open(os.path.join(d, 'align_raw.json')))['chunks']
    res = {n: [] for _, n in runs}
    print('덩어리 | COLMAP−네이버 (덩어리 평균) | 판마다 (맞춘 방향 − COLMAP)')
    for ci, ch in enumerate(chunks):
        miss = [p for p in ch if p not in cn]
        if miss:
            print(ci, 'COLMAP 에 없음', miss); continue
        ref = float(np.mean([cn[p] for p in ch]))
        row = []
        for _, n in runs:
            h = A[n][ci]['heading_minus_naver_deg']; hm = h['median'] if isinstance(h, dict) else h
            res[n].append(round(float(wrap(hm - ref)), 2)); row.append(f'{n} {wrap(hm - ref):+.1f}')
        print(f'{ci:2d} | {ref:+.1f} | ' + ' · '.join(row))
    print()
    summ = {}
    for n, v in res.items():
        a = np.abs(np.array(v))
        summ[n] = {'per_chunk_deg': v, 'abs_median_deg': round(float(np.median(a)), 2), 'abs_max_deg': round(float(a.max()), 1), 'chunks': len(v)}
        print(f'{n}: |맞춘 방향 − COLMAP| 중앙 {np.median(a):.2f}° · 최대 {a.max():.1f}° (덩어리 {len(v)})')
    json.dump(summ, open(out, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
