"""전체 실행 점구름을 11절 단지 MVS 와 견준다 (VGGT · VGGT-Ω 전체 실행, 내부 전용).

사용: ~/apt-recon/venv/bin/python -I full_mvs_compare.py <out.json> <폴더:이름> [<폴더:이름> ...] [--n 4000000] [--radius 30]
- 대조: work/viewer/mvs_full.npz (11절 MVS 표본 588만 점, COLMAP 자세, 첫 수집 309곳). 점은 같은 사진에서 나왔지만 자세는 VGGT 와 따로다.
- 구역: VGGT 전체 실행의 입력 파노라마 365곳 (work/vggt_full/chunks.json 의 sel, GPS 자리) 에서 수평 --radius m 안. 두 판에 같은 구역을 쓴다.
- 판마다 <폴더>/fused_graph.npz (또는 .npz 파일을 바로 주면 그 파일) 의 점을 구역 안 · MVS 상자 (±1 m) 안으로 자른 뒤, 고르게 --n 개를 뽑는다 (판끼리 점 수를 맞춘다).
- 정확도 = 우리 점 → 가장 가까운 MVS 점 (중앙값 · 0.5 · 1 m 안 비율), 3 m 안 중앙 = MVS 면 가까이의 점만 (mapany_eval 과 같은 정의).
- 완전도 = 구역 안 MVS 점 → 가장 가까운 우리 점 (0.5 · 1 m 안 비율).
"""
import json, os, sys
import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)

N = int(sys.argv[sys.argv.index('--n') + 1]) if '--n' in sys.argv else 4_000_000
RAD = float(sys.argv[sys.argv.index('--radius') + 1]) if '--radius' in sys.argv else 30.0
args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith('--') and not sys.argv[i - 1] in ('--n', '--radius')]
out, runs = args[0], [a.rsplit(':', 1) for a in args[1:]]

sel = json.load(open(os.path.join(ROOT, 'work', 'vggt_full', 'chunks.json')))['sel']
G = np.array([[s['x'], s['y']] for s in sel])
gtree = cKDTree(G)


def in_region(P):
    d, _ = gtree.query(P[:, :2], k=1, workers=8)
    return d <= RAD


M = np.load(os.path.join(ROOT, 'work', 'viewer', 'mvs_full.npz'))['P'].astype(np.float64)
M = M[in_region(M)]
lo, hi = M.min(0) - 1, M.max(0) + 1
mtree = cKDTree(M)
res = {'mvs_points_in_region': int(len(M)), 'radius_m': RAD, 'n_per_run': N}
print(f'MVS 구역 안 {len(M):,} 점 (365곳에서 {RAD:.0f} m 안)', flush=True)
rng = np.random.default_rng(0)
for d, name in runs:
    P = np.load(d if d.endswith('.npz') else os.path.join(d, 'fused_graph.npz'))['P'].astype(np.float64)
    n_all = len(P)
    P = P[np.all((P >= lo) & (P <= hi), axis=1)]
    P = P[in_region(P)]
    n_in = len(P)
    if len(P) > N:
        P = P[rng.choice(len(P), N, replace=False)]
    d_acc, _ = mtree.query(P, k=1, workers=8)
    d_cmp, _ = cKDTree(P).query(M, k=1, workers=8)
    near = d_acc[d_acc < 3.0]
    r = {'folder': d, 'points_all': int(n_all), 'points_in_region': int(n_in), 'points_used': int(len(P)),
         'acc_median_m': round(float(np.median(d_acc)), 3), 'acc_near3m_median_m': round(float(np.median(near)), 3),
         'near3m_share': round(float(len(near) / len(d_acc)), 3),
         'acc_within_0.5m': round(float((d_acc <= 0.5).mean()), 3), 'acc_within_1m': round(float((d_acc <= 1.0).mean()), 3),
         'cmp_within_0.5m': round(float((d_cmp <= 0.5).mean()), 3), 'cmp_within_1m': round(float((d_cmp <= 1.0).mean()), 3)}
    res[name] = r
    print(name, json.dumps(r, ensure_ascii=False), flush=True)
json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
