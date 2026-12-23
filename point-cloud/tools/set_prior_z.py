"""database 의 위치 사전값 z 를 땅 높이 + 카메라 높이로 다시 쓴다 (2026-11-09).

왜: COLMAP 4.2.1 은 사전값에 맞출 때 (AlignReconstructionToPosePriors → EstimateSim3dRobust) 3점 표본의 좌표 행렬 계수가 3 인지
가운데로 옮기지 않고 본다 (solvers/similarity_transform.h). 사전값 z 가 모두 0 이면 계수가 2 라서 늘 맞춤이 실패하고 사전값이 쓰이지 않는다.
- z = v5 장면에서 위에서 내려 본 첫 땅 면 (무리 site · ground) 높이 + 카메라 높이 (기본 2.15 m: COLMAP 151곳 실측, REPORT 6절).
- 공분산은 그대로 (xy σ 3 m, z σ --sz). 항공 · 드론 (종류 AIR · DRONE) 은 GPS 가 카메라 자리라고 볼 수 없어 사전값을 지운다.
사용: 1) ~/apt-recon/venv/bin/python -I set_prior_z.py <database.db> <stats.json> <v5_scene.npz> --dry   → <database.db>.prior_z.npy (open3d 필요)
      2) venv-mvs/bin/python -I set_prior_z.py <database.db> <stats.json> - --z-npy <database.db>.prior_z.npy   → database 에 쓴다 (pycolmap 4.2.1 판으로)
"""
import argparse, json
import numpy as np


def ground_z(npz, xy):
    import open3d as o3d
    z = np.load(npz)
    keep = np.isin(z['G'], (1, 3))   # site · ground
    sc = o3d.t.geometry.RaycastingScene(); m = o3d.t.geometry.TriangleMesh()
    m.vertex.positions = o3d.core.Tensor(z['V']); m.triangle.indices = o3d.core.Tensor(z['F'][keep]); sc.add_triangles(m)
    o = np.hstack([xy, np.full((len(xy), 1), 600.0)]).astype(np.float32)
    d = np.tile(np.array([[0, 0, -1.0]], np.float32), (len(xy), 1))
    return 600.0 - sc.cast_rays(o3d.core.Tensor(np.hstack([o, d])))['t_hit'].numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('db'); ap.add_argument('stats'); ap.add_argument('npz')
    ap.add_argument('--cam-h', type=float, default=2.15); ap.add_argument('--sxy', type=float, default=3.0); ap.add_argument('--sz', type=float, default=20.0)
    ap.add_argument('--dry', action='store_true'); ap.add_argument('--z-npy', help='1) 에서 만든 카메라 z (땅 + 카메라 높이) 를 그대로 쓴다')
    a = ap.parse_args()
    sel = json.load(open(a.stats))['sel']
    xy = np.array([[s['x'], s['y']] for s in sel])
    gz = np.load(a.z_npy) - a.cam_h if a.z_npy else ground_z(a.npz, xy)
    out = {'cam_h': a.cam_h, 'sxy': a.sxy, 'sz': a.sz, 'n_sel': len(sel)}
    air = np.array([s.get('type') in ('AIR', 'DRONE') for s in sel])
    ok = np.isfinite(gz) & ~air
    out['ground_missing'] = int((~np.isfinite(gz) & ~air).sum()); out['air_dropped'] = int(air.sum())
    out['z_percentiles_0_5_50_95_100'] = np.percentile(gz[ok] + a.cam_h, [0, 5, 50, 95, 100]).round(2).tolist()
    if not a.z_npy:
        np.save(a.db + '.prior_z.npy', np.where(ok, gz + a.cam_h, np.nan))
    if a.dry:
        print(json.dumps(out, ensure_ascii=False)); return
    import pycolmap
    db = pycolmap.Database.open(a.db)
    by_name = {im.name: im for im in db.read_all_images()}
    db.clear_pose_priors()
    cov = np.diag([a.sxy ** 2, a.sxy ** 2, a.sz ** 2]); n = 0
    for s, z, k in zip(sel, gz, ok):
        if not k:
            continue
        im = by_name[f'front/{s["pid"]}.jpg']
        pp = pycolmap.PosePrior()
        pp.corr_data_id = pycolmap.data_t(pycolmap.sensor_t(pycolmap.SensorType.CAMERA, im.camera_id), im.image_id)
        pp.position = np.array([s['x'], s['y'], float(z) + a.cam_h]); pp.position_covariance = cov
        pp.coordinate_system = pycolmap.PosePriorCoordinateSystem.CARTESIAN
        db.write_pose_prior(pp); n += 1
    out['written'] = n; out['db_pose_priors'] = db.num_pose_priors(); db.close()
    print(json.dumps(out, ensure_ascii=False))


if __name__ == '__main__':
    main()
