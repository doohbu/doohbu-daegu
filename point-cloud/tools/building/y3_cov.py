"""앞면 앞의 사진 자리: y3_cov.py <동> <자세> <d0>: s 칸 10 m 마다 거리별 장수 (무리 0 · 1 · 2 · 확인)"""
from e1_ortho import *; k, pp, d0 = sys.argv[1:4]; P = load_poses(pp); C = choose(k, P, 'S', float(d0), 'all', -60, 60); fitn = [p for p in P if not held(p)]
print(k, '앞쪽 사진', len(C)); print(' '.join('%s s%.0f d%.0f%s' % (p[:4], s, d, 'h' if held(p) else '') for s, d, p in sorted(C)))
