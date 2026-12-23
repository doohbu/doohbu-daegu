"""15-10절: 파노라마마다 만든 땅 판 밝기 (multi_topdown.py 의 ground_gray4.npz, 4 cm) 에서 길 표시를 SIFT 로 짝지어 두 땅 판의 밀림을 잰다.
사진에서 나온 값을 읽으므로 결과 좌표 · 수치만 남기고 그림은 만들지 않는다.
사용 (함수): match_pairs(npz 경로) → (쌍 목록, 안 짝 목록)
  ~/apt-recon/venv/bin/python -I tools/ground_match.py <ground_gray4.npz>   (요약만 찍는다)
방법 [규칙]
- 밝기를 지역 평균 · 표준편차 (σ 12 칸 = 0.48 m) 로 고른다 (그늘 · 날짜마다 다른 밝기를 줄인다).
- 두 카메라가 수평 12 m 안인 쌍마다, 두 카메라에서 모두 2–10 m 인 함께 본 땅에서만 SIFT 특징을 낸다 (빈 칸 가장자리 4 칸은 뺀다).
- 짝: 가장 가까운 둘의 거리 비 0.8 아래 (Lowe). 이동 RANSAC: 짝마다 그 이동을 후보로, 0.1 m 안에 드는 짝이 가장 많은 후보 → 안 짝 이동의 중앙값.
- 믿는 쌍: 안 짝 8개 이상이고, 이동 1.5 m 안 짝 가운데 안 짝이 30 % 이상.
- 밀림: b 의 땅 표시가 a 에 견주어 (동, 북) 으로 찍힌 양 (m).
"""
import sys
import numpy as np
import cv2

MIN_INL, MIN_RATIO, TOL = 8, 0.3, 0.1


def _norm(g, mask):
    ok = np.isfinite(g); f = np.where(ok, g, 0).astype(np.float32)
    mu = cv2.GaussianBlur(f, (0, 0), 12); sd = np.sqrt(np.maximum(cv2.GaussianBlur(f * f, (0, 0), 12) - mu * mu, 4))
    n = np.clip((f - mu) / sd * 40 + 128, 0, 255).astype(np.uint8)
    mk = cv2.erode((ok & mask).astype(np.uint8), np.ones((9, 9), np.uint8)) * 255
    return n, mk


def match_pairs(src, max_cam=12.0, lo=2.0, hi=10.0):
    z = np.load(src) if isinstance(src, str) else src
    pids = [str(p) for p in z['_pids']]; cams = np.asarray(z['_cams'], float); x0 = float(z['_x0']); y1 = float(z['_y1']); R4 = float(z['_res'])
    G = {p: z[p].astype(np.float32) for p in pids}
    h = G[pids[0]].shape[0]; yy, xx = np.mgrid[0:h, 0:h]; X = x0 + (xx + 0.5) * R4; Y = y1 - (yy + 0.5) * R4
    sift = cv2.SIFT_create(contrastThreshold=0.02); bf = cv2.BFMatcher(cv2.NORM_L2)
    pairs, inl_pts = [], []
    for a in range(len(pids)):
        for b in range(a + 1, len(pids)):
            ca, cb = cams[a][:2], cams[b][:2]
            if np.linalg.norm(ca - cb) > max_cam:
                continue
            da = np.hypot(X - ca[0], Y - ca[1]); db = np.hypot(X - cb[0], Y - cb[1]); m = (da > lo) & (da < hi) & (db > lo) & (db < hi)
            if m.sum() * R4 * R4 < 4:
                continue
            na, ma = _norm(G[pids[a]], m); nb, mb = _norm(G[pids[b]], m)
            ka, fa = sift.detectAndCompute(na, ma); kb, fb = sift.detectAndCompute(nb, mb)
            res = dict(a=pids[a], b=pids[b], area_m2=round(float(m.sum() * R4 * R4), 1), feats=[len(ka), len(kb)], matches=0, inliers=0, ok=False)
            if fa is None or fb is None or len(ka) < 3 or len(kb) < 3:
                pairs.append(res); continue
            good = [x for x, y in (t for t in bf.knnMatch(fa, fb, k=2) if len(t) == 2) if x.distance < 0.8 * y.distance]
            if len(good) < 3:
                res['matches'] = len(good); pairs.append(res); continue
            pa = np.array([ka[g.queryIdx].pt for g in good]); pb = np.array([kb[g.trainIdx].pt for g in good])
            d = (pb - pa) * R4; d[:, 1] *= -1                                         # (동, 북) m
            best = max((np.linalg.norm(d - d[i], axis=1) < TOL for i in range(len(d))), key=lambda v: v.sum())
            sh = np.median(d[best], axis=0); near = np.linalg.norm(d, axis=1) < 1.5
            ok = best.sum() >= MIN_INL and best.sum() >= MIN_RATIO * max(near.sum(), 1)
            res.update(matches=len(good), inliers=int(best.sum()), near_matches=int(near.sum()), ok=bool(ok), shift_m=np.round(sh, 3).tolist(),
                       shift_abs_m=round(float(np.linalg.norm(sh)), 3), inlier_spread_m=round(float(np.median(np.linalg.norm(d[best] - sh, axis=1))), 3))
            pairs.append(res)
            if ok:                                                                   # 세계 좌표 (동 · 북, 고른 틀) 의 안 짝
                wa = np.stack([x0 + pa[best, 0] * R4, y1 - pa[best, 1] * R4], 1); wb = np.stack([x0 + pb[best, 0] * R4, y1 - pb[best, 1] * R4], 1)
                inl_pts.append((pids[a], pids[b], wa, wb))
    return pairs, inl_pts


def summary(pairs, cams=None, pids=None):
    good = [r for r in pairs if r['ok']]
    out = dict(pairs=len(pairs), reliable=len(good))
    if good:
        s = np.array([r['shift_abs_m'] for r in good])
        out.update(shift_abs_median_m=round(float(np.median(s)), 3), shift_abs_p90_m=round(float(np.percentile(s, 90)), 3),
                   within_10cm=round(float((s < 0.10).mean()), 3), within_25cm=round(float((s < 0.25).mean()), 3),
                   inliers_median=int(np.median([r['inliers'] for r in good])))
        if cams is not None:
            cc = np.asarray(cams)[:, :2]; ev = np.linalg.eigh(np.cov((cc - cc.mean(0)).T))[1][:, -1]; road = ev / np.linalg.norm(ev)
            sh = np.array([r['shift_m'] for r in good])
            out.update(road_dir_deg=round(float(np.degrees(np.arctan2(road[0], road[1]))), 1),
                       along_abs_median_m=round(float(np.median(np.abs(sh @ road))), 3),
                       across_abs_median_m=round(float(np.median(np.abs(sh @ np.array([road[1], -road[0]])))), 3))
    return out


if __name__ == '__main__':
    P, _ = match_pairs(sys.argv[1]); z = np.load(sys.argv[1])
    print(summary(P, z['_cams']))
