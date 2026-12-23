"""9절 보조 기준: 이웃 곳 (약 5 m) 의 네이버 메시끼리 ICP 로 맞춰 상대 자세 (회전 · 이동) 를 얻는다 (내부 전용, CPU).
사용: ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/stream_meshpair.py <out.json>
- 메시는 그 파노라마 틀 (x 오른쪽 · y 앞 = front 면 · z 위) 에 있다 (꼭짓점 (−x, z, y)).
- 시작값: 네이버 방향 차 (z 축 회전) 와 GPS 걸음 (동 · 북 · 고도 차) 을 곳 i 틀로 돌린 값.
- 면 위 고른 점 (반경 30 m 안) 으로 점 → 면 ICP 를 세 단계 (대응 거리 2 · 0.7 · 0.25 m, Tukey 로버스트) 로 돈다.
- 기록: T (곳 i+1 틀 → 곳 i 틀), ICP 일치율 (fitness) · 남은 RMSE, 시작값에서 바뀐 각 · 이동.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import open3d as o3d
import spotlib

R0 = spotlib.R0
S = os.path.join(R0, 'work', 'spot_lab', 'stream')
MAN = json.load(open(os.path.join(S, 'manifest_0716.json')))['frames']
import csv
ALT = {r['pano_id']: float(r['고도_m']) for r in csv.DictReader(open('/home/doohbu/lightlab/runs/streetview/all-index.csv', encoding='utf-8'))}


def load(pid):
    mz = np.load(os.path.join(R0, 'work', 'panos_all', pid, 'model.npz')); V = mz['vertices'].astype(np.float64)
    P = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1); F = mz['faces'].astype(np.int32)
    F = F[np.linalg.norm(P[F].mean(1), axis=1) < 30]          # 먼 큰 면이 표본을 다 가져가지 않게, 면 중심 30 m 안 면만 쓴다
    m = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(P), o3d.utility.Vector3iVector(F))
    m.compute_triangle_normals()
    return m.sample_points_uniformly(number_of_points=100000, use_triangle_normal=True)


def rotz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def main():
    out = []
    pcs = {}
    for k in range(len(MAN) - 1):
        a, b = MAN[k], MAN[k + 1]
        for f in (a, b):
            if f['pano'] not in pcs:
                pcs[f['pano']] = load(f['pano'])
        pa, pb = pcs[a['pano']], pcs[b['pano']]
        ha, hb = math.radians(a['heading']), math.radians(b['heading'])
        dE, dN, dU = b['east'] - a['east'], b['north'] - a['north'], ALT[b['pano']] - ALT[a['pano']]
        t0 = np.array([dE * math.cos(ha) - dN * math.sin(ha), dE * math.sin(ha) + dN * math.cos(ha), dU])
        T = np.eye(4); T[:3, :3] = rotz(-(hb - ha)); T[:3, 3] = t0      # 곳 b 의 틀 → 곳 a 의 틀 (방위는 시계 방향 +, 틀 회전은 반시계 +)
        T_init = T.copy()
        for corr in (2.0, 0.7, 0.25):
            reg = o3d.pipelines.registration.registration_icp(
                pb, pa, corr, T, o3d.pipelines.registration.TransformationEstimationPointToPlane(o3d.pipelines.registration.TukeyLoss(k=corr)),
                o3d.pipelines.registration.ICPConvergenceCriteria(max_iteration=60))
            T = reg.transformation
        dR = T[:3, :3] @ T_init[:3, :3].T
        out.append(dict(i=k, a=a['pano'][:8], b=b['pano'][:8], T=np.round(T, 6).tolist(), fitness=round(reg.fitness, 4), rmse=round(reg.inlier_rmse, 4),
                        step_icp=round(float(np.linalg.norm(T[:3, 3])), 4), step_gps=round(float(np.linalg.norm(t0)), 4),
                        rot_change_deg=round(math.degrees(math.acos(np.clip((np.trace(dR) - 1) / 2, -1, 1))), 3),
                        trans_change=round(float(np.linalg.norm(T[:3, 3] - t0)), 3)))
        if len(pcs) > 4:
            pcs.pop(next(iter(pcs)))
    ok = [x for x in out if x['fitness'] >= 0.5]
    rat = np.array([x['step_icp'] / x['step_gps'] for x in ok])
    summ = dict(pairs=len(out), good=len(ok), fitness_median=round(float(np.median([x['fitness'] for x in out])), 3),
                rmse_median=round(float(np.median([x['rmse'] for x in ok])), 4),
                step_ratio_icp_over_gps=dict(median=round(float(np.median(rat)), 4), p10=round(float(np.percentile(rat, 10)), 4), p90=round(float(np.percentile(rat, 90)), 4)),
                rot_change_median_deg=round(float(np.median([x['rot_change_deg'] for x in ok])), 3),
                trans_change_median=round(float(np.median([x['trans_change'] for x in ok])), 3))
    json.dump(dict(summary=summ, pairs=out), open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False))


if __name__ == '__main__':
    main()
