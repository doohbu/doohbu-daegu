"""틈 검사: 알려 온 방위 · 각도에서 넷째 탑 바닥 띠를 광선으로. 203.before-t4.glb 와 견줌"""
from clib import *; import trimesh
for nm in ('work/203.before-t4.glb', '203.glb'):
    V_, F_ = [], []; k = 0
    for m in trimesh.load(B + nm).geometry.values(): v = np.array(m.vertices); V_.append(np.c_[v[:, 0], -v[:, 2], v[:, 1]]); F_.append(np.array(m.faces) + k); k += len(v)
    V3, F3 = np.vstack(V_), np.vstack(F_); A, E1, E2 = V3[F3[:, 0]], V3[F3[:, 1]] - V3[F3[:, 0]], V3[F3[:, 2]] - V3[F3[:, 0]]; W = {a['id']: a for a in json.load(open(B + 'walls.json'))['towers']['203']['walls']}; r = []
    for az in (150, 215, 30, 330, 90, 270):
        for i in ('203_T4E', '203_T4N', '203_T4W'):
            a = W[i]; h, e = math.radians(az), math.radians(5); d = -np.array([math.sin(h) * math.cos(e), math.cos(h) * math.cos(e), math.sin(e)])
            miss = 0; p0, p1 = np.array(a['corners'][0]), np.array(a['corners'][1])
            for t in np.linspace(.03, .97, 25):
                for z in (43.75, 43.85, 43.95):
                    q = p0 + (p1 - p0) * t; q[2] = z; o = q - d * 200; P = np.cross(d, E2); det = (E1 * P).sum(1); det = np.where(abs(det) < 1e-12, 1e-12, det); T = o - A; u = (T * P).sum(1) / det; Q = np.cross(T, E1); v = Q @ d / det; w = (E2 * Q).sum(1) / det; miss += not ((u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (w > 0)).any()
            r.append(miss)
    print(nm, '아무것도 안 맞는 광선', sum(r), '/', 75 * len(r))
