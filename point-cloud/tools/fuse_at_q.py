"""덩어리 그래프 맞춤 (graph_sim3.npz) 은 그대로 두고, 깊이 신뢰도 분위만 바꿔 합친 점구름을 다시 뽑는다 (점 고르기 시험, 내부 전용).

사용: ~/apt-recon/venv/bin/python -I fuse_at_q.py <덩어리 폴더> <분위> <out.npz> [--max-depth 60] [--stride 3]
- 규칙은 vggt_graph.py 의 합친 점구름과 같다 (viewer_prep.py 와 같은 순서):
  파노라마마다 가장 가운데 덩어리 하나, 덩어리 안 깊이 신뢰도 (모든 뷰 · 모든 화소) 의 분위 이상, 카메라에서 --max-depth m 안, --stride 화소마다.
  그래서 분위 0.7 이면 그 폴더 fused_graph.npz 와 점 수가 같아야 한다 (확인용).
- 그래프 맞춤은 다시 하지 않는다. 바뀌는 것은 남기는 점뿐이다.
- 저장: P (float32), pano (번호), C · pids (fused_graph.npz 에서 그대로), n_pixels (본 화소 수), share (남은 비율), q.
"""
import os, sys, time
import numpy as np

d, q, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
MAXD = float(sys.argv[sys.argv.index('--max-depth') + 1]) if '--max-depth' in sys.argv else 60.0
ST = int(sys.argv[sys.argv.index('--stride') + 1]) if '--stride' in sys.argv else 3
t0 = time.time()
g = np.load(os.path.join(d, 'graph_sim3.npz')); s, R, T, kept = g['s'], g['R'], g['T'], [int(c) for c in g['ci']]
# 1. 파노라마마다 가장 가운데 덩어리 (자세만 읽는다)
cams, best = {}, {}
for i, ci in enumerate(kept):
    c = np.load(os.path.join(d, f'chunk_{ci:03d}.npz'))
    E = c['extrinsic'].astype(np.float64); Rk = E[:, :3, :3]; tk = E[:, :3, 3]
    Cc = -np.einsum('sji,sj->si', Rk, tk); pano = c['pano']
    ups = sorted(set(pano), key=list(pano).index)
    Cp = {p: Cc[pano == p].mean(0) for p in ups}
    cams[i] = (ci, c['intrinsic'].astype(np.float64), Rk, tk, pano, Cp)
    cen = np.mean([Cp[p] for p in ups], axis=0)
    for p in ups:
        dd = np.linalg.norm(Cp[p] - cen) * s[i]
        if p not in best or dd < best[p][1]:
            best[p] = (i, dd)
by_chunk = {}
for p, (i, _) in best.items():
    by_chunk.setdefault(i, []).append(p)
# 2. 덩어리마다 깊이 · 신뢰도를 한 번 읽어 그 덩어리에 맡긴 파노라마의 점을 뽑는다
fz = np.load(os.path.join(d, 'fused_graph.npz'))
pid_ix = {str(p): j for j, p in enumerate(fz['pids'])}
Ps, PN, npx = [], [], 0
for i in sorted(by_chunk):
    ci, K, Rk, tk, pano, Cp = cams[i]
    c = np.load(os.path.join(d, f'chunk_{ci:03d}.npz'))
    cf = c['conf'].astype(np.float32); thr = np.quantile(cf, q); dep = c['depth']; H = dep.shape[1]
    vv, uu = np.mgrid[0:H:ST, 0:H:ST]; uv0 = np.stack([uu.ravel(), vv.ravel()], 1)
    for p in sorted(by_chunk[i]):
        cw = s[i] * R[i] @ Cp[p] + T[i]
        for k in np.where(pano == p)[0]:
            npx += len(uv0)
            uv = uv0[cf[k][uv0[:, 1], uv0[:, 0]] >= thr]
            rays = (np.linalg.inv(K[k]) @ np.stack([uv[:, 0] + 0.5, uv[:, 1] + 0.5, np.ones(len(uv))])).T
            X = (rays * dep[k][uv[:, 1], uv[:, 0]][:, None].astype(np.float64) - tk[k]) @ Rk[k]
            Xw = s[i] * X @ R[i].T + T[i]
            ok = np.linalg.norm(Xw - cw, axis=1) < MAXD
            Ps.append(Xw[ok].astype(np.float32)); PN.append(np.full(ok.sum(), pid_ix.get(p, -1), np.int32))
P = np.concatenate(Ps)
np.savez_compressed(out, P=P, pano=np.concatenate(PN), C=fz['C'], pids=fz['pids'], n_pixels=npx, share=len(P) / npx, q=q)
print(f'{d} 분위 {q}: 점 {len(P):,} / 본 화소 {npx:,} = {len(P) / npx:.3f} · 파노라마 {len(best)} · {time.time() - t0:.0f}초', flush=True)
