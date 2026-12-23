"""15-9절: 네이버 파노라마의 '위' (+z) 와 실제 연직의 차를 네이버 3D 메시 (work/panos_all/<pano>/model.npz) 의 벽 법선으로 잰다.
네이버 메시는 우리 깊이 모델과 따로 만들어진 자료다. 사용:
  ~/apt-recon/venv/bin/python -I -W ignore tools/naver_up.py <colmap 텍스트 모델> <out.json> [--target <pano_id>] [--radius 12] [--band 2]
방법 [규칙]
- 메시 틀 (−x 오른쪽, y 위, z 앞) 을 파노라마 틀 (오른쪽 +x, 앞 +y, 위 +z) 로 바꾼다. 카메라에서 4–30 m 안 삼각형의 법선을 넓이 무게로 쓴다.
- 연직 후보 (기울기 0–15°, 0.5° · 방위 4° 격자 → 둘레 0.1° · 0.5° 로 다듬기) 마다 |법선 · 후보| < sin(--band °) 인 삼각형 넓이 합을 센다. 가장 큰 후보가 연직이다 (벽 · 기둥 법선은 수평).
- 메시 있는 파노라마마다 기울기 · 파노라마 틀 안 방향 (atan2(x, y), 0 = 앞) · 기운 쪽의 방위 (앞 방위 + 틀 안 방향, 모델의 회전으로) 를 남긴다.
- --target: 그 파노라마 중심에서 --radius m 안 이웃의 연직을 SfM 상대 회전으로 그 틀에 옮겨 평균한다 (그 파노라마에 메시가 없을 때 쓴다).
2026-11-11 결과 (청림동 SXE 둘레 12곳, 모두 오르막으로 달림): 연직이 파노라마 z 에서 중앙 7.0° 기울고, 그 방향은 네이버 고도로 잰 오르막 (방위 24°) 과 같다 (평균 26°).
→ 네이버 파노라마의 위는 중력이 아니라 길 면의 법선이다 [추정].
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
model, outp = sys.argv[1], sys.argv[2]
TARGET = arg('--target', ''); RADIUS = arg('--radius', 12.0); BAND = arg('--band', 2.0)
R0 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}
ims = {}
L = [l for l in open(os.path.join(model, 'images.txt')) if not l.startswith('#')]
for k in range(0, len(L), 2):
    t = L[k].split()
    if len(t) < 10:
        continue
    qw, qx, qy, qz, tx, ty, tz = map(float, t[1:8])
    Rw = np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                   [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                   [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
    ims.setdefault(t[9].split('/')[1][:-4], []).append((t[9].split('/')[0], Rw, np.array([tx, ty, tz])))


def pose(pid):
    lst = ims[pid]; Rs = [Rw.T @ FR[f] for f, Rw, t in lst]
    U, _, Vt = np.linalg.svd(np.sum(Rs, 0)); return U @ Vt, np.mean([-Rw.T @ t for f, Rw, t in lst], 0)


def mesh_normals(pid):
    mz = np.load(os.path.join(R0, 'work', 'panos_all', pid, 'model.npz')); V = mz['vertices'].astype(np.float64); F = mz['faces'].astype(np.int64)
    P = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1)
    a = P[F[:, 1]] - P[F[:, 0]]; b = P[F[:, 2]] - P[F[:, 0]]; n = np.cross(a, b); ar = np.linalg.norm(n, axis=1)
    r = np.linalg.norm(P[F].mean(1), axis=1); ok = (ar > 1e-9) & (r > 4) & (r < 30)
    return n[ok] / ar[ok][:, None], ar[ok]


def unit(t, a):
    t, a = math.radians(t), math.radians(a)
    return np.array([math.sin(t) * math.sin(a), math.sin(t) * math.cos(a), math.cos(t)])


def search(N, w):
    sb = math.sin(math.radians(BAND))

    def best(tilts, azs):
        bs, bp = -1.0, None
        for t in tilts:
            for a in azs:
                s = float(w[np.abs(N @ unit(t, a)) < sb].sum())
                if s > bs:
                    bs, bp = s, (float(t), float(a))
        return bs, bp
    _, (t1, a1) = best(np.arange(0, 15.01, 0.5), np.arange(0, 360, 4))
    s2, (t2, a2) = best(np.arange(max(0, t1 - 0.75), t1 + 0.76, 0.1), np.arange(a1 - 6, a1 + 6.1, 0.5))
    a2 = (a2 + 180) % 360 - 180
    return t2, a2, s2 / float(w.sum()), float(w[np.abs(N[:, 2]) < sb].sum()) / float(w.sum())


rows = {}
for pid in sorted(ims):
    if not os.path.exists(os.path.join(R0, 'work', 'panos_all', pid, 'model.npz')):
        continue
    N, w = mesh_normals(pid); t, a, share, share0 = search(N, w)
    R, C = pose(pid); front = math.degrees(math.atan2(R[0, 1], R[1, 1]))
    toward = (front + a + 180) % 360 - 180                                 # 연직이 파노라마 z 에서 기운 쪽의 방위 (파노라마 앞 방위 + 틀 안 방향)
    rows[pid] = dict(center_v5=np.round(C, 2).tolist(), tilt_deg=round(t, 2), dir_in_pano_deg=round(a, 1), front_azimuth_v5_deg=round(front, 1),
                     tilt_toward_azimuth_deg=round(toward, 1), true_up_in_v5=np.round(R @ unit(t, a), 4).tolist(), wall_share=round(share, 4), wall_share_at_pano_z=round(share0, 4))
    print(pid[:8], rows[pid], flush=True)
res = dict(model=os.path.abspath(model), band_deg=BAND, panos=rows)
if rows:
    t = np.array([r['tilt_deg'] for r in rows.values()]); az = np.radians([r['tilt_toward_azimuth_deg'] for r in rows.values()])
    mv = np.array([np.sum(t * np.sin(az)), np.sum(t * np.cos(az))]) / len(t)
    res['summary'] = dict(n=len(rows), tilt_median_deg=round(float(np.median(t)), 2), mean_tilt_vector_deg=round(float(np.hypot(*mv)), 2),
                          mean_tilt_toward_azimuth_deg=round(math.degrees(math.atan2(*mv)), 1))
if TARGET:
    Rt, Ct = pose(TARGET); U, used = [], []
    for pid, r in rows.items():
        R, C = pose(pid)
        if np.linalg.norm(C[:2] - Ct[:2]) > RADIUS or pid == TARGET:
            continue
        U.append(Rt.T @ (R @ unit(r['tilt_deg'], r['dir_in_pano_deg']))); used.append(pid)
    if U:
        U = np.array(U); m = U.mean(0); m /= np.linalg.norm(m)
        res['target'] = dict(pano=TARGET, radius_m=RADIUS, neighbors=used, up_pano_frame=np.round(m, 6).tolist(),
                             tilt_deg=round(math.degrees(math.acos(m[2])), 2), dir_in_pano_deg=round(math.degrees(math.atan2(m[0], m[1])), 1),
                             neighbor_spread_max_deg=round(max(math.degrees(math.acos(min(1.0, float(u @ m)))) for u in U), 2))
json.dump(res, open(outp, 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != 'panos'}, ensure_ascii=False))
