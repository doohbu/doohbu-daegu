"""MapAnything 시험 판 → 8793 뷰어 층 (내부 전용). 결과 파일은 읽기만 하고 work/viewer/ 에 새로 쓴다.

사용: ~/apt-recon/venv/bin/python -I mapany_viewer_prep.py <폴더:키> [<폴더:키> ...] [--max-all 2000000] [--no-labels]
- 점: 폴더의 fused_raw.npz 를 그대로 쓴다 (vggt_align 이 맞춘 점, v5 지역 좌표, 평가에 쓴 바로 그 점).
- 사진 색: fused_raw 에는 점 색이 없다. vggt_align 의 점 고르기를 덩어리 파일에서 다시 밟아 점마다 화소를 되짚는다.
  1. 덩어리 안 신뢰도 분위 (conf_q) 위 · 화소 간격 (stride) 칸의 후보를 뷰마다 화소 순서로 늘어놓는다.
  2. vggt_align 은 맞춘 뒤 파노라마 중심에서 max_depth 안의 점만 남긴다. 맞춤은 닮음 변환이므로 이 조건은
     덩어리 좌표의 거리 순서와 같다. 그래서 뷰마다 fused_raw 의 점 수만큼 가까운 후보를 남기면 같은 점이 된다.
  3. 점검: 덩어리마다 덩어리 좌표 → fused_raw 좌표 닮음 변환을 맞춰 잔차가 1 mm 안이어야 한다. 넘으면 멈춘다.
  색은 큐브맵에서 CPU 로 다시 그린 뷰 (views.render, 2배) 의 그 화소다. 시험 때 뷰는 GPU (4배) 로 그렸으므로
  색은 조금 다를 수 있다. 사진은 메모리에서만 쓰고, 파일에는 점 색만 남긴다.
- 결과 work/viewer/mapany_<키>.npz: P (float32) · C (uint8 사진 색) · chunk (int8) · off (덩어리 시작 자리, 점은 덩어리 순서) ·
  sub (전체 보기용 고른 표본 번호, --max-all 개).
- work/viewer/mapany_labels.npz: 덩어리 번호 자리 (덩어리 파노라마 GPS 의 평균, 높이는 첫 폴더의 맞춘 파노라마 중심 + 8 m).
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import views

ROOT = os.path.dirname(HERE); OUT = os.path.join(ROOT, 'work', 'viewer')
PANOS = os.path.expanduser('~/lightlab/runs/streetview/naver/panos')
FACES = ('front', 'right', 'back', 'left', 'top', 'bottom')
args = [x for x in sys.argv[1:] if ':' in x]
MAX_ALL = int(sys.argv[sys.argv.index('--max-all') + 1]) if '--max-all' in sys.argv else 2_000_000
NO_LABELS = '--no-labels' in sys.argv     # 2026-11-11: 판을 더할 때 앞서 만든 덩어리 번호 자리를 그대로 둔다
_img = {}


def view_img(pid, name, fov, res):
    """뷰 이름 'v045+00' = 파노라마 틀에서 yaw 45° · pitch 0°. mapany_chunks.render_views 의 CPU 길과 같다."""
    k = (pid, name)
    if k not in _img:
        F = views.load_faces(os.path.join(PANOS, pid), FACES)
        _img[k] = np.clip(views.render(F, float(name[1:4]), float(name[4:]), fov, res, ss=2)[0], 0, 255).round().astype(np.uint8)
    return _img[k]


def umeyama(A, B):
    """B ≈ s R A + t (최소제곱)."""
    ma, mb = A.mean(0), B.mean(0); A0, B0 = A - ma, B - mb
    U, S, Vt = np.linalg.svd(B0.T @ A0 / len(A))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ D @ Vt; s = np.trace(np.diag(S) @ D) / A0.var(0).sum()
    return s, R, mb - s * R @ ma


def prep(d, key):
    t0 = time.time()
    a = json.load(open(os.path.join(d, 'align_raw.json'))); prm = a['params']
    conf_q, stride = prm['conf_q'], prm['stride']
    fz = np.load(os.path.join(d, 'fused_raw.npz'))
    P, CH, FC = fz['P'], fz['chunk'], fz['face']
    C = np.zeros((len(P), 3), np.uint8); filled = np.zeros(len(P), bool)
    off, worst = [], []
    for rec in a['chunks']:
        ci = rec['chunk']
        ix = np.where(CH == ci)[0]
        if len(ix) == 0 or ix[-1] - ix[0] + 1 != len(ix) or np.any(np.diff(FC[ix]) < 0):
            raise SystemExit(f'{key} 덩어리 {ci}: fused_raw 의 점 순서가 덩어리 · 뷰 순서가 아니다')
        lo = int(ix[0]); off.append(lo)
        c = np.load(os.path.join(d, f'chunk_{ci:03d}.npz'))
        E = c['extrinsic'].astype(np.float64); Kk = c['intrinsic'].astype(np.float64)
        R, t = E[:, :3, :3], E[:, :3, 3]
        Cc = -np.einsum('sji,sj->si', R, t)
        pano, names = c['pano'], c['face']; H = c['depth'].shape[-1]; fov = float(c['fov_true'])
        vv, uu = np.mgrid[0:H:stride, 0:H:stride]; rows, cols = vv.ravel(), uu.ravel()
        u, v = cols + 0.5, rows + 0.5
        dep = c['depth'][:, ::stride, ::stride].reshape(len(E), -1).astype(np.float64)
        cf = c['conf'][:, ::stride, ::stride].reshape(len(E), -1).astype(np.float64)
        thr = np.quantile(cf, conf_q)
        pc_raw = {p: Cc[pano == p].mean(0) for p in set(pano)}
        n_view = np.bincount(FC[ix].astype(np.int64), minlength=len(E))
        Xs, pos = [], lo
        for k in range(len(E)):
            cand = np.where(cf[k] >= thr)[0]
            n = int(n_view[k])
            if n > len(cand):
                raise SystemExit(f'{key} 덩어리 {ci} 뷰 {k}: fused 점 {n} > 후보 {len(cand)}')
            rays = (np.linalg.inv(Kk[k]) @ np.stack([u[cand], v[cand], np.ones(len(cand))])).T
            Xw = (rays * dep[k][cand, None] - t[k]) @ R[k]
            r = np.linalg.norm(Xw - pc_raw[pano[k]], axis=1)
            keep = np.sort(np.argsort(r, kind='stable')[:n])
            Xs.append(Xw[keep])
            img = view_img(str(pano[k]), str(names[k]), fov, H)
            C[pos:pos + n] = img[rows[cand[keep]], cols[cand[keep]]]
            filled[pos:pos + n] = True; pos += n
        X = np.concatenate(Xs); Y = P[lo:pos].astype(np.float64)
        pick = np.random.default_rng(ci).choice(len(X), min(len(X), 50_000), replace=False)
        s, Rm, tm = umeyama(X[pick], Y[pick])
        res = np.linalg.norm(X @ (s * Rm).T + tm - Y, axis=1)
        worst.append(float(res.max()))
        if res.max() > 1e-3:
            raise SystemExit(f'{key} 덩어리 {ci}: 되짚은 화소의 닮음 변환 잔차 최대 {res.max():.4f} m (1 mm 넘음) — 화소가 어긋났다')
        if abs(s - rec['scale_m_per_unit']) > 1e-3 * max(1.0, s):
            raise SystemExit(f'{key} 덩어리 {ci}: 맞춘 축척 {s:.4f} 이 align_raw 의 {rec["scale_m_per_unit"]} 와 다르다')
    if not filled.all():
        raise SystemExit(f'{key}: 색이 없는 점 {int((~filled).sum())}개')
    off.append(len(P))
    n = len(P); sub = np.sort(np.random.default_rng(0).choice(n, min(n, MAX_ALL), replace=False)).astype(np.int32)
    out = os.path.join(OUT, f'mapany_{key}.npz')
    np.savez(out, P=P.astype(np.float32), C=C, chunk=CH.astype(np.int8), off=np.array(off, np.int64), sub=sub)
    print(f'{key}: 점 {n:,} · 덩어리 {len(off) - 1} · 잔차 최대 {max(worst) * 1000:.3f} mm · 뷰 {len(_img)}장 그림 · '
          f'{os.path.getsize(out) / 1e6:,.0f} MB · {time.time() - t0:.0f}초', flush=True)
    return fz


def labels(d0, fz0):
    meta = json.load(open(os.path.join(d0, 'chunks.json')))
    sel = {s['pid']: s for s in meta['sel']}
    zc = dict(zip([str(p) for p in fz0['pids']], fz0['C'][:, 2]))
    pos = [[float(np.mean([sel[p]['x'] for p in ch])), float(np.mean([sel[p]['y'] for p in ch])),
            float(np.mean([zc[p] for p in ch if p in zc])) + 8.0] for ch in meta['chunks']]
    np.savez(os.path.join(OUT, 'mapany_labels.npz'), name=np.array([f'덩어리 {i}' for i in range(len(pos))]), pos=np.array(pos, np.float32))
    print('덩어리 번호', len(pos), '곳', flush=True)


if __name__ == '__main__':
    first = None
    for x in args:
        d, key = x.rsplit(':', 1)
        fz = prep(d, key)
        if first is None:
            first = (d, fz)
    if not NO_LABELS:
        labels(*first)
