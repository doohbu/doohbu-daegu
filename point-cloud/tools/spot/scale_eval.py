"""13절 평가: 섞은 판의 절대 축척 두 가지 (hyb = 카메라 높이 2.40 m 맞춤, hyb_m = Depth Pro 2 미터 그대로) 를 독립 자료로 견준다 (내부 전용).
사용: taskset -c 0-15 ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/scale_eval.py <out.json>
- (1) SXE SfM 비 (30 m 안, faces.json) · (2) SXE 메시 거리 중앙 (faces.json) · (3) 메시 6곳 절대 축척 (fused_eval.large_shape 의 valid 축척) · (4) SXE 같은 날 NCC.
- 진단: SXE 에서 SfM 점 비를 광선 올려본각 칸으로 나눈다 (rgbd.npz 의 등장방형 거리, depth_to_faces 점검과 같은 계산).
  메시 6곳의 예측 카메라 높이 (faces.json) 를 자기 메시로 잰 실제 높이 (dp2_eval.mesh_cam_height) 와 견준다.
"""
import importlib.util, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

OUTJ = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv; sys.argv = ['x', '/dev/null']
def _load(name):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
FE = _load('fused_eval'); DE = _load('dp2_eval')
sys.argv = _argv
R0 = FE.R0; L = os.path.join(R0, 'work', 'spot_lab'); MESH6, SXE = FE.MESH6, FE.SXE
VARS = {'s75ref': (os.path.join(L, 'fused', 'faces_s75ref'), os.path.join(L, 'fused', 'compare_faces_s75ref_r1024')),
        'hyb': (os.path.join(L, 'hyb', 'faces_hyb'), os.path.join(L, 'hyb', 'compare_hyb_r1024')),
        'hyb_m': (os.path.join(L, 'hyb', 'faces_hyb_m'), os.path.join(L, 'hyb', 'compare_hyb_m_r1024'))}
EBINS = [(-90, -20, '땅'), (-20, 10, '수평'), (10, 90, '위')]
MODEL = os.path.join(R0, 'work', 'spot_SXE', 'colmap', 'sparse', '0')


def sfm_points():
    ims = {}
    L_ = [l for l in open(os.path.join(MODEL, 'images.txt')) if not l.startswith('#')]
    for k in range(0, len(L_), 2):
        t = L_[k].split()
        if len(t) >= 10:
            ims[int(t[0])] = t[9]
    mine = {i for i, nm in ims.items() if SXE in nm}
    P3 = []
    for l in open(os.path.join(MODEL, 'points3D.txt')):
        if l.startswith('#'):
            continue
        t = l.split()
        if mine & set(map(int, t[8:][0::2])):
            P3.append([float(x) for x in t[1:4]])
    return np.array(P3)


def sfm_by_elev(sd, P3):
    z = np.load(os.path.join(sd, 'rgbd.npz')); er = z['depth']; Rp, Cp = z['Rp'], z['Cp']; GH, GW = er.shape
    Xs = (P3 - Cp) @ Rp; ds = np.linalg.norm(Xs, axis=1); us = Xs / ds[:, None]
    yy = np.degrees(np.arctan2(us[:, 0], us[:, 1])); pp = np.degrees(np.arcsin(np.clip(us[:, 2], -1, 1)))
    cx = np.clip(((yy + 180) / 360 * GW).astype(int), 0, GW - 1); cy = np.clip(((90 - pp) / 180 * GH).astype(int), 0, GH - 1)
    r = er[cy, cx]; ok = np.isfinite(r) & (r > 0) & (ds < 30)
    out = {}
    for lo, hi, nm in EBINS:
        s = ok & (pp >= lo) & (pp < hi)
        out[nm] = dict(n=int(s.sum()), ratio_median=round(float(np.median(ds[s] / r[s])), 3) if s.sum() >= 5 else None)
    out['모두 (30 m 안)'] = dict(n=int(ok.sum()), ratio_median=round(float(np.median(ds[ok] / r[ok])), 3))
    return out


def main():
    P3 = sfm_points()
    res = dict(per={}, sxe={}, cam_h_true={p[:8]: DE.mesh_cam_height(p)[0] for p in MESH6})
    res['cam_h_true'][SXE[:8]] = 2.40
    for v, (root, cmp_) in VARS.items():
        for pid in MESH6 + [SXE]:
            sd = os.path.join(root, pid); fj = json.load(open(os.path.join(sd, 'faces.json')))
            rec = dict(ground_plane=fj['ground_plane'], checks=fj.get('checks'))
            if pid in MESH6:
                lg = FE.large_shape(sd, pid); rec['abs_scale_vs_mesh'] = lg['valid']['scale']; rec['shape'] = lg['valid']['shape']
            res['per'][f'{v}|{pid[:8]}'] = rec
        d = json.load(open(os.path.join(cmp_, 'compare.json')))
        res['sxe'][v] = dict(ncc_same=d['summary']['같은 날 (2025-09-11)']['ncc']['da3'], same_day={t['name']: t['da3']['ncc'] for t in d['targets'] if t['same_day']},
                             sfm_by_elev=sfm_by_elev(os.path.join(root, SXE), P3))
    m6 = [p[:8] for p in MESH6]
    S = {}
    for v in VARS:
        g = lambda p: res['per'][f'{v}|{p}']
        sc = {p: g(p)['abs_scale_vs_mesh'] for p in m6}
        S[v] = dict(sfm30=g(SXE[:8])['checks']['sfm_points_kept']['ratio_within_30m_median'], mesh_sxe=g(SXE[:8])['checks']['naver_mesh_all_valid']['dist_median_m'],
                    abs_scale=sc, abs_log_median=round(float(np.median([abs(math.log(x)) for x in sc.values()])), 4),
                    shape={p: g(p)['shape'] for p in m6}, h_pred={p: round(g(p)['ground_plane']['h_pred'], 3) for p in m6 + [SXE[:8]]},
                    ncc_same=res['sxe'][v]['ncc_same'], sfm_by_elev=res['sxe'][v]['sfm_by_elev'])
    res['summary'] = S
    a, b = S['hyb'], S['hyb_m']
    n_low = sum(res['sxe']['hyb_m']['same_day'][k] < res['sxe']['hyb']['same_day'][k] for k in res['sxe']['hyb']['same_day'])
    c1 = abs(b['sfm30'] - 1) < abs(a['sfm30'] - 1); c3 = b['abs_log_median'] <= a['abs_log_median'] + 0.01; c4 = n_low < 5
    worse = (abs(b['sfm30'] - 1) > abs(a['sfm30'] - 1)) and (b['abs_log_median'] > a['abs_log_median'] + 0.01)
    res['verdict'] = dict(c1_sfm=c1, c3_mesh=c3, c4_ncc_not_lower=c4, ncc_lower=n_low, verdict='나음' if (c1 and c3 and c4) else ('나쁨' if worse else '가르지 못함'))
    json.dump(res, open(OUTJ, 'w'), ensure_ascii=False, indent=1)
    for v, s in S.items():
        print(f'[{v}] SXE SfM 비 {s["sfm30"]} · SXE 메시 {s["mesh_sxe"]} m · 메시 6곳 축척 {[round(x, 3) for x in s["abs_scale"].values()]} (|로그| 중앙 {s["abs_log_median"]}) · '
              f'같은 날 NCC {s["ncc_same"]} | SfM 비 올려본각별 {s["sfm_by_elev"]} | 카메라 높이 {s["h_pred"]}', flush=True)
    print('메시로 잰 실제 카메라 높이', res['cam_h_true'])
    print('판정', res['verdict'])


if __name__ == '__main__':
    main()
