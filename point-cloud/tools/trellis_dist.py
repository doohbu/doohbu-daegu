"""TRELLIS.2 생성 메시 (뷰어 자리, trellis_120.json) 가 잰 점에서 얼마나 떨어져 있는지 (120동). 숫자만 낸다.
사용: ~/apt-recon/venv/bin/python -I tools/trellis_dist.py
- 점: MVS 밀집 점 (시험 구역 = 120동 남서쪽 면), VGGT 점 (뷰어용 300만 개 중 120동 둘레).
- 고르기: 120동 V-World 윤곽 테두리에서 6 m 안, 높이 base_z + 3 m … base_z + 높이 + 2 m (나무 · 차 · 땅 빼기).
- 면 나누기: 가장 가까운 윤곽 변의 바깥 법선이 짧은 축 기준 입력 카메라 쪽 (북동 = 입력 사진에 보인 면) · 반대쪽 (남서 = 안 보인 면) · 그 밖 (끝벽 · 꺾인 곳).
- 거리: 점 → 표면 (open3d RaycastingScene.compute_distance), TRELLIS 메시와 v5 120동 메시 (같은 윤곽 · 높이로 세운 상자) 를 나란히. 중앙값 · p90 (m).
- 결과: work/trellis/dist_120.json
"""
import json, os
import numpy as np, open3d as o3d, trimesh
from scipy.spatial.transform import Rotation
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
vw = json.load(open(f'{D}/work/vworld_outlines.json'))
sc = json.load(open('/home/doohbu/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json'))
t = {x['name']: x for x in sc['info']['towers']}['120']; z0, H = t['base_z'], t['height_m']
ring = np.asarray(vw['towers']['120']['rings'][0], float)
if np.allclose(ring[0], ring[-1]):
    ring = ring[:-1]
cam = np.asarray(json.load(open(f'{D}/work/trellis/input_120.json'))['C'])
co = ring.mean(0); w, e = np.linalg.eigh(np.cov((ring - co).T)); ao = e[:, np.argmax(w)]; ns = np.array([-ao[1], ao[0]])
if (cam[:2] - co) @ ns < 0:
    ns = -ns                                                  # ns = 짧은 축 중 입력 카메라 쪽 (북동)
A, B = ring, np.roll(ring, -1, 0); E = B - A; L = np.linalg.norm(E, axis=1)
area2 = np.sum(A[:, 0] * B[:, 1] - B[:, 0] * A[:, 1])        # > 0 이면 반시계
nout = np.stack([E[:, 1], -E[:, 0]], 1) / L[:, None] * (1 if area2 > 0 else -1)


def pick(P):
    lo, hi = ring.min(0) - 6, ring.max(0) + 6
    k = np.all((P[:, :2] >= lo) & (P[:, :2] <= hi), 1) & (P[:, 2] > z0 + 3) & (P[:, 2] < z0 + H + 2)
    P = P[k]; q = P[:, None, :2] - A[None]
    s = np.clip(np.einsum('nmk,mk->nm', q, E) / (L ** 2)[None], 0, 1)
    d = np.linalg.norm(q - s[..., None] * E[None], axis=2); j = d.argmin(1); dm = d[np.arange(len(P)), j]
    keep = dm < 6; P, j = P[keep], j[keep]
    c = nout[j] @ ns
    side = np.where(c > 0.7, 'NE', np.where(c < -0.7, 'SW', 'other'))
    return P, side


def scene(V, F):
    s = o3d.t.geometry.RaycastingScene(); m = o3d.t.geometry.TriangleMesh()
    m.vertex.positions = o3d.core.Tensor(np.asarray(V, np.float32)); m.triangle.indices = o3d.core.Tensor(np.asarray(F, np.int32)); s.add_triangles(m)
    return s


fit = json.load(open(f'{D}/work/viewer/trellis_120.json'))
m = trimesh.load(f'{D}/work/trellis/out_120.glb', force='mesh')
R = Rotation.from_quat([*fit['wxyz'][1:], fit['wxyz'][0]]).as_matrix()
Vt = np.asarray(fit['position']) + (m.vertices * np.asarray(fit['scale'])) @ R.T
z = np.load(f'{D}/work/v5_scene.npz'); k5 = (z['tower'] == 120) & (z['G'] == 0)
S = {'trellis': scene(Vt, m.faces), 'v5': scene(z['V'], z['F'][k5])}
out = {'note': '점 → 표면 거리 (m). NE = 입력 사진에 보인 면 (북동), SW = 안 보인 면 (남서, 123동 쪽 길). v5 = 같은 윤곽 · 높이로 세운 상자.', 'sets': {}}
for name, fn, stride in (('mvs', 'mvs_test.npz', 1), ('vggt', 'vggt.npz', 1)):
    P, side = pick(np.load(f'{D}/work/viewer/{fn}')['P'][::stride].astype(np.float64))
    r = {}
    for sd in ('NE', 'SW', 'other'):
        q = P[side == sd]
        if len(q) < 200:
            continue
        r[sd] = {'n': int(len(q))}
        for k, s in S.items():
            d = s.compute_distance(o3d.core.Tensor(q.astype(np.float32))).numpy()
            r[sd][k] = {'median': round(float(np.median(d)), 2), 'p90': round(float(np.percentile(d, 90)), 2)}
    out['sets'][name] = r
    print(name, json.dumps(r, ensure_ascii=False))
json.dump(out, open(f'{D}/work/trellis/dist_120.json', 'w'), ensure_ascii=False, indent=1)
