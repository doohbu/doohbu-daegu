"""큰 SfM 조각을 축척이 같은 덩어리로 나눠 덩어리마다 따로 GPS 에 맞춘다 (2026-11-09, 12절).
왜: 수집 전부 SfM 세 판 (사전값 없음 · 강건 손실 · squared 손실) 모두 큰 조각이 축척이 다른 덩어리를 이어 붙인 것이었다.
    덩어리 안은 서로 맞으므로, 덩어리마다 떼어 내 닮음 변환으로 GPS 에 놓으면 MVS 조각으로 쓸 수 있다.
- 짝: 공유 점이 --min-shared (30) 개 이상이고 GPS 거리가 8 m 넘는 파노라마 짝. 짝 축척 = log10 (모델 거리 / GPS 거리).
  같은 자리에서 날짜만 다른 사진 짝 (8 m 안) 은 GPS 잡음이 거리보다 커서 뺀다.
- 국소 축척: 파노라마마다 제 짝 축척의 중앙값 (짝 2개 이상).
- 덩어리: 짝 축척이 양 끝 국소 축척과 모두 --thr (0.15, 약 1.4배) 안인 짝만 잇는다 (union-find).
- 판정: 덩어리마다 GPS (xy + 사전값 z = v5 땅 + 2.15 m) 에 3D 닮음을 맞춘다 (RANSAC 3점 300번, xy 잔차 5 m 안 → 그 점으로 다시 맞춤).
  xy 잔차 중앙 3 m 이하 · 90 % 6 m 이하면 받는다. 못 받은 덩어리는 --thr 의 1/3 로 한 번 더 나눠 본다.
- 붙이기: 덩어리에 못 든 파노라마가 어떤 받은 덩어리와 공유 점 50개 이상이고 그 덩어리 변환으로 GPS 3 m 안이면 그 덩어리에 넣는다.
- 빼기: 받은 덩어리 안에서도 그 덩어리 변환으로 GPS 와 10 m 넘게 어긋난 틀은 뺀다 (sfm_allp 에서 11곳, 하나는 226 m).
- 쓰기: 받은 덩어리마다 원래 모델에서 다른 틀을 등록 해제하고 (관측 2개 미만 점은 COLMAP 이 지운다) 닮음 변환으로 v5 좌표에 옮겨 <out>/sparse/<k> 에 쓴다.
  k 는 큰 덩어리부터 0, 1, …. 원래 SfM 의 작은 조각 중 GPS 차 중앙 3 m 이하 · 틀 5개 이상 · 수평 오차 중앙 5° 이하 · 항공 아닌 것은 그 뒤 번호로 그대로 복사한다.
  stats.json · rig.done · database.db.prior_z.npy 는 복사, images · resized 는 원래 폴더를 가리키는 링크다. 덩어리 표는 <out>/split.json.
사용: venv-mvs/bin/python -I tools/split_rigid.py <SfM 폴더> <조각 id> <out 폴더> [--thr 0.15] [--min-frames 10] [--min-shared 30]
그다음: SV_SFM=<out> bash tools/after_sfm_all.sh (조각마다 eval_sfm 맞춤 · 표)
"""
import json, os, shutil, sys
from collections import defaultdict
import numpy as np
import pycolmap


def arg(k, d):
    return type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d


sfm, mid, out = sys.argv[1:4]
THR, MINF, MINSH = arg('--thr', 0.15), arg('--min-frames', 10), arg('--min-shared', 30)
RES_MED, RES_P90, ATT_SH, ATT_RES, PRUNE, LEV = 3.0, 6.0, 50, 3.0, 10.0, 5.0
st = json.load(open(os.path.join(sfm, 'stats.json'))); sel = {s['pid']: s for s in st['sel']}
pz = np.load(os.path.join(sfm, 'database.db.prior_z.npy')); zmap = {s['pid']: float(z) for s, z in zip(st['sel'], pz)}
src_model = os.path.join(sfm, 'sparse', mid)
rec = pycolmap.Reconstruction(src_model)
img_pid, fr, frame_of = {}, defaultdict(dict), {}
for iid, im in rec.images.items():
    if not im.has_pose:
        continue
    f, pid = im.name.split('/')[0], im.name.split('/')[1][:-4]
    img_pid[iid] = pid; fr[pid][f] = im; frame_of[pid] = im.frame_id
pids = sorted(p for p in fr if 'front' in fr[p] and np.isfinite(zmap.get(p, np.nan)))
ix = {p: i for i, p in enumerate(pids)}; n = len(pids)
C = np.array([fr[p]['front'].projection_center() for p in pids])
P = np.array([[sel[p]['x'], sel[p]['y'], zmap[p]] for p in pids])
bun = np.array([sel[p].get('bundle', '') for p in pids])
cnt = defaultdict(int)
for p3 in rec.points3D.values():
    s = sorted({ix[img_pid[e.image_id]] for e in p3.track.elements if img_pid.get(e.image_id) in ix})
    for a in range(len(s)):
        for b in range(a + 1, len(s)):
            cnt[(s[a], s[b])] += 1
E_all = np.array(list(cnt.keys())); W_all = np.array([cnt[k] for k in cnt])
m = W_all >= MINSH; E, W = E_all[m], W_all[m]
dg = np.linalg.norm(P[E[:, 0], :2] - P[E[:, 1], :2], axis=1); dm = np.linalg.norm(C[E[:, 0]] - C[E[:, 1]], axis=1)
m = dg > 8; E, W, dg, dm = E[m], W[m], dg[m], dm[m]
lr = np.log10(np.maximum(dm, 1e-300) / dg)
inc = defaultdict(list)
for k, (a, b) in enumerate(E):
    inc[a].append(k); inc[b].append(k)
ls = np.array([np.median(lr[inc[i]]) if len(inc[i]) >= 2 else np.nan for i in range(n)])


def components(members, thr):
    mem = set(members); par = {i: i for i in members}

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for k, (a, b) in enumerate(E):
        if a in mem and b in mem and np.isfinite(ls[a]) and np.isfinite(ls[b]) and abs(lr[k] - ls[a]) < thr and abs(lr[k] - ls[b]) < thr:
            par[find(a)] = find(b)
    g = defaultdict(list)
    for i in members:
        g[find(i)].append(i)
    return sorted((np.array(v) for v in g.values()), key=len, reverse=True)


def sim3(X, Y):
    mx, my = X.mean(0), Y.mean(0); Xc, Yc = X - mx, Y - my
    U, S, Vt = np.linalg.svd(Yc.T @ Xc); d = np.sign(np.linalg.det(U @ Vt)); Dm = np.diag([1, 1, d])
    R = U @ Dm @ Vt; s = (S * np.diag(Dm)).sum() / (Xc ** 2).sum()
    return s, R, my - s * R @ mx


rng = np.random.default_rng(0)


def fit(g):
    X, Y = C[g], P[g]; best = None
    for _ in range(300):
        smp = rng.choice(len(g), 3, replace=False)
        s, R, t = sim3(X[smp], Y[smp])
        if not np.isfinite(s) or s <= 0:
            continue
        inl = np.linalg.norm(((s * (R @ X.T)).T + t - Y)[:, :2], axis=1) < 5
        if best is None or inl.sum() > best.sum():
            best = inl
    if best is None or best.sum() < 3:
        return None
    s, R, t = sim3(X[best], Y[best])
    r = np.linalg.norm(((s * (R @ X.T)).T + t - Y)[:, :2], axis=1)
    return {'s': s, 'R': R, 't': t, 'res': r}


acc, rej = [], []
for g in components(range(n), THR):
    if len(g) < MINF:
        continue
    f = fit(g)
    if f and np.median(f['res']) <= RES_MED and np.percentile(f['res'], 90) <= RES_P90:
        acc.append((g, f, THR)); continue
    rej.append(len(g))
    for g2 in components(g, THR / 3):
        if len(g2) < MINF:
            continue
        f2 = fit(g2)
        if f2 and np.median(f2['res']) <= RES_MED and np.percentile(f2['res'], 90) <= RES_P90:
            acc.append((g2, f2, THR / 3))
acc.sort(key=lambda a: -len(a[0]))
# 붙이기
owner = np.full(n, -1)
for k, (g, f, _) in enumerate(acc):
    owner[g] = k
att = defaultdict(int)
shared = defaultdict(lambda: defaultdict(int))
for (a, b), v in zip(E_all, W_all):
    if owner[a] >= 0 and owner[b] < 0:
        shared[b][owner[a]] += v
    elif owner[b] >= 0 and owner[a] < 0:
        shared[a][owner[b]] += v
groups = [list(g) for g, _, _ in acc]
for i, d in shared.items():
    k = max(d, key=d.get)
    if d[k] < ATT_SH:
        continue
    f = acc[k][1]
    r = np.linalg.norm((f['s'] * f['R'] @ C[i] + f['t'] - P[i])[:2])
    if r < ATT_RES:
        groups[k].append(i); att[k] += 1
# 쓰기
os.makedirs(os.path.join(out, 'sparse'), exist_ok=True)
for fn in ('stats.json', 'rig.done', 'database.db.prior_z.npy', 'set_prior_z.json'):
    if os.path.exists(os.path.join(sfm, fn)):
        shutil.copy2(os.path.join(sfm, fn), os.path.join(out, fn))
for dn in ('images', 'resized'):
    if os.path.exists(os.path.join(sfm, dn)) and not os.path.lexists(os.path.join(out, dn)):
        os.symlink(os.path.abspath(os.path.join(sfm, dn)), os.path.join(out, dn))
rows = []
for k, ((g0, f, thr), g) in enumerate(zip(acc, groups)):
    gi = np.array(g); res = np.linalg.norm(((f['s'] * (f['R'] @ C[gi].T)).T + f['t'] - P[gi])[:, :2], axis=1)
    pruned = int((res > PRUNE).sum()); g = [int(i) for i in gi[res <= PRUNE]]
    keep = {frame_of[pids[i]] for i in g}
    r = pycolmap.Reconstruction(src_model)
    for fid in list(r.reg_frame_ids()):
        if fid not in keep:
            r.deregister_frame(fid)
    r.transform(pycolmap.Sim3d(float(f['s']), pycolmap.Rotation3d(f['R']), f['t']))
    d = os.path.join(out, 'sparse', str(k)); os.makedirs(d, exist_ok=True); r.write(d)
    gi = np.array(g); res = np.linalg.norm(((f['s'] * (f['R'] @ C[gi].T)).T + f['t'] - P[gi])[:, :2], axis=1)
    rows.append({'model': str(k), 'from': f'{sfm}/sparse/{mid}', 'frames': len(g), 'attached': att[k], 'pruned_over_10m': pruned, 'thr': thr,
                 'bundles': {b: int((bun[gi] == b).sum()) for b in ('naver', 'naver-more', 'naver-hist')},
                 'scale_to_gps': float(f['s']), 'local_scale_log10_median': float(np.nanmedian(ls[g0])),
                 'gps_res_m': {'median': round(float(np.median(res)), 2), 'p90': round(float(np.percentile(res, 90)), 2), 'max': round(float(res.max()), 2)},
                 'gps_bbox_xy': [P[gi, :2].min(0).round(1).tolist(), P[gi, :2].max(0).round(1).tolist()],
                 'points3D': r.num_points3D(), 'reg_frames': r.num_reg_frames()})
    print(f"조각 {k}: 틀 {len(g)} (붙임 {att[k]}, 뺌 {pruned}) {rows[-1]['bundles']} 축척 {f['s']:.4g} GPS 잔차 {rows[-1]['gps_res_m']} 점 {r.num_points3D()}", flush=True)
# 원래 SfM 의 작은 조각
k = len(rows)
for e in sorted((json.load(open(os.path.join(sfm, fn))) for fn in os.listdir(sfm) if fn.startswith('eval_') and fn.endswith('.json')),
                key=lambda e: -e['frames_registered_front']):
    if e['model_id'] == mid:
        continue
    pz_ = [str(p) for p in np.load(os.path.join(sfm, f"aligned_{e['model_id']}.npz"))['pano_pids']]
    bb = {b: sum(sel[p].get('bundle') == b for p in pz_) for b in ('naver', 'naver-more', 'naver-hist', 'naver-air')}
    if e['frames_registered_front'] < 5 or e['gps_residual_m']['median'] > RES_MED or bb['naver-air'] > 0 or e['leveling_deg']['median'] > LEV:
        continue
    shutil.copytree(os.path.join(sfm, 'sparse', e['model_id']), os.path.join(out, 'sparse', str(k)), dirs_exist_ok=True)
    rows.append({'model': str(k), 'from': f"{sfm}/sparse/{e['model_id']}", 'frames': e['frames_registered_front'], 'bundles': bb,
                 'gps_res_m': {'median': e['gps_residual_m']['median']}, 'copied': True})
    print(f"조각 {k}: 원래 조각 {e['model_id']} 복사 (틀 {e['frames_registered_front']}, GPS 차 중앙 {e['gps_residual_m']['median']} m)", flush=True)
    k += 1
used = sum(r['frames'] for r in rows)
summ = {'sfm': sfm, 'model': mid, 'thr': THR, 'min_frames': MINF, 'min_shared': MINSH, 'accept': {'res_median_m': RES_MED, 'res_p90_m': RES_P90},
        'attach': {'min_shared': ATT_SH, 'max_res_m': ATT_RES}, 'panos_in_model': n, 'edges': int(len(E)),
        'rejected_groups': rej, 'frames_used': used, 'models': rows}
json.dump(summ, open(os.path.join(out, 'split.json'), 'w'), ensure_ascii=False, indent=1)
print(f'조각 {mid} 의 {n}곳 → 받은 덩어리 {len(acc)}개, 못 받은 덩어리 크기 {rej}; 쓴 틀 모두 {used}')
