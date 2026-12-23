"""네이버 거리뷰 → MapAnything (Apache-2.0 가중치) 덩어리 추론. 덩어리 · 뷰 · 저장 형식은 vggt_chunks.py 와 같다 (vggt_align.py 가 그대로 읽는다).

사용: venv-mapany/bin/python -I mapany_chunks.py --panos <panos> --index <index.csv> --out <폴더> --ids a,b,...
        --views 0:0,45:0,... [--k 4] [--seed-spacing 15] [--res 518] [--fov 90]
        [--intr] [--pose --pano-z <pano_z.json>] [--no-metric] [--weights weights/map-anything-apache] [--cpu] [--only N]
- 사전값 (기본은 사진만):
  --intr       정확한 내부값 (f = res/2 / tan(fov/2), 가운데 주점). 뷰는 큐브맵에서 다시 그린 것이라 참값이다.
  --pose       카메라 자세 (OpenCV cam2world). 회전 = 네이버 '방향_deg' (front 방위) + 뷰 방위 · 고개, 파노라마는 수평 (index 의 pitch · roll 은 0).
               이동 = 위경도 → v5 지역 xy, z = pano_ground_z.py 의 값 (v5 땅 + 2.15 m).
               MapAnything 1.1.4 는 회전과 이동을 함께 받는다. 이동만 넣는 길은 없다 (model.py: 두 값이 같은 카메라 입력 마스크를 쓰고,
               이동을 첫 뷰의 회전으로 표현한다).
  --no-metric  is_metric_scale = False (사전값의 축척을 믿지 말라는 표시).
- 저장: <out>/chunk_XXX.npz — names, pano, face, extrinsic (S,3,4: MapAnything 출력 틀의 cam_from_world, OpenCV), intrinsic (S,3,3, res 화소),
  depth (S,res,res) float16, conf float16 (MapAnything 가림 밖 · 깊이 0 은 conf -1), seconds, peak_gib, R_view, fov_true,
  metric_scale (뷰마다), prior (문자열), --pose 면 pose_in (S,4,4 입력 cam2world, v5 지역 좌표) 과
  M_world (4,4: 출력 틀 → v5. 자세를 넣어도 출력은 첫 뷰의 카메라 틀에 나오기 때문).
- 사진은 메모리에만 두고, 결과에는 깊이 · 자세만 남긴다.
- GPU: 덩어리마다 ComfyUI 큐 (127.0.0.1:8189) 가 비었는지 본다. 차 있으면 기다린다 (큐에는 넣지 않는다). --cpu 는 연기 시험용.
"""
import argparse, csv, gc, json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# 2026-11-10 첫 GPU 실행: 48장 덩어리가 12 GB 카드에서 최대 10.2 GiB 를 쓰고, 마지막 덩어리가 0.5 GB 모자라 멈췄다. 조각 남김을 줄인다.
os.environ.setdefault('PYTORCH_CUDA_ALLOC_CONF', 'expandable_segments:True')
import numpy as np
import torch
import cube
import views


def comfy_busy():
    try:
        q = json.load(urllib.request.urlopen('http://127.0.0.1:8189/queue', timeout=3))
        return bool(q.get('queue_running') or q.get('queue_pending'))
    except Exception:
        return False


def select(a):
    """vggt_chunks.select 와 같다 (그 파일은 vggt 를 불러와서 여기서 import 하지 않는다)."""
    rows = [r for r in csv.DictReader(open(a.index, encoding='utf-8')) if r.get('폴더')]
    seen, sel = set(), []
    for r in rows:
        pid = r['pano_id']
        if pid in seen:
            continue
        x, y = cube.local_xy(float(r['경도']), float(r['위도'])); x, y = float(x), float(y)
        if a.ids and pid not in a.ids.split(','):
            continue
        if not all(os.path.exists(os.path.join(a.panos, pid, f + '.jpg')) for f in ('front', 'right', 'back', 'left', 'top', 'bottom')):
            continue
        seen.add(pid); sel.append({'pid': pid, 'x': x, 'y': y, 'heading': float(r['방향_deg']), 'date': r['촬영일시_네이버값'],
                                   'pitch': float(r['pitch_deg'] or 0), 'roll': float(r['roll_deg'] or 0)})
    return sel


def make_chunks(sel, k, spacing):
    """vggt_chunks.make_chunks 와 같다."""
    P = np.array([[s['x'], s['y']] for s in sel])
    seeds = [0]
    dmin = np.linalg.norm(P - P[0], axis=1)
    while dmin.max() > spacing:
        i = int(np.argmax(dmin)); seeds.append(i); dmin = np.minimum(dmin, np.linalg.norm(P - P[i], axis=1))
    chunks = []
    for i in seeds:
        d = np.linalg.norm(P - P[i], axis=1)
        chunks.append(sorted(np.argsort(d)[:k].tolist()))
    covered = set(j for c in chunks for j in c)
    for j in range(len(sel)):
        if j not in covered:
            d = np.linalg.norm(P - P[j], axis=1); chunks.append(sorted(np.argsort(d)[:k].tolist()))
    uniq = []
    for c in chunks:
        if c not in uniq:
            uniq.append(c)
    return uniq


def render_views(panos, pid, vlist, fov, res, dev):
    """그린 뷰 (V,res,res,3) uint8 numpy. GPU 면 views_gpu (4배 크게 → 평균), CPU 면 views.render (2배)."""
    F = views.load_faces(os.path.join(panos, pid), ('front', 'right', 'back', 'left', 'top', 'bottom'))
    if dev == 'cuda':
        import views_gpu
        Ft = views_gpu.faces_tensor(F, dev)
        V = (views_gpu.render_batch(Ft, vlist, fov, res) * 255).round().byte().permute(0, 2, 3, 1).cpu().numpy()
        del Ft
        return V
    return np.stack([np.clip(views.render(F, yw, pt, fov, res, ss=2)[0], 0, 255).round().astype(np.uint8) for yw, pt in vlist])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panos', required=True); ap.add_argument('--index', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--ids', required=True)
    ap.add_argument('--views', required=True, help='방위:고개 (front 기준 °), 예 0:0,45:0,...')
    ap.add_argument('--k', type=int, default=4); ap.add_argument('--seed-spacing', type=float, default=15.0)
    ap.add_argument('--res', type=int, default=518); ap.add_argument('--fov', type=float, default=90.0)
    ap.add_argument('--intr', action='store_true'); ap.add_argument('--pose', action='store_true'); ap.add_argument('--pano-z')
    ap.add_argument('--no-metric', action='store_true')
    ap.add_argument('--weights', default=os.path.join(HERE, '..', 'weights', 'map-anything-apache'))
    ap.add_argument('--cpu', action='store_true'); ap.add_argument('--only', type=int, default=-1)
    a = ap.parse_args()
    if a.pose and not a.pano_z:
        ap.error('--pose 에는 --pano-z 가 필요하다')
    from mapanything.models import MapAnything
    from mapanything.utils.image import preprocess_inputs
    dev = 'cpu' if a.cpu else 'cuda'
    vlist = [tuple(map(float, v.split(':'))) for v in a.views.split(',')]
    prior = '+'.join(['img'] + (['intr'] if a.intr else []) + (['pose'] if a.pose else []) + (['nometric'] if a.no_metric else []))
    os.makedirs(a.out, exist_ok=True)
    sel = select(a)
    chunks = make_chunks(sel, a.k, a.seed_spacing)
    json.dump({'sel': sel, 'faces': [], 'k': a.k, 'seed_spacing': a.seed_spacing, 'res': a.res, 'model': 'map-anything-apache', 'prior': prior,
               'views': a.views, 'chunks': [[sel[j]['pid'] for j in c] for c in chunks]},
              open(os.path.join(a.out, 'chunks.json'), 'w'), ensure_ascii=False, indent=1)
    print(f'파노라마 {len(sel)}, 덩어리 {len(chunks)} (K={a.k}, 파노라마마다 {len(vlist)}장 → {a.k * len(vlist)} 장/덩어리), 사전값 {prior}', flush=True)
    pz = json.load(open(a.pano_z))['panos'] if a.pose else {}
    f_px = (a.res / 2) / np.tan(np.radians(a.fov) / 2)
    K = np.array([[f_px, 0, a.res / 2], [0, f_px, a.res / 2], [0, 0, 1.0]], np.float32)
    model = MapAnything.from_pretrained(a.weights).to(dev).eval()
    cache = {}
    t_all = time.time()
    for ci, c in enumerate(chunks):
        if a.only >= 0 and ci != a.only:
            continue
        outp = os.path.join(a.out, f'chunk_{ci:03d}.npz')
        if os.path.exists(outp):
            continue
        while not a.cpu and comfy_busy():
            print('ComfyUI 큐가 차 있어 30초 기다림', flush=True); time.sleep(30)
        vin, names, pids, fcs, Rv, pose_in = [], [], [], [], [], []
        for j in c:
            s = sel[j]; pid = s['pid']
            if pid not in cache:
                cache[pid] = render_views(a.panos, pid, vlist, a.fov, a.res, dev)
            for (yw, pt), im in zip(vlist, cache[pid]):
                v = {'img': im}
                if a.intr:
                    v['intrinsics'] = torch.from_numpy(K)
                if a.pose:
                    z = pz[pid]['z']
                    if z is None:
                        raise SystemExit(f'{pid}: 땅 높이 없음')
                    Rwc = views.view_R(s['heading'] + yw, pt)          # 세계 (v5: 동 · 북 · 위) → 카메라
                    T = np.eye(4, dtype=np.float32); T[:3, :3] = Rwc.T; T[:3, 3] = (s['x'], s['y'], z)
                    v['camera_poses'] = torch.from_numpy(T); pose_in.append(T)
                if a.intr or a.pose:
                    v['is_metric_scale'] = torch.tensor([not a.no_metric])
                vin.append(v)
                nm = f'v{int(yw):03d}{int(pt):+03d}'
                names.append(f'{nm}/{pid}'); pids.append(pid); fcs.append(nm); Rv.append(views.view_R(yw, pt))
        proc = preprocess_inputs(vin)
        if dev == 'cuda':
            torch.cuda.empty_cache()      # 뷰 그리기 버퍼를 돌려준다
            torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize()
        t0 = time.time()
        # GPU 메모리가 모자라면: 조밀 머리 미니배치 1 로 다시 → 그래도 모자라면 1분씩 기다려 다시 (다른 작업이 GPU 를 잠깐 쓸 수 있다), 10번까지.
        # 가중치를 bf16 로 바꾸는 길은 쓰지 않는다: MapAnything 은 일부 층을 자동 혼합 정밀도 밖 (fp32) 에서 돌려 자료형이 어긋난다 (첫 GPU 실행에서 확인).
        mb, waits, mode = None, 0, 'fp32-weights'
        while True:
            oom = False
            try:
                with torch.no_grad():
                    pred = model.infer(proc, memory_efficient_inference=True, minibatch_size=mb,
                                       use_amp=not a.cpu, amp_dtype='bf16', apply_mask=True, mask_edges=True, apply_confidence_mask=False)
            except torch.OutOfMemoryError:
                if a.cpu or waits >= 10:
                    raise
                oom = True
            if not oom:
                break
            pred = None; gc.collect(); torch.cuda.empty_cache()     # except 밖에서 비운다 (예외 추적이 잡던 텐서를 놓은 뒤)
            if mb is None:
                mb, mode = 1, 'fp32-weights,minibatch1'
            else:
                waits += 1; mode = f'fp32-weights,minibatch1,wait{waits}'
                time.sleep(60)
            print(f'덩어리 {ci}: GPU 메모리 부족 → {mode} 로 다시 (비어 있는 GPU {torch.cuda.mem_get_info()[0] / 2 ** 30:.2f} GiB)', flush=True)
            t0 = time.time()
        if dev == 'cuda':
            torch.cuda.synchronize()
        dt = time.time() - t0
        peak = torch.cuda.max_memory_allocated() / 2 ** 30 if dev == 'cuda' else 0.0
        c2w = np.stack([p['camera_poses'][0].float().cpu().numpy() for p in pred]).astype(np.float64)
        w2c = np.linalg.inv(c2w)[:, :3, :4]
        intr = np.stack([p['intrinsics'][0].float().cpu().numpy() for p in pred])
        dep = np.stack([p['depth_z'][0, ..., 0].float().cpu().numpy() for p in pred])
        conf = np.stack([p['conf'][0].float().cpu().numpy() for p in pred])
        msk = np.stack([p['mask'][0, ..., 0].bool().cpu().numpy() for p in pred])
        conf = np.where(msk & (dep > 0), conf, -1.0)      # 가림 밖 · 깊이 0 은 -1 (vggt_align 의 분위 거르기에서 빠지게)
        msf = np.array([float(p['metric_scaling_factor'].reshape(-1)[0]) for p in pred])
        if dep.shape[-1] != a.res or dep.shape[-2] != a.res:
            raise SystemExit(f'출력 크기 {dep.shape[-2:]} 가 {a.res} 와 다르다 (preprocess 가 크기를 바꿨다)')
        extra = {}
        if a.pose:
            # 자세를 넣어도 출력은 첫 뷰의 카메라 틀에 나온다 (CPU 연기 시험에서 확인). 세계 (v5) 로 옮기는 행렬을 같이 남긴다.
            pin = np.stack(pose_in).astype(np.float64)
            extra = {'pose_in': pin.astype(np.float32), 'M_world': (pin[0] @ np.linalg.inv(c2w[0])).astype(np.float64)}
        np.savez_compressed(outp, names=np.array(names), pano=np.array(pids), face=np.array(fcs),
                            extrinsic=w2c.astype(np.float32), intrinsic=intr.astype(np.float32),
                            depth=dep.astype(np.float16), conf=conf.astype(np.float16), seconds=dt, peak_gib=peak,
                            R_view=np.array(Rv), fov_true=a.fov, metric_scale=msf, prior=prior, mode=mode, **extra)
        print(f'덩어리 {ci}/{len(chunks)}: {len(names)}장 {dt:.1f}초, 최대 GPU {peak:.2f} GiB, 축척 계수 {np.median(msf):.3g}, '
              f'누적 {time.time() - t_all:.0f}초', flush=True)
        del pred, proc, vin
        if dev == 'cuda':
            torch.cuda.empty_cache()


if __name__ == '__main__':
    main()
