"""한 파노라마 12뷰의 회전 일관성을 뷰마다 잰다 (참값이 정확히 알려진 자세 시험).

사용: ~/apt-recon/venv/bin/python -I ffm_rig_views.py <out.json> <폴더:이름> [<폴더:이름> ...]
- 같은 파노라마의 뷰는 중심이 같고, 파노라마 틀에 대한 회전 R_view 가 정확히 알려져 있다 (큐브맵에서 다시 그린 뷰).
- 예측 cam_from_world R_k 에 대해 W_k = R_view_k^T R_k 는 같은 파노라마의 모든 뷰에서 같아야 한다.
- 파노라마마다 W_k 의 합을 SO(3) 에 투영한 평균과 각 W_k 의 각을 그 뷰의 회전 오차로 둔다.
- 결과: 판마다 뷰 오차 중앙 · 15° · 45° 넘는 뷰 수 · 15° 넘는 뷰의 이름별 수.
"""
import collections, json, os, sys
import numpy as np


def proj(M):
    U, _, Vt = np.linalg.svd(M)
    return U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt


def ang(R):
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))))


def main():
    out = sys.argv[1]
    res = {}
    for d, name in [x.rsplit(':', 1) for x in sys.argv[2:]]:
        n_chunks = len(json.load(open(os.path.join(d, 'chunks.json')))['chunks'])
        by = collections.defaultdict(list)
        for ci in range(n_chunks):
            c = np.load(os.path.join(d, f'chunk_{ci:03d}.npz'))
            R = c['extrinsic'][:, :3, :3].astype(np.float64); RV = c['R_view'].astype(np.float64)
            pano, face = c['pano'], c['face']
            for p in sorted(set(pano)):
                ix = np.where(pano == p)[0]
                W = np.stack([RV[k].T @ R[k] for k in ix])
                Rp = proj(W.sum(0))
                for k, Wk in zip(ix, W):
                    by[str(face[k])].append(ang(Wk @ Rp.T))
        allv = np.concatenate([np.array(v) for v in by.values()])
        res[name] = {'views': int(len(allv)), 'median_deg': round(float(np.median(allv)), 2),
                     'over15': int((allv > 15).sum()), 'over45': int((allv > 45).sum()),
                     'over15_by_view': {k: int((np.array(v) > 15).sum()) for k, v in sorted(by.items()) if (np.array(v) > 15).sum()}}
        r = res[name]
        print(f"{name}: 뷰 {r['views']} · 오차 중앙 {r['median_deg']:.2f}° · 15° 넘음 {r['over15']} · 45° 넘음 {r['over45']} · "
              f"15° 넘는 뷰 {r['over15_by_view']}", flush=True)
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
