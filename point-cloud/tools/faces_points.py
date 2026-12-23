"""15-8절: depth_to_faces.py 가 낸 면 깊이에서 뷰어용 점을 다시 고른다 (내부 전용, 사진 색).
사용: ~/apt-recon/venv/bin/python -I tools/faces_points.py <면 깊이 폴더> <out.npz> [--step 2] [--spread 0.05] [--min-n 3] [--rot <spot_topdown meta.json>] [--max-range 0] [--spacing] [--cap-mrad 6]
- 남김 규칙은 depth_to_faces.py 와 같다 (가림판 0 · 퍼짐 ≤ --spread · 표본 ≥ --min-n). 면 화소를 --step 간격으로 고른다.
- 자리: 같은 폴더 rgbd.npz 의 Rp · Cp (그 파노라마의 v5 회전 · 중심). --rot 이면 회전만 그 meta.json 의 R_level (15-9 연직 바로잡음) 로 바꾼다.
- 2026-11-12: 카메라 중심 cam 도 저장한다. --max-range 가 0 보다 크면 카메라에서 그보다 먼 점을 뺀다 (15-10절 하늘 새는 점 규칙).
  --spacing 이면 점마다 이웃 점 간격 S (m, float16) 도 저장한다 (뷰어가 점 크기를 점마다 다르게 줄 때 쓴다) [규칙]:
  위아래 · 좌우 방향마다 앞뒤 이웃 (--step 화소 떨어진, 남긴 화소) 가운데 가까운 쪽까지의 3D 거리를 재고, 두 방향 가운데 큰 값을 쓴다.
  비스듬한 땅은 위아래 간격이 커서 큰 점이 되고, 카메라를 마주 보는 벽은 작은 점이 된다.
  이웃이 없으면 거리 × 1 mrad × step 으로 두고, 거리 × 0.4 mrad – --cap-mrad × step 으로 자른다 (화소 화각은 면 가운데 0.98 · 가장자리 0.49 mrad,
  6 mrad 는 10° · 3 mrad 는 20° 비스듬한 면). 나뭇잎처럼 깊이가 화소마다 흔들리는 곳은 간격이 커져 큰 네모가 되므로 뷰어 판은 3 mrad 로 자른다.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
src, outp = sys.argv[1], sys.argv[2]
STEP = arg('--step', 2); SPREAD = arg('--spread', 0.05); MINN = arg('--min-n', 3); MAXR = arg('--max-range', 0.0); CAP = arg('--cap-mrad', 6.0)
R0 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
z = np.load(os.path.join(src, 'rgbd.npz')); Rp, Cp = z['Rp'], z['Cp']
ROT = arg('--rot', '')
if ROT:                                                                # spot_topdown.py 의 meta.json: 연직을 바로잡은 회전 (파노라마 틀 → 고른 v5 틀, 카메라 중심 둘레)
    Rp = np.array(json.load(open(ROT))['R_level'], float)
pano = json.load(open(os.path.join(src, 'da3_info.json')))['pano']
SPACING = '--spacing' in sys.argv


def spacing(d, keep, FN):
    """남긴 화소마다 이웃 점 간격 (m): 방향마다 앞뒤 이웃 가운데 가까운 쪽, 두 방향 가운데 큰 값. 이웃이 없으면 nan."""
    g = (np.arange(FN, dtype=np.float32) + 0.5 - FN / 2) / (FN / 2)
    X = np.stack(np.broadcast_arrays(g[None, :], g[:, None], np.float32(1)), -1) * np.where(keep, d, np.nan)[..., None].astype(np.float32)

    def dist(di, dj):
        out = np.full((FN, FN), np.inf, np.float32)
        a = (slice(max(0, -di), FN - max(0, di)), slice(max(0, -dj), FN - max(0, dj)))
        b = (slice(max(0, di), FN - max(0, -di)), slice(max(0, dj), FN - max(0, -dj)))
        v = np.linalg.norm(X[a] - X[b], axis=-1)
        out[a] = np.where(np.isfinite(v), v, np.inf)
        return out
    si = np.minimum(dist(STEP, 0), dist(-STEP, 0)); sj = np.minimum(dist(0, STEP), dist(0, -STEP))
    s = np.where(np.isfinite(si) & np.isfinite(sj), np.maximum(si, sj), np.minimum(si, sj))
    return np.where(np.isfinite(s), s, np.nan)


Ps, Cs, Ss = [], [], []
for f in cube.FACES:
    d = np.load(os.path.join(src, f'depth_{f}.npy')); FN = d.shape[0]
    m = np.asarray(Image.open(os.path.join(src, f'mask_{f}.png'))); sp = np.load(os.path.join(src, f'spread_{f}.npy')); n = np.load(os.path.join(src, f'n_{f}.npy'))
    keep = (m == 0) & (sp <= SPREAD) & (n >= MINN) & np.isfinite(d)
    sel = np.zeros_like(keep); sel[::STEP, ::STEP] = True; keep &= sel
    ii, jj = np.nonzero(keep)
    ray = np.stack([(jj + 0.5 - FN / 2) / (FN / 2), (ii + 0.5 - FN / 2) / (FN / 2), np.ones(len(ii))], 1)
    X = (ray * d[ii, jj][:, None]) @ cube.face_R(f, 0.0)            # z 깊이 × (x, y, 1) = 면 카메라 점 → 파노라마 틀
    r = np.linalg.norm(X, axis=1)
    if SPACING:
        s = spacing(d, keep, FN)[ii, jj]
        s = np.clip(np.where(np.isfinite(s), s, r * 1e-3 * STEP), r * 0.4e-3 * STEP, r * CAP * 1e-3 * STEP)
    if MAXR > 0:
        near = r <= MAXR; X, ii, jj = X[near], ii[near], jj[near]
        if SPACING:
            s = s[near]
    Ps.append(X @ Rp.T + Cp)
    Cs.append(np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pano, f + '.jpg')).convert('RGB'))[ii, jj])
    if SPACING:
        Ss.append(s.astype(np.float16))
P = np.concatenate(Ps).astype(np.float32); C = np.concatenate(Cs)
extra = {'S': np.concatenate(Ss)} if SPACING else {}
np.savez_compressed(outp, P=P, C=C, cam=np.asarray(Cp, np.float64), **extra)
if SPACING:
    q = np.percentile(extra['S'].astype(np.float32), [5, 50, 95]) * 1000
    print(f'이웃 점 간격 5 · 50 · 95 분위: {q[0]:.1f} · {q[1]:.1f} · {q[2]:.1f} mm')
print(f'{src} → {outp}: 점 {len(P):,} (면 화소 {STEP} 간격' + (f', 카메라 {MAXR:g} m 안' if MAXR > 0 else '') + ')')
