"""TRELLIS.2 GLB (glTF: x 오른쪽 · y 위 · z 앞 = 입력 사진 쪽, 정규화 상자) → 120동 자리에 놓는 변환 (viser add_glb: 축마다 scale · wxyz · position).
사용: ~/apt-recon/venv/bin/python -I trellis_fit.py <in.glb> <input.json> <out.json> [--tower 120]
- 방위: 메시 y → 세계 위, 메시 x → 긴 축 (오른손 규칙). 메시 z 는 윤곽 짧은 축 중 입력 카메라 반대쪽 (--front-toward-camera 면 카메라 쪽).
  TRELLIS.2 는 입력 사진의 카메라를 모르므로 앞뒤는 trellis_check.py (입력 카메라에서 두 방향을 다시 그려 사진과 비교) 로 정한다:
  120동은 카메라 반대쪽이 실루엣 IoU 0.587 대 0.541 · 밝기 상관 0.449 대 0.308 로 맞다 (2026-11-07).
- 축척 (축마다 따로) [규칙]: x = 윤곽 긴 축 길이, z = 윤곽 짧은 축 폭, y = v5 높이 (층수 × 2.9 + 1.5 m [규칙]).
- 자리: 메시 상자 가운데 → 윤곽 상자 가운데, 바닥 → v5 base_z.
- 생성된 비율 (폭/길이 · 높이/길이) 도 적는다: 사진 한 장 생성이 실제와 얼마나 다른지.
"""
import json, sys
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation
glb, inj, outp = sys.argv[1:4]
tw = sys.argv[sys.argv.index('--tower') + 1] if '--tower' in sys.argv else '120'
vw = json.load(open('/home/doohbu/lightlab/runs/streetview-recon/work/vworld_outlines.json'))
sc = json.load(open('/home/doohbu/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json'))
t = {x['name']: x for x in sc['info']['towers']}[tw]
ring = np.asarray(vw['towers'][tw]['rings'][0])[:-1]
cam = np.asarray(json.load(open(inj))['C'])
s = trimesh.load(glb, force='scene')
V = np.concatenate([g.vertices @ np.asarray(T)[:3, :3].T + np.asarray(T)[:3, 3] for g, T in ((s.geometry[n], s.graph.get(n)[0]) for n in s.graph.nodes_geometry)])
lo, hi = V.min(0), V.max(0); ext = hi - lo; mid = (lo + hi) / 2
# 윤곽 상자 (주축)
co = ring.mean(0); w, e = np.linalg.eigh(np.cov((ring - co).T)); ao = e[:, np.argmax(w)]; ns = np.array([-ao[1], ao[0]])
if ((cam[:2] - co) @ ns < 0) == ('--front-toward-camera' in sys.argv):
    ns = -ns                                                # 기본: 메시 z (앞) 는 카메라 반대쪽
ax_x = np.cross([0, 0, 1.0], [ns[0], ns[1], 0.0])           # x = 위 × 앞 → 오른손 (x, y=위, z=앞)
Rw = np.stack([ax_x, [0, 0, 1.0], [ns[0], ns[1], 0.0]], 1)  # 열 = 메시 x · y · z 의 세계 방향
pl = (ring - co) @ ax_x[:2]; pw = (ring - co) @ ns
Lo, Do = float(np.ptp(pl)), float(np.ptp(pw)); cbox = co + ax_x[:2] * (pl.max() + pl.min()) / 2 + ns * (pw.max() + pw.min()) / 2
H = float(t['height_m'])
scale = np.array([Lo / ext[0], H / ext[1], Do / ext[2]])
# 세계 = position + Rw · diag(scale) · v ; 메시 상자 가운데 (x, z) → cbox, 바닥 (y 최소) → base_z
local_anchor = np.array([mid[0], lo[1], mid[2]])
pos = np.array([cbox[0], cbox[1], t['base_z']]) - Rw @ (scale * local_anchor)
q = Rotation.from_matrix(Rw).as_quat()
out = {'scale': scale.tolist(), 'wxyz': [float(q[3]), float(q[0]), float(q[1]), float(q[2])], 'position': pos.tolist(),
       'outline_long_m': round(Lo, 1), 'outline_short_m': round(Do, 1), 'height_used_m': H,
       'generated_ratio': {'width_over_length': round(float(ext[2] / ext[0]), 2), 'height_over_length': round(float(ext[1] / ext[0]), 2)},
       'real_ratio': {'width_over_length': round(Do / Lo, 2), 'height_over_length': round(H / Lo, 2)},
       'mesh_z_toward_camera': '--front-toward-camera' in sys.argv,
       'note': 'TRELLIS.2 생성 메시를 V-World 윤곽 상자 (길이 · 폭) 와 v5 높이 [규칙] 에 축마다 늘려 맞춤. 안 보인 면 · 세부는 생성 (prior). 모습 참고용.'}
json.dump(out, open(outp, 'w'), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False))
