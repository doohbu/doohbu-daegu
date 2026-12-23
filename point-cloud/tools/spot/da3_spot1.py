"""spot_lab 사본 (tools/da3_spot.py 를 고치지 않고 복사, 2026-11-14): 한 장씩 (--chunk 1) 돌릴 때 묶음 안 뷰 짝이 없어 회전 점검이 빈 값으로 멈추던 것만 고쳤다. 경로는 runs/streetview-recon 기준이다.
원래 설명: 15절: 한 파노라마 자리에서 회전만 다른 뷰를 큐브맵에서 다시 그려 DA3 에 한꺼번에 넣는다 (내부 전용).
사용자 제안: "3D 회전이 임의로 가능하니깐 DA3로 뽑고 임의로 회전하고 또 DA3로 뽑으면 그대로 정합되는거 아니야?"
사용: venv-ff/bin/python -I tools/da3_spot.py <pano_id[,pano_id,…]> <out 폴더> [--weights weights/DA3NESTED-GIANT-LARGE-1.1] [--res 504] [--fov 90]
      [--views 0:0,45:0,…]   (방위:올려본각, 도)  |  [--step 5 --pitches 0,-40,40 --chunk 24]  |  [--rings 0:10,25:10,-25:10,…]
- pano_id 를 쉼표로 여럿 주면 (15-10절) 모델을 한 번만 올리고 차례로 돌린다. 결과는 <out>/<pano_id>/ 에 두고, da3.npz 가 이미 있으면 건너뛴다.
- --fov: 뷰 화각 (도, 기본 90). 1008 px 에 52.4° 면 초점 거리가 1024 px 로 사진 큐브 면 (2048 px, 90°) 과 같다 (15-8절, 사용자 "사진과 같은 해상도로 depth").
- --rings: '올려본각:방위 간격' 목록. 고리마다 방위 0° 부터 그 간격으로 뷰를 둔다 (올려본각 ±90 은 쓰지 않는다: 위 방향이 정해지지 않음).
- --step 을 주면 --pitches 의 고리마다 방위 0° 부터 --step 도 간격으로 뷰를 둔다 (사용자 "5도 간격으로 해봐": 72 × 3 = 216장).
- --chunk 를 주면 방위 순서로 그 장수씩 묶어 DA3 를 따로 돌린다 (DA3 는 48장 안팎이 12 GB 한계).
  묶음마다 깊이 축척이 따로 정해지므로, 축척은 da3_spot_rays.py 가 겹침으로 맞춘다. 41장 넘으면 뷰 그림은 저장하지 않는다.
- 파노라마 틀: 앞 (front 면) = +y, 오른쪽 = +x, 위 = +z (tools/cube.py 의 face_R(면, 0) 이 이 틀 → 면 카메라 회전이다).
- 뷰: 화각 --fov (기본 90°), res × res, 기본 18장 = 수평 8 (45° 간격) + 아래 40° 6 (60° 간격, 30° 에서 시작) + 위 40° 4 (90° 간격).
  모든 뷰의 중심이 같고 회전은 그린 대로 정확히 안다. 그래서 SfM 없이 한 틀에 놓인다.
- DA3 에는 사진만 넣는다. 자세를 넣으면 DA3 가 입력 자세에 Umeyama 로 맞추는데, 중심이 모두 같으면 축척이 0 으로 나뉜다.
  DA3 가 낸 자세는 점검에만 쓴다 (회전 차 · 이동 크기).
- 저장: <out>/views/v/<번호>.jpg (SAM 3 가림판용), <out>/da3.npz (yaw, pitch, R_view (틀 → 카메라), K, depth, conf, sky, 예측 자세 · 내부값).
- da3_info.json 의 seconds 는 추론 시간이다 (2026-11-12 부터; 그 전 판은 모델 올리는 시간을 포함했다). 올리는 시간은 load_seconds.
- GPU: ComfyUI 큐 (127.0.0.1:8189) 가 비었는지 먼저 본다. ViT 블록 가중치는 CPU 에 두고 쓸 때만 GPU 로 옮긴다 (ffm_chunks.py 와 같은 방법).
"""
import json, math, os, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
import numpy as np
from PIL import Image
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
PIDS, OUT = sys.argv[1].split(','), sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..', '..', '..')
WEIGHTS = arg('--weights', os.path.join(R0, 'weights', 'DA3NESTED-GIANT-LARGE-1.1')); RES = arg('--res', 504)
default = [(y, 0) for y in range(0, 360, 45)] + [(y, -40) for y in range(30, 360, 60)] + [(y, 40) for y in range(0, 360, 90)]
VIEWS = [tuple(float(x) for x in s.split(':')) for s in arg('--views', '').split(',')] if '--views' in sys.argv else default
STEP = arg('--step', 0.0); CHUNK = arg('--chunk', 0); FOV = arg('--fov', 90.0)
FPX = (RES / 2) / math.tan(math.radians(FOV / 2))
if STEP > 0:
    VIEWS = [(float(y), float(p)) for p in arg('--pitches', '0,-40,40').split(',') for y in np.arange(0.0, 360.0 - 1e-6, STEP)]
if '--rings' in sys.argv:
    VIEWS = [(float(y), float(r.split(':')[0])) for r in arg('--rings', '').split(',') for y in np.arange(0.0, 360.0 - 1e-6, float(r.split(':')[1]))]
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}


def view_R(yaw, pitch):
    """틀 → 카메라 회전 (행 = 카메라 x · y · z 축). 방위 yaw 는 앞에서 시계 방향, pitch 는 위가 +."""
    a, p = math.radians(yaw), math.radians(pitch)
    z = np.array([math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), math.sin(p)])
    up = np.array([0, 0, 1.0])
    y = -(up - (up @ z) * z); y /= np.linalg.norm(y)
    return np.stack([np.cross(y, z), y, z])


def sample(faces, dirs):
    """틀 방향 (N,3) → 큐브맵 색 (N,3)."""
    col = np.zeros((len(dirs), 3), np.float32); done = np.zeros(len(dirs), bool)
    for f in cube.FACES:
        d = dirs @ FR[f].T
        ok = ~done & (d[:, 2] > 1e-6)
        ok &= (np.abs(d[:, 0]) <= d[:, 2] * 1.0001) & (np.abs(d[:, 1]) <= d[:, 2] * 1.0001)
        if not ok.any():
            continue
        img = faces[f]; Hh, Ww = img.shape[:2]; fx = Ww / 2
        u = fx * d[ok, 0] / d[ok, 2] + Ww / 2 - 0.5; v = fx * d[ok, 1] / d[ok, 2] + Hh / 2 - 0.5
        x0 = np.clip(np.floor(u).astype(int), 0, Ww - 2); y0 = np.clip(np.floor(v).astype(int), 0, Hh - 2)
        ax = np.clip(u - x0, 0, 1)[:, None]; ay = np.clip(v - y0, 0, 1)[:, None]
        col[ok] = img[y0, x0] * (1 - ax) * (1 - ay) + img[y0, x0 + 1] * ax * (1 - ay) + img[y0 + 1, x0] * (1 - ax) * ay + img[y0 + 1, x0 + 1] * ax * ay
        done |= ok
    return col, done


K = np.array([[FPX, 0, RES / 2], [0, FPX, RES / 2], [0, 0, 1.0]])
jj, ii = np.meshgrid(np.arange(RES) + 0.5, np.arange(RES) + 0.5)
rays = np.stack([(jj - RES / 2) / FPX, (ii - RES / 2) / FPX, np.ones_like(jj)], -1).reshape(-1, 3)


def render(pid, out):
    faces = {f: np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pid, f + '.jpg')).convert('RGB'), np.float32) for f in cube.FACES}
    V, RV, names = [], [], []
    for k, (yaw, pitch) in enumerate(VIEWS):
        R = view_R(yaw, pitch)
        col, ok = sample(faces, rays @ R)            # 카메라 광선 → 틀 방향 = Rᵀ d (행 벡터로 d @ R)
        assert ok.all(), f'뷰 {k} 에 큐브맵 밖 화소'
        img = np.clip(col + 0.5, 0, 255).astype(np.uint8).reshape(RES, RES, 3)
        nm = f'{k:03d}_y{int(round(yaw)):03d}_p{int(pitch):+03d}'
        if len(VIEWS) <= 40:
            Image.fromarray(img).save(os.path.join(out, 'views', 'v', nm + '.jpg'), quality=95)
        V.append(img); RV.append(R); names.append(nm)
    V = np.stack(V); RV = np.stack(RV)
    print(f'뷰 {len(V)}장 ({RES} px, 화각 {FOV}°, 초점 {FPX:.1f} px) → {out}/views/v', flush=True)
    return V, RV, names


def comfy_wait():
    """GPU: ComfyUI 큐 확인 (넣지 않는다)."""
    while True:
        try:
            q = json.load(urllib.request.urlopen('http://127.0.0.1:8189/queue', timeout=3))
            busy = len(q.get('queue_running', [])) + len(q.get('queue_pending', []))
        except Exception:
            busy = 0
        if not busy:
            return
        print('ComfyUI 에 일이 있어 30초 기다림', flush=True); time.sleep(30)


MODEL = {}


def get_model():
    if 'm' in MODEL:
        return MODEL['m']
    import torch
    from depth_anything_3.api import DepthAnything3
    from depth_anything_3.model.dinov2.vision_transformer import DinoVisionTransformer
    t0 = time.time()
    m = DepthAnything3.from_pretrained(WEIGHTS).to('cuda').eval(); m.requires_grad_(False)
    for vit in [mm for mm in m.modules() if isinstance(mm, DinoVisionTransformer)]:
        for blk in vit.blocks:
            cpu = {k: p.data.to('cpu').pin_memory() for k, p in blk.named_parameters()}
            for k, p in blk.named_parameters():
                p.data = cpu[k]

            def pre(mod, args, cpu=cpu):
                for k, p in mod.named_parameters():
                    p.data = cpu[k].to('cuda', non_blocking=True)

            def post(mod, args, out_, cpu=cpu):
                for k, p in mod.named_parameters():
                    p.data = cpu[k]
            blk.register_forward_pre_hook(pre); blk.register_forward_hook(post)
    MODEL.update(m=m, load_seconds=round(time.time() - t0, 1))
    print(f'DA3 올림 {MODEL["load_seconds"]}초', flush=True)
    return m


def run(pid, out):
    os.makedirs(os.path.join(out, 'views', 'v'), exist_ok=True)
    V, RV, names = render(pid, out)
    comfy_wait()
    import torch
    m = get_model()
    torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    order = sorted(range(len(V)), key=lambda k: (VIEWS[k][0], VIEWS[k][1]))
    groups = [order[i:i + CHUNK] for i in range(0, len(order), CHUNK)] if CHUNK and len(V) > CHUNK else [list(range(len(V)))]
    depth = np.zeros((len(V), RES, RES), np.float32); conf = np.ones_like(depth); sky = np.zeros_like(depth, bool)
    E = np.zeros((len(V), 3, 4)); Ki = np.zeros((len(V), 3, 3)); CH = np.zeros(len(V), int); scales = []
    for gi, g in enumerate(groups):
        pr = m.inference([V[k] for k in g], process_res=RES, process_res_method='upper_bound_resize')
        d_ = np.asarray(pr.depth); assert d_.shape[1:] == (RES, RES), d_.shape
        depth[g] = d_; conf[g] = np.asarray(pr.conf) if pr.conf is not None else 1.0
        if getattr(pr, 'sky', None) is not None:
            sky[g] = np.asarray(pr.sky).astype(bool)
        E[g] = np.asarray(pr.extrinsics)[:, :3, :4]; Ki[g] = np.asarray(pr.intrinsics); CH[g] = gi
        sf = getattr(pr, 'scale_factor', None)
        scales.append(float(sf.item()) if hasattr(sf, 'item') else float('nan'))
        if gi % 10 == 0 or gi == len(groups) - 1:
            print(f'  묶음 {gi + 1}/{len(groups)}: {len(g)}장 · 방위 {VIEWS[g[0]][0]:.0f}–{VIEWS[g[-1]][0]:.0f}° · {time.time() - t0:.0f}초', flush=True)
        del pr; torch.cuda.empty_cache()     # 앞 묶음 결과가 GPU 에 남아 다음 묶음이 메모리 부족이 되지 않게 (1008 px 시험)
    dt = time.time() - t0
    # 점검: DA3 가 낸 상대 회전 ↔ 그린 회전, DA3 가 낸 카메라 중심의 퍼짐 (순수 회전이면 0)
    Rp = E[:, :, :3]; Cp = -np.einsum('nji,nj->ni', Rp, E[:, :, 3])
    err, spreads = [], []
    for g in groups:
        for a_, i in enumerate(g):
            for j in g[a_ + 1:]:
                A = Rp[j] @ Rp[i].T; B = RV[j] @ RV[i].T
                c = (np.trace(A.T @ B) - 1) / 2; err.append(math.degrees(math.acos(max(-1, min(1, c)))))
        spreads.append(float(np.linalg.norm(Cp[g] - Cp[g].mean(0), axis=1).max()))
    spread = float(max(spreads))
    med_depth = float(np.median(depth[~sky]))
    info = dict(pano=pid, views=len(V), res=RES, fov_deg=FOV, f_px=round(FPX, 2), weights=os.path.basename(WEIGHTS.rstrip('/')), seconds=round(dt, 1),
                load_seconds=MODEL['load_seconds'], gpu_peak_gib=round(torch.cuda.max_memory_allocated() / 2 ** 30, 2), chunks=len(groups), step=STEP,
                scale_factor_per_chunk=[round(x, 3) for x in scales], sky_share=round(float(sky.mean()), 3),
                pred_rel_rot_err_deg=dict(median=round(float(np.median(err)), 2), p90=round(float(np.percentile(err, 90)), 2), max=round(float(np.max(err)), 2)) if err else None,
                pred_center_spread=round(spread, 3), depth_median_nonsky=round(med_depth, 2),
                pred_center_spread_over_depth=round(spread / max(med_depth, 1e-6), 4))
    np.savez_compressed(os.path.join(out, 'da3.npz'), names=np.array(names), yaw=np.array([v[0] for v in VIEWS]), pitch=np.array([v[1] for v in VIEWS]),
                        R_view=RV, K=K, depth=depth.astype(np.float32), conf=conf.astype(np.float16), sky=sky, pred_extrinsic=E, pred_intrinsic=Ki,
                        chunk=CH, **({'views': V} if len(V) <= 40 else {}))
    json.dump(info, open(os.path.join(out, 'da3_info.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    if len(PIDS) == 1:
        run(PIDS[0], OUT)
    else:
        for n_, pid in enumerate(PIDS):
            o = os.path.join(OUT, pid)
            if os.path.exists(os.path.join(o, 'da3.npz')):
                print(f'[{n_ + 1}/{len(PIDS)}] {pid}: 이미 있음 → 건너뜀', flush=True)
                continue
            t_ = time.time(); run(pid, o)
            print(f'[{n_ + 1}/{len(PIDS)}] {pid}: {time.time() - t_:.0f}초 ({time.strftime("%H:%M:%S")})', flush=True)
