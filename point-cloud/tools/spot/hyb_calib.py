"""12절 보정: 평가에 쓰지 않는 6곳에서 Depth Pro 2 고리 뷰 (±35°) 의 '거리 ÷ 자기 메시 거리' 를 광선 올려본각 5° 칸으로 모아 전환 올려본각을 정한다 (내부 전용, CPU).
사용: taskset -c 0-11 ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/hyb_calib.py <views 폴더> <out.json> <pano,…>
- 화소는 4 화소 간격으로 고른다. 메시 거리 1–80 m 인 광선만 쓴다. 하늘은 메시가 없어 저절로 빠진다 (보정 6곳에는 SAM 3 가림판이 없다).
- 묶음마다 (옆면 · 아래 고리 · 위 고리) 칸별 로그 비 중앙을 낸다. 옆면은 |올려본각| < 10° 칸, 아래 고리는 −30 – −10°, 위 고리는 10 – 30° 칸의 값으로 나눈다 (12-1).
- 전환 올려본각: 겹침 칸에서 바깥으로 가며 6곳 중앙 비가 1 ± 5 % 안에 연달아 드는 마지막 칸의 끝 (범위 −75 – −20° · 20 – 75°).
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import open3d as o3d
import spotlib

VD, OUTJ, PIDS = sys.argv[1], sys.argv[2], sys.argv[3].split(',')
R0 = spotlib.R0; ST = 4; EB = np.arange(-90, 91, 5)
GROUPS = {'sides': 0.0, 'down': -35.0, 'up': 35.0}
NORM = {'sides': (-10, 10), 'down': (-30, -10), 'up': (10, 30)}


def spot(pid):
    a = np.load(os.path.join(VD, pid, 'da3.npz')); D, RV, K, P = a['depth'], a['R_view'], a['K'], a['pitch']
    mz = np.load(os.path.join(R0, 'work', 'panos_all', pid, 'model.npz')); V = mz['vertices'].astype(np.float64)
    Pm = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1).astype(np.float32)
    sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
    tm.vertex.positions = o3d.core.Tensor(Pm); tm.triangle.indices = o3d.core.Tensor(mz['faces'].astype(np.int32)); sc.add_triangles(tm)
    H, W = D.shape[1:]
    jj, ii = np.meshgrid(np.arange(ST // 2, W, ST) + 0.5, np.arange(ST // 2, H, ST) + 0.5)
    ray = np.stack([(jj - K[0, 2]) / K[0, 0], (ii - K[1, 2]) / K[1, 1], np.ones_like(jj)], -1).reshape(-1, 3); nr = np.linalg.norm(ray, axis=1)
    out = {}
    for g, p in GROUPS.items():
        Ls, Es = [], []
        for i in np.flatnonzero(np.isclose(P, p)):
            d = D[i][ST // 2::ST, ST // 2::ST].reshape(-1).astype(np.float64)
            dun = (ray @ RV[i]) / nr[:, None]
            t = sc.cast_rays(o3d.core.Tensor(np.concatenate([np.zeros_like(dun), dun], 1).astype(np.float32)))['t_hit'].numpy()
            ok = (d > 0) & np.isfinite(t) & (t >= 1) & (t <= 80)
            Ls.append(np.log(d[ok] * nr[ok] / t[ok])); Es.append(np.degrees(np.arcsin(np.clip(dun[ok, 2], -1, 1))))
        L, E = np.concatenate(Ls), np.concatenate(Es)
        a_, b_ = NORM[g]; base = float(np.median(L[(E >= a_) & (E < b_)]))
        bins = {}
        for lo, hi in zip(EB[:-1], EB[1:]):
            s = (E >= lo) & (E < hi)
            if s.sum() >= 300:
                bins[f'{lo}'] = dict(n=int(s.sum()), log_ratio=round(float(np.median(L[s]) - base), 4))
        out[g] = dict(base_scale=round(math.exp(base), 4), bins=bins)
    return out


def cutoff(med, start, step, lim):
    """start 칸 (아래로 −30 / 위로 25) 에서 step 방향으로, 1 ± 5 % 안이 이어지는 마지막 칸의 끝."""
    e = start; last = None
    while (step < 0 and e >= lim) or (step > 0 and e + 5 <= lim):
        k = f'{e}'
        if k not in med or abs(math.exp(med[k]) - 1) > 0.05:
            break
        last = e if step < 0 else e + 5
        e += step
    return last


def main():
    res = {pid[:8]: spot(pid) for pid in PIDS}
    summ = {}
    for g in GROUPS:
        keys = sorted({k for r in res.values() for k in r[g]['bins']}, key=int)
        med = {k: float(np.median([r[g]['bins'][k]['log_ratio'] for r in res.values() if k in r[g]['bins']])) for k in keys
               if sum(k in r[g]['bins'] for r in res.values()) >= 4}
        summ[g] = dict(ratio_median={k: round(math.exp(v), 4) for k, v in med.items()},
                       base_scale_median=round(float(np.median([r[g]['base_scale'] for r in res.values()])), 4))
        print(g, '6곳 중앙 비 (칸 아래 끝: 비):', {k: round(math.exp(v), 3) for k, v in med.items()}, '| 기준 칸 메시 축척 중앙', summ[g]['base_scale_median'], flush=True)
        summ[g]['_med'] = med
    e_low = cutoff(summ['down']['_med'], -30, -5, -75)
    e_high = cutoff(summ['up']['_med'], 25, 5, 75)
    e_low = max(-75, min(-20, e_low)) if e_low is not None else -20
    e_high = min(75, max(20, e_high)) if e_high is not None else 20
    for g in summ:
        summ[g].pop('_med')
    json.dump(dict(spots=PIDS, per_spot=res, summary=summ, e_low=e_low, e_high=e_high, rule='12-1'), open(OUTJ, 'w'), ensure_ascii=False, indent=1)
    print('전환 올려본각: 아래', e_low, '° · 위', e_high, '°')


if __name__ == '__main__':
    main()
