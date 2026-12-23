"""네이버 거리뷰 → 새 피드포워드 모델 (VGGT-Ω · Depth Anything 3) 덩어리 추론 (내부 전용).

덩어리 · 뷰 · 저장 형식은 mapany_chunks.py · vggt_chunks.py 와 같다. 그래서 vggt_align.py · mapany_eval.py 가 그대로 읽는다.
덩어리 고르기 · 뷰 그리기 · ComfyUI 확인은 mapany_chunks.py 의 함수를 그대로 쓴다 (같은 덩어리가 나온다).

사용: venv-ff/bin/python -I ffm_chunks.py --model {vggt-omega,da3} --weights <파일 또는 폴더> --panos <panos> --index <index.csv>
        --out <폴더> --ids a,b,... --views 0:0,45:0,... [--k 4] [--seed-spacing 15] [--res 모델 기본] [--fov 90] [--only N] [--random-init]
- 사진만 넣는다 (사전값 없음).
- 뷰는 큐브맵에서 모델의 기본 해상도로 다시 그린다 (VGGT-Ω 512 = 16 × 32 조각, DA3 504 = 14 × 36 조각).
  모델 앞에서 크기를 다시 바꾸지 않으므로 출력 화소 = 뷰 화소다. 다르면 멈춘다.
- VGGT-Ω: VGGTOmega 기본 설정 (bf16 자동 혼합 정밀도와 영상 정규화는 모델 안에서 한다), 입력은 [0, 1].
  encoding_to_camera → extrinsic (cam_from_world, OpenCV) · intrinsic. depth · depth_conf 를 그대로 쓴다.
- DA3: DepthAnything3.from_pretrained(<가중치 폴더>).inference(사진 목록, process_res=res) 의 기본값 (카메라 머리 자세, 기준 뷰 saddle_balanced).
  --ray-pose 는 광선 머리에서 자세를 구한다 (README: "generally slightly slower, but more accurate", 기본값은 속도 때문에 끔).
  extrinsics 는 OpenCV w2c 다. Nested 판은 하늘 가림을 내므로 하늘 화소는 conf -1 로 둔다 (vggt_align 의 분위 거르기에서 빠지게).
  DA3 Giant 는 48장 덩어리에서 12 GB 를 넘는다 (2026-11-11 잼: 24장 최대 10.9 GiB, 48장은 백본에서 메모리 부족).
  그래서 ViT 블록 가중치를 CPU 고정 메모리에 두고, 블록을 쓸 때만 GPU 로 옮긴다 (offload_vit_blocks).
  계산은 같다: 24장에서 원본과 자세 · 내부값 · 신뢰도가 같고, 깊이는 화소 최대 0.0023 (중앙 깊이 0.67) 차다. 48장은 최대 9.7 GiB 다.
  그래서 DA3 의 최대 GPU 는 다른 모델과 바로 견주지 않는다.
- --random-init: 가중치 없이 무작위 값으로 돌린다 (VGGT-Ω 승인 전 형식 · 메모리 연기 시험용). 결과는 평가에 쓰지 않는다.
- 저장 <out>/chunk_XXX.npz: names, pano, face, extrinsic (S,3,4), intrinsic (S,3,3, res 화소), depth (S,res,res) float16,
  conf float16, seconds, peak_gib, R_view, fov_true, prior, model, mode (+ DA3: is_metric · scale_factor · sky_share).
- 사진은 메모리에만 두고, 결과에는 깊이 · 자세만 남긴다.
- GPU: 덩어리마다 ComfyUI 큐 (127.0.0.1:8189) 가 비었는지 본다. 차 있으면 기다린다 (큐에는 넣지 않는다).
  GPU 메모리가 모자라면 1분씩 기다려 10번까지 다시 한다 (다른 작업이 GPU 를 잠깐 쓸 수 있다).
"""
import argparse, gc, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault('PYTORCH_CUDA_ALLOC_CONF', 'expandable_segments:True')
import numpy as np
import torch
import views
from mapany_chunks import select, make_chunks, render_views, comfy_busy

DEFAULT_RES = {'vggt-omega': 512, 'da3': 504}


def load_model(a, dev):
    if a.model == 'vggt-omega':
        from vggt_omega.models import VGGTOmega
        m = VGGTOmega()
        if not a.random_init:
            sd = torch.load(a.weights, map_location='cpu', weights_only=True)
            m.load_state_dict(sd, strict=True)
        return m.to(dev).eval()
    if a.random_init:
        raise SystemExit('--random-init 은 vggt-omega 에만 쓴다')
    from depth_anything_3.api import DepthAnything3
    m = DepthAnything3.from_pretrained(a.weights).to(dev).eval()
    m.requires_grad_(False)
    n = offload_vit_blocks(m)
    print(f'DA3: ViT 블록 {n}개의 가중치를 CPU 고정 메모리에 두고 쓸 때만 GPU 로 옮긴다 (남은 GPU 가중치 '
          f'{torch.cuda.memory_allocated() / 2 ** 30:.2f} GiB)', flush=True)
    return m


def offload_vit_blocks(model):
    """DA3 의 ViT 블록마다 가중치를 CPU 고정 메모리에 두고, 블록 forward 직전에 GPU 로 옮긴 뒤 끝나면 GPU 사본을 버린다. 계산은 같다."""
    from depth_anything_3.model.dinov2.vision_transformer import DinoVisionTransformer
    n = 0
    for vit in [mm for mm in model.modules() if isinstance(mm, DinoVisionTransformer)]:
        for blk in vit.blocks:
            cpu = {k: p.data.to('cpu').pin_memory() for k, p in blk.named_parameters()}
            for k, p in blk.named_parameters():
                p.data = cpu[k]

            def pre(mod, args, cpu=cpu):
                for k, p in mod.named_parameters():
                    p.data = cpu[k].to('cuda', non_blocking=True)

            def post(mod, args, out, cpu=cpu):
                for k, p in mod.named_parameters():
                    p.data = cpu[k]
            blk.register_forward_pre_hook(pre); blk.register_forward_hook(post)
            n += 1
    torch.cuda.empty_cache()
    return n


def infer_vggt_omega(model, V, dev):
    from vggt_omega.utils.pose_enc import encoding_to_camera
    S, H, W = V.shape[:3]
    x = torch.from_numpy(V).to(dev).permute(0, 3, 1, 2).float().div_(255.0)
    with torch.inference_mode():
        p = model(x)
        ext, intr = encoding_to_camera(p['pose_enc'], p['images'].shape[-2:])
        out = {'extrinsic': ext[0].float().cpu().numpy(), 'intrinsic': intr[0].float().cpu().numpy(),
               'depth': p['depth'].float().reshape(S, H, W).cpu().numpy(), 'conf': p['depth_conf'].float().reshape(S, H, W).cpu().numpy()}
    del p, x
    return out, {}


def _num(v, default):
    try:
        return float(v.item()) if hasattr(v, 'item') else float(v)
    except (TypeError, ValueError):
        return default


def infer_da3(model, V, res, ray_pose=False):
    pr = model.inference([v for v in V], process_res=res, process_res_method='upper_bound_resize', use_ray_pose=ray_pose)
    E = np.asarray(pr.extrinsics)[:, :3, :4]
    C = np.asarray(pr.conf) if pr.conf is not None else np.ones_like(pr.depth)
    sky = np.asarray(pr.sky) if pr.sky is not None else None
    if sky is not None:
        C = np.where(sky, -1.0, C)
    # 출력 처리기는 없는 값을 빈 addict Dict 로 돌려준다 (Giant 판의 is_metric 등). 숫자가 아니면 기본값으로 둔다.
    extra = {'is_metric': int(_num(pr.is_metric, 0)), 'scale_factor': _num(pr.scale_factor, float('nan')),
             'sky_share': float(sky.mean()) if sky is not None else 0.0}
    return {'extrinsic': E, 'intrinsic': np.asarray(pr.intrinsics), 'depth': np.asarray(pr.depth), 'conf': C}, extra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True, choices=sorted(DEFAULT_RES)); ap.add_argument('--weights', required=True)
    ap.add_argument('--panos', required=True); ap.add_argument('--index', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--ids', required=True)
    ap.add_argument('--views', required=True, help='방위:고개 (front 기준 °), 예 0:0,45:0,...')
    ap.add_argument('--k', type=int, default=4); ap.add_argument('--seed-spacing', type=float, default=15.0)
    ap.add_argument('--res', type=int, default=0); ap.add_argument('--fov', type=float, default=90.0)
    ap.add_argument('--only', type=int, default=-1); ap.add_argument('--random-init', action='store_true')
    ap.add_argument('--ray-pose', action='store_true', help='DA3: 광선 머리 자세')
    a = ap.parse_args()
    a.res = a.res or DEFAULT_RES[a.model]
    dev = 'cuda'
    vlist = [tuple(map(float, v.split(':'))) for v in a.views.split(',')]
    wname = 'random-init' if a.random_init else os.path.basename(os.path.normpath(a.weights))
    if a.ray_pose:
        if a.model != 'da3':
            ap.error('--ray-pose 는 da3 에만 쓴다')
        wname += '+raypose'
    os.makedirs(a.out, exist_ok=True)
    sel = select(a)
    chunks = make_chunks(sel, a.k, a.seed_spacing)
    json.dump({'sel': sel, 'faces': [], 'k': a.k, 'seed_spacing': a.seed_spacing, 'res': a.res, 'model': f'{a.model}:{wname}', 'prior': 'img',
               'views': a.views, 'chunks': [[sel[j]['pid'] for j in c] for c in chunks]},
              open(os.path.join(a.out, 'chunks.json'), 'w'), ensure_ascii=False, indent=1)
    print(f'{a.model} ({wname}) · 파노라마 {len(sel)}, 덩어리 {len(chunks)} (K={a.k}, 파노라마마다 {len(vlist)}장 → {a.k * len(vlist)} 장/덩어리), '
          f'뷰 {a.res}²', flush=True)
    model = load_model(a, dev)
    cache = {}
    t_all = time.time()
    for ci, c in enumerate(chunks):
        if a.only >= 0 and ci != a.only:
            continue
        outp = os.path.join(a.out, f'chunk_{ci:03d}.npz')
        if os.path.exists(outp):
            continue
        while comfy_busy():
            print('ComfyUI 큐가 차 있어 30초 기다림', flush=True); time.sleep(30)
        V, names, pids, fcs, Rv = [], [], [], [], []
        for j in c:
            pid = sel[j]['pid']
            if pid not in cache:
                cache[pid] = render_views(a.panos, pid, vlist, a.fov, a.res, dev)
            for (yw, pt), im in zip(vlist, cache[pid]):
                nm = f'v{int(yw):03d}{int(pt):+03d}'
                V.append(im); names.append(f'{nm}/{pid}'); pids.append(pid); fcs.append(nm); Rv.append(views.view_R(yw, pt))
        V = np.stack(V)
        torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize()
        waits, mode = 0, 'fp32-weights'
        while True:
            t0 = time.time()
            try:
                out, extra = infer_vggt_omega(model, V, dev) if a.model == 'vggt-omega' else infer_da3(model, V, a.res, a.ray_pose)
                break
            except torch.OutOfMemoryError:
                if waits >= 10:
                    raise
            gc.collect(); torch.cuda.empty_cache()          # except 밖에서 비운다 (예외 추적이 잡던 텐서를 놓은 뒤)
            waits += 1; mode = f'fp32-weights,wait{waits}'
            print(f'덩어리 {ci}: GPU 메모리 부족 → 1분 뒤 다시 ({waits}/10, 비어 있는 GPU {torch.cuda.mem_get_info()[0] / 2 ** 30:.2f} GiB)', flush=True)
            time.sleep(60)
        torch.cuda.synchronize()
        dt = time.time() - t0
        peak = torch.cuda.max_memory_allocated() / 2 ** 30
        if out['depth'].shape != (len(V), a.res, a.res):
            raise SystemExit(f"출력 깊이 크기 {out['depth'].shape} 가 ({len(V)}, {a.res}, {a.res}) 와 다르다 (모델 앞에서 크기가 바뀌었다)")
        np.savez_compressed(outp, names=np.array(names), pano=np.array(pids), face=np.array(fcs),
                            extrinsic=out['extrinsic'].astype(np.float32), intrinsic=out['intrinsic'].astype(np.float32),
                            depth=out['depth'].astype(np.float16), conf=out['conf'].astype(np.float16), seconds=dt, peak_gib=peak,
                            R_view=np.array(Rv), fov_true=a.fov, prior='img', model=f'{a.model}:{wname}', mode=mode, **extra)
        f_med = float(np.median(out['intrinsic'][:, 0, 0]))
        fov_pred = 2 * np.degrees(np.arctan(a.res / 2 / f_med))
        print(f'덩어리 {ci}/{len(chunks)}: {len(names)}장 {dt:.1f}초, 최대 GPU {peak:.2f} GiB, 예측 화각 중앙 {fov_pred:.1f}°, '
              f'깊이 중앙 {float(np.median(out["depth"])):.3g}' + (f', {extra}' if extra else '') + f', 누적 {time.time() - t_all:.0f}초', flush=True)
        del out, V
        torch.cuda.empty_cache()


if __name__ == '__main__':
    main()
