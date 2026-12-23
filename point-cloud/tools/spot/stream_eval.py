"""9절 평가: 스트리밍 복원 모델의 프레임별 깊이 · 궤적을 독립 자료 (자기 네이버 메시 · GPS · 네이버 방향) 와 견준다 (내부 전용).
사용: ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/stream_eval.py <out.json> <이름>=<결과 폴더> [...] [--face front|right|left|back]
- --face (10절): 그 면의 영상을 잰다. 광선 · 메시 거리 캐시 · DA3 합친 판의 깊이와 가림판 · 메시 ICP 견줌의 카메라 회전 · 방향 잣대의 면 방위가 그 면을 따른다.
- 결과 폴더 형식: poses.npy (N,4,4 카메라 → 세계, 카메라 틀 x 오른쪽 · y 아래 · z 앞) 와
  local_points.npy (N,280,504,3, 카메라 틀 점) 또는 depth.npy (N,280,504, z 깊이, 광선은 아래 RAY).
- 입력 뷰 (9-1): front 면 2048 px 를 너비 504 로 줄이고 가운데 280 줄 (줄인 판의 112–391 줄) 을 쓴다. 광선 x = (u+0.5−252)/252, y = (v+112+0.5−252)/252, z = 1.
- 깊이: 그 파노라마의 메시 (꼭짓점 (−x, z, y) 로 파노라마 틀) 에 광선을 쏜다. 메시 거리 1–80 m. L = log(r / t), 축척 = exp(중앙 L), 모양 = 중앙 |L − 중앙 L|.
- DA3 견줌 (메시 6곳): fused/faces_s75ref · faces_s90 · work/spot_vo/faces (ref_c4) 의 depth_front.npy 를 같은 광선의 화소 (2048 격자, 가장 가까운 화소) 에서 읽는다.
  공통 화소 = 메시 1–80 m · 모든 판에 깊이 있음 · s75ref 가림판 0.
- 궤적: 카메라 중심을 GPS (동 · 북 · 네이버 고도) 에 Umeyama 닮음 맞춤. 축척 · RMSE (3D · 수평 · 높이), 축척 1 고정 맞춤 RMSE, 걸음 길이 비 중앙.
- 방향: 닮음 맞춤 회전을 앞 방향 (카메라 z) 에 쓴 뒤 수평 방위를 네이버 방향과 견준다 (중앙 차를 뺀 RMS · 최대).
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import spotlib

R0 = spotlib.R0
S = os.path.join(R0, 'work', 'spot_lab', 'stream')
MAN = json.load(open(os.path.join(S, 'manifest_0716.json')))['frames']
FACE = sys.argv[sys.argv.index('--face') + 1] if '--face' in sys.argv else 'front'
FACE_YAW = {'front': 0.0, 'right': 90.0, 'back': 180.0, 'left': 270.0}[FACE]
W, H, CROP = 504, 280, 112
MESH6 = ['5_zHRfaM17xovyoDA4qsuw', 'q5rT7C_T0qpY1nyhiWLQpA', 'TtDz9GvalXchPlRtixbaaw', 'gJDgd5gdh-6TMaoqItirVQ', 'ZQIJzN62lVLIyWlRhCUpjw', '8Jv2_DeAbHRybQZS0u7j-g']
R_BINS = [1, 3, 5, 10, 20, 40, 80]
uu, vv = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
RAY = np.stack([(uu - 252) / 252, (vv + CROP - 252) / 252, np.ones_like(uu)], -1)
NR = np.linalg.norm(RAY, axis=-1)
DPANO = ((RAY.reshape(-1, 3) @ spotlib.FR[FACE]) / NR.reshape(-1, 1)).astype(np.float32)
FX = np.clip(((uu) * 2048 / W).astype(int), 0, 2047); FY = np.clip(((vv + CROP) * 2048 / W).astype(int), 0, 2047)


def mesh_t():
    cache = os.path.join(S, f'mesh_t_0716_{FACE}.npy')
    if os.path.exists(cache):
        return np.load(cache)
    import open3d as o3d
    T = np.full((len(MAN), H, W), np.nan, np.float32)
    for k, fr in enumerate(MAN):
        mz = np.load(os.path.join(R0, 'work', 'panos_all', fr['pano'], 'model.npz')); V = mz['vertices'].astype(np.float64)
        P = np.stack([-V[:, 0], V[:, 2], V[:, 1]], 1).astype(np.float32)
        sc = o3d.t.geometry.RaycastingScene(); tm = o3d.t.geometry.TriangleMesh()
        tm.vertex.positions = o3d.core.Tensor(P); tm.triangle.indices = o3d.core.Tensor(mz['faces'].astype(np.int32)); sc.add_triangles(tm)
        t = sc.cast_rays(o3d.core.Tensor(np.concatenate([np.zeros_like(DPANO), DPANO], 1)))['t_hit'].numpy()
        T[k] = np.where(np.isfinite(t), t, np.nan).reshape(H, W)
    np.save(cache, T)
    return T


def dist_maps(d):
    """프레임 k 의 거리 지도를 504×280 격자로 낸다. 더 큰 출력 (같은 가로세로 비 · 같은 비율로 자름) 은 504 격자 화소 중심이 든 화소를 읽는다."""
    if os.path.exists(os.path.join(d, 'local_points.npy')):
        lp = np.load(os.path.join(d, 'local_points.npy'), mmap_mode='r')
        f = lambda k: np.linalg.norm(np.asarray(lp[k], np.float32), axis=-1)
        hw = lp.shape[1:3]
    else:
        dp = np.load(os.path.join(d, 'depth.npy'), mmap_mode='r')
        hw = dp.shape[1:3]
        sc = hw[1] / W
        ys, xs = np.meshgrid(np.arange(hw[0]) + 0.5, np.arange(hw[1]) + 0.5, indexing='ij')
        nr = np.linalg.norm(np.stack([(xs - hw[1] / 2) / (252 * sc), (ys + CROP * sc - hw[1] / 2) / (252 * sc), np.ones_like(xs)], -1), axis=-1)
        f = lambda k: np.asarray(dp[k], np.float32) * nr
    if tuple(hw) == (H, W):
        return f
    sc = hw[1] / W
    assert abs(hw[0] - H * sc) < 1, hw
    iy = np.clip(((vv) * sc).astype(int), 0, hw[0] - 1); ix = np.clip(((uu) * sc).astype(int), 0, hw[1] - 1)
    return lambda k: f(k)[iy, ix]


def shape_stats(r, t, sel):
    ok = sel & np.isfinite(r) & (r > 0) & np.isfinite(t) & (t >= 1) & (t <= 80)
    if ok.sum() < 200:
        return None
    L = np.log(r[ok] / t[ok]); m = float(np.median(L)); dev = L - m; tt = t[ok]
    cs = [round(float(math.exp(np.median(L[(tt >= a) & (tt < b)]))), 4) if ((tt >= a) & (tt < b)).sum() >= 100 else None for a, b in zip(R_BINS[:-1], R_BINS[1:])]
    return dict(n=int(ok.sum()), scale=round(math.exp(m), 4), shape=round(float(np.median(np.abs(dev))), 5),
                within5=round(float((np.abs(dev) < 0.05).mean()), 4), scale_by_range=cs)


def umeyama(src, dst, with_scale=True):
    ms, md = src.mean(0), dst.mean(0); a, b = src - ms, dst - md
    U, D, Vt = np.linalg.svd(b.T @ a / len(src)); Sg = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        Sg[2, 2] = -1
    Rm = U @ Sg @ Vt
    s = float(np.trace(np.diag(D) @ Sg) / (a ** 2).sum(1).mean()) if with_scale else 1.0
    return s, Rm, md - s * Rm @ ms


def trajectory(poses):
    C = poses[:, :3, 3].astype(np.float64)
    G = np.array([[f['east'], f['north'], 0.0] for f in MAN]); G[:, 2] = [f.get('alt', 0.0) for f in MAN]
    out = {}
    for tag, ws in (('sim3', True), ('se3', False)):
        s, Rm, t = umeyama(C, G, ws); A = (s * (Rm @ C.T)).T + t; e = A - G
        out[tag] = dict(scale=round(s, 4), rmse_3d=round(float(np.sqrt((e ** 2).sum(1).mean())), 3),
                        rmse_h=round(float(np.sqrt((e[:, :2] ** 2).sum(1).mean())), 3), rmse_v=round(float(np.sqrt((e[:, 2] ** 2).mean())), 3),
                        max_h=round(float(np.sqrt((e[:, :2] ** 2).sum(1)).max()), 3))
        if ws:
            fwd = (Rm @ poses[:, :3, 2].T).T
            b = np.degrees(np.arctan2(fwd[:, 0], fwd[:, 1])) % 360
            dh = (b - (np.array([f['heading'] for f in MAN]) + FACE_YAW) + 180) % 360 - 180
            out['heading'] = dict(offset=round(float(np.median(dh)), 2), rms=round(float(np.sqrt(((dh - np.median(dh)) ** 2).mean())), 2),
                                  max=round(float(np.abs(dh - np.median(dh)).max()), 2))
            out['aligned_xyz'] = A.round(3).tolist()
    st = np.linalg.norm(np.diff(C, axis=0), axis=1); sg = np.linalg.norm(np.diff(G, axis=0), axis=1)
    out['step_ratio_median'] = round(float(np.median(st / sg)), 4)
    out['step_ratio_first_last_third'] = [round(float(np.median((st / sg)[:30])), 4), round(float(np.median((st / sg)[-30:])), 4)]
    return out


def rel_vs_mesh(poses):
    """이웃 곳 상대 자세를 메시 ICP (stream_meshpair.py) 와 견준다. 카메라 틀 (OpenCV) → 파노라마 틀은 FR['front'] 의 전치다.
    쓰는 짝: ICP 일치율 ≥ 0.3 · 시작값에서 이동 < 1.5 m · 회전 < 5°."""
    mp = os.path.join(S, 'eval', 'meshpair.json')
    if not os.path.exists(mp):
        return None
    Rpc = spotlib.FR[FACE].T
    rot, dirr, scl = [], [], []
    for x in json.load(open(mp))['pairs']:
        if x['fitness'] < 0.3 or x['trans_change'] >= 1.5 or x['rot_change_deg'] >= 5:
            continue
        k = x['i']; T = np.array(x['T'])
        Tm = np.linalg.inv(poses[k]) @ poses[k + 1]
        Rp = Rpc @ Tm[:3, :3] @ Rpc.T; tp = Rpc @ Tm[:3, 3]
        dR = Rp.T @ T[:3, :3]
        rot.append(math.degrees(math.acos(np.clip((np.trace(dR) - 1) / 2, -1, 1))))
        dirr.append(math.degrees(math.acos(np.clip(tp @ T[:3, 3] / (np.linalg.norm(tp) * np.linalg.norm(T[:3, 3])), -1, 1))))
        scl.append(np.linalg.norm(tp) / np.linalg.norm(T[:3, 3]))
    scl = np.array(scl)
    return dict(pairs=len(rot), rot_err_median=round(float(np.median(rot)), 3), rot_err_p90=round(float(np.percentile(rot, 90)), 3),
                dir_err_median=round(float(np.median(dirr)), 3), dir_err_p90=round(float(np.percentile(dirr, 90)), 3),
                step_scale_median=round(float(np.median(scl)), 4), step_scale_spread=round(float(np.median(np.abs(scl / np.median(scl) - 1))), 4))


def main():
    outj = sys.argv[1]; methods = dict(a.split('=', 1) for a in sys.argv[2:] if '=' in a)
    import csv
    alt = {r['pano_id']: float(r['고도_m']) for r in csv.DictReader(open('/home/doohbu/lightlab/runs/streetview/all-index.csv', encoding='utf-8'))}
    for f in MAN:
        f['alt'] = alt[f['pano']]
    T = mesh_t()
    every = np.ones((H, W), bool)
    res = dict(face=FACE, view=dict(width=W, height=H, crop_top=CROP, fov_h=90.0, fov_v=round(2 * math.degrees(math.atan(140 / 252)), 2)), methods={})
    da3 = {}
    for p in MESH6:
        k = next(f['i'] for f in MAN if f['pano'] == p)
        srcs = {'da3_s75ref': os.path.join(S, '..', 'fused', 'faces_s75ref', p), 'da3_s90': os.path.join(S, '..', 'fused', 'faces_s90', p),
                'da3_ref_c4': os.path.join(R0, 'work', 'spot_vo', 'faces', p)}
        dd = {n: np.load(os.path.join(sd, f'depth_{FACE}.npy'))[FY, FX].astype(np.float32) * NR for n, sd in srcs.items()}
        msk = np.asarray(Image.open(os.path.join(srcs['da3_s75ref'], f'mask_{FACE}.png')))[FY, FX] == 0
        da3[p] = (k, dd, msk)
    for name, d in methods.items():
        dm = dist_maps(d); per = []
        for f in MAN:
            r = dm(f['i']); st = shape_stats(r, T[f['i']], every)
            per.append(dict(i=f['i'], pano=f['pano'][:8], **(st or {})))
        ok = [x for x in per if 'scale' in x]
        sc = np.array([x['scale'] for x in ok]); sh = np.array([x['shape'] for x in ok])
        rec = dict(frames=len(ok), scale_median=round(float(np.median(sc)), 4), scale_iqr=[round(float(np.percentile(sc, 25)), 4), round(float(np.percentile(sc, 75)), 4)],
                   share_within10=round(float((np.abs(sc - 1) <= 0.10).mean()), 3), share_within5=round(float((np.abs(sc - 1) <= 0.05).mean()), 3),
                   shape_median=round(float(np.median(sh)), 5), within5_median=round(float(np.median([x['within5'] for x in ok])), 4),
                   scale_thirds=[round(float(np.median(sc[a:b])), 4) for a, b in ((0, 30), (30, 61), (61, 91))],
                   scale_by_range_median=[round(float(np.median([x['scale_by_range'][j] for x in ok if x['scale_by_range'][j] is not None])), 4)
                                          if any(x['scale_by_range'][j] is not None for x in ok) else None for j in range(len(R_BINS) - 1)],
                   per_frame=per)
        if os.path.exists(os.path.join(d, 'poses.npy')):          # 한 장씩 돈 DA3 대조는 궤적이 없다
            poses = np.load(os.path.join(d, 'poses.npy'))
            rec['trajectory'] = trajectory(poses)
            rec['rel_vs_mesh'] = rel_vs_mesh(poses)
        res['methods'][name] = rec
    # 메시 6곳: 모든 DA3 판과 모든 모델에 깊이가 있고 s75ref 가림판이 0 인 같은 화소에서 견준다.
    res['da3_mesh6_common'] = {}
    for p, (k, dd, msk) in da3.items():
        rs = {name: dist_maps(d)(k) for name, d in methods.items()}
        common = msk.copy()
        for x in list(dd.values()) + list(rs.values()):
            common &= np.isfinite(x) & (x > 0)
        res['da3_mesh6_common'][p[:8]] = {n: shape_stats(x, T[k], common) for n, x in dd.items()}
        for name, r in rs.items():
            res['methods'][name].setdefault('mesh6_common', {})[p[:8]] = shape_stats(r, T[k], common)
    json.dump(res, open(outj, 'w'), ensure_ascii=False, indent=1)
    print('뷰', res['view'])
    for name, rec in res['methods'].items():
        print(f'[{name}] 깊이 축척 중앙 {rec["scale_median"]} (사분위 {rec["scale_iqr"]}, ±10 % 안 {rec["share_within10"]}, ±5 % 안 {rec["share_within5"]}, 세 토막 {rec["scale_thirds"]})'
              f' | 모양 중앙 {rec["shape_median"]} · 5 % 안 {rec["within5_median"]} | 거리 칸 축척 {rec["scale_by_range_median"]}')
        if 'trajectory' not in rec:
            continue
        tr = rec['trajectory']
        print(f'   궤적 닮음 축척 {tr["sim3"]["scale"]} · RMSE 3D {tr["sim3"]["rmse_3d"]} 수평 {tr["sim3"]["rmse_h"]} (최대 {tr["sim3"]["max_h"]}) 높이 {tr["sim3"]["rmse_v"]}'
              f' | 축척 1 고정 RMSE {tr["se3"]["rmse_3d"]} | 걸음 비 {tr["step_ratio_median"]} {tr["step_ratio_first_last_third"]} | 방향 차 {tr["heading"]}')
        print(f'   메시 ICP 상대 자세 대비 {rec["rel_vs_mesh"]}')
    for p in MESH6:
        row = {n: (v['shape'] if v else None) for n, v in res['da3_mesh6_common'][p[:8]].items()}
        for name, rec in res['methods'].items():
            v = rec['mesh6_common'][p[:8]]; row[name] = v['shape'] if v else None
        print('메시 6곳 공통 화소 모양', p[:8], row)


if __name__ == '__main__':
    main()
