"""15-10절: spot_register.py 의 fused_<판>.npz 를 위에서 본 뷰와 같은 연직으로 돌려 뷰어용 점으로 만든다 (내부 전용: 사진 색).
사용: ~/apt-recon/venv/bin/python -I tools/fused_points_level.py <register 폴더> <out.npz> [--var E] [--center SXE-8TBCNqMLn0QonR2xRg] [--max 5000000]
- 연직은 multi_topdown.py 와 같다: register.json 의 up_world[--var] 가 z 가 되도록 가운데 파노라마 카메라 중심 둘레로 가장 작게 돌린다.
- 점이 --max 보다 많으면 고르게 뽑는다 (난수 씨앗 0).
"""
import json, os, sys
import numpy as np

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
RD, outp = sys.argv[1], sys.argv[2]
VAR = arg('--var', 'E'); CEN = arg('--center', 'SXE-8TBCNqMLn0QonR2xRg'); MAXN = arg('--max', 5000000)
REG = json.load(open(os.path.join(RD, 'register.json'))); POS = json.load(open(os.path.join(RD, 'poses.json')))[VAR]
up = np.array(REG['up_world'][VAR]['up'], float); up /= np.linalg.norm(up)
ez = np.array([0, 0, 1.0]); ax = np.cross(up, ez); s_ = np.linalg.norm(ax); c_ = float(up @ ez)
if s_ < 1e-12:
    Rc = np.eye(3)
else:
    k_ = ax / s_; Kx = np.array([[0, -k_[2], k_[1]], [k_[2], 0, -k_[0]], [-k_[1], k_[0], 0]]); Rc = np.eye(3) + s_ * Kx + (1 - c_) * Kx @ Kx
C0 = np.array(POS[CEN]['C'], float)
z = np.load(os.path.join(RD, f'fused_{VAR}.npz'))
P = z['P'].astype(np.float64); C = z['C']; N = z['pano']
if len(P) > MAXN:
    k = np.sort(np.random.default_rng(0).choice(len(P), MAXN, replace=False)); P, C, N = P[k], C[k], N[k]
P = ((P - C0) @ Rc.T + C0).astype(np.float32)
np.savez_compressed(outp, P=P, C=C, pano=N, pids=z['pids'], R_level=Rc, center=C0)
print(f'{RD}/fused_{VAR}.npz → {outp}: 점 {len(P):,} (연직 {REG["up_world"][VAR]["tilt_from_z_deg"]}° 바로잡음)')
