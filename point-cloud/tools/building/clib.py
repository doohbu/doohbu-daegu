"""시범 단지 공통. 지역 좌표 (동, 북, 위) m, 원점 = outlines.json. 파노라마 축 = (오른쪽, 앞, 위)"""
import json, csv, math, os, hashlib, sys, numpy as np
NW = int(os.environ.get("NW", "4"))      # 일꾼 수. run.sh 안에서만 돌린다 (메모리 상한 7 GB)
R = '/mnt/hdd/recon/site2/'; B = R + 'buildings/'; WK = B + 'work/'; B = os.environ.get('CB', B); OL = json.load(open(R + 'outlines.json')); O = OL['origin']; KX = 111320 * math.cos(math.radians(O[1])); KY = 110960.0
V = {k: np.array(t['rings'][0])[:-1] for k, t in OL['towers'].items()}
ROWS = {r['pano_id']: r for r in csv.DictReader(open(R + 'index.csv', encoding='utf-8')) if r['종류'] == 'MESH_EQUIRECT'}
def pos(p): r = ROWS[p]; return np.array([(float(r['경도']) - O[0]) * KX, (float(r['위도']) - O[1]) * KY])
def held(p): return int(hashlib.md5(p.encode()).hexdigest(), 16) % 3 == 0      # 확인 쪽 1/3
def Rz(h): h = math.radians(h); return np.array([[math.cos(h), -math.sin(h), 0], [math.sin(h), math.cos(h), 0], [0, 0, 1.]]).T   # 파노라마 → 세계: 방향 h (북에서 시계)
def pose0(p): r = ROWS[p]; return float(r['방향_deg']), *pos(p), 0.
def mesh(p): z = np.load(R + 'panos/' + p + '/model.npz'); v = z['vertices'].astype(float); return np.stack([-v[:, 0], v[:, 2], v[:, 1]], 1), z['faces']
def samples(p, step=.35):
    """세로 벽 · 수평면 삼각형 위에 고르게 뿌린 점 (파노라마 축), 법선, 넓이무게"""
    v, f = mesh(p); a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; n = np.cross(b - a, c - a); ar = np.linalg.norm(n, axis=1) / 2; n = n / np.maximum(2 * ar[:, None], 1e-9); rng = np.random.default_rng(0); m = np.maximum((ar / step ** 2).astype(int), (rng.random(len(ar)) < ar / step ** 2 % 1).astype(int)); i = np.repeat(np.arange(len(ar)), m); u, w = rng.random((2, len(i))); s = u + w > 1; u[s], w[s] = 1 - u[s], 1 - w[s]; X = a[i] + (b - a)[i] * u[:, None] + (c - a)[i] * w[:, None]; N = n[i]; N = N * np.sign(-(N * X).sum(1))[:, None]; return X, N
def load_poses(path):
    """R (세계→파노라마 3×3) 이 있으면 자세 뒤에 붙인다: (방향, 동, 북, 위, R)"""
    z = np.load(path, allow_pickle=True)
    if 'R' in z.files: return {str(p): (*map(float, q), r) for p, q, r in zip(z['ids'], z['pose'], z['R'])}
    return {str(p): tuple(map(float, q)) for p, q in zip(z['ids'], z['pose'])}   # (방향°, 동, 북, 카메라 높이)
def save_poses(path, P): np.savez(path, ids=np.array(list(P)), pose=np.array([P[p] for p in P], float))
def RW(q): return q[4] if len(q) > 4 else Rz(q[0]).T      # 세계 → 파노라마
def world(X, q): return X @ RW(q) + np.array(q[1:4])
