#!/usr/bin/env python3
"""3DGS 학습 (gsplat 1.5). prep_colmap.py 결과를 받아 학습하고, 학습에 안 쓴 뷰(이름순 매 --test-every 번째)로
PSNR / SSIM / LPIPS(VGG, 3DGS 공식 코드와 같은 [0,1] 입력)를 잰다. ckpt_<step>.pt 와 3DGS 표준 PLY 를 남긴다.

2026-11-11 사본 (sv-large-recon, 15절): ~/apt-recon/tools/train_gs.py 를 고치지 않고 복사해 --ignore-dir 를 더했다.
- --ignore-dir: 프레임 이름과 같은 줄기의 PNG (흰 = 무시) 가 있으면, 그 화소는 손실 (L1 · SSIM · alpha) 에서 뺀다.
  SAM 3 로 잡은 차 · 사람 (촬영 차 포함) 처럼 사진마다 다르거나 카메라와 함께 움직이는 것을 가우시안이 배우지 않게 한다.
- 평가에 무시 화소를 뺀 PSNR (psnr_m) 을 더한다. gs_common 은 ~/apt-recon/tools 의 것을 그대로 쓴다.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from gsplat.strategy import DefaultStrategy, MCMCStrategy
from PIL import Image
from scipy.spatial import cKDTree

import sys
sys.path.insert(0, "/home/doohbu/apt-recon/tools")
from gs_common import camera_centers, load_scene, render, split

C0 = 0.28209479177387814


def ssim_window(device, size=11, sigma=1.5):
    g = torch.exp(-((torch.arange(size, device=device).float() - size // 2) ** 2) / (2 * sigma ** 2))
    g = g / g.sum()
    return (g[:, None] @ g[None, :]).expand(3, 1, size, size).contiguous()


def ssim(x, y, w, m=None):
    """x, y: [1,3,H,W]. 3DGS 와 같은 11x11 가우시안 창. m: [H,W] 무게 (1 = 씀) 를 주면 그 화소만 평균."""
    p = w.shape[-1] // 2
    mx, my = F.conv2d(x, w, padding=p, groups=3), F.conv2d(y, w, padding=p, groups=3)
    sxx = F.conv2d(x * x, w, padding=p, groups=3) - mx * mx
    syy = F.conv2d(y * y, w, padding=p, groups=3) - my * my
    sxy = F.conv2d(x * y, w, padding=p, groups=3) - mx * my
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    smap = ((2 * mx * my + c1) * (2 * sxy + c2)) / ((mx * mx + my * my + c1) * (sxx + syy + c2))
    if m is None:
        return smap.mean()
    return (smap * m[None, None]).sum() / (3 * m.sum()).clamp(min=1.0)


def init_splats(xyz, rgb, sh_degree, init_opacity, init_scale, device):
    d, _ = cKDTree(xyz).query(xyz, k=4)
    dist = np.sqrt((d[:, 1:] ** 2).mean(1)).clip(1e-7)
    n = len(xyz)
    sh = torch.zeros(n, (sh_degree + 1) ** 2, 3)
    sh[:, 0] = (torch.from_numpy(rgb).float() / 255 - 0.5) / C0
    return torch.nn.ParameterDict({
        "means": torch.from_numpy(xyz).float(),
        "scales": torch.log(torch.from_numpy(dist * init_scale).float())[:, None].repeat(1, 3),
        "quats": torch.rand(n, 4),
        "opacities": torch.logit(torch.full((n,), init_opacity)),
        "sh0": sh[:, :1].clone(),
        "shN": sh[:, 1:].clone(),
    }).to(device)


def save_ply(splats, path):
    from plyfile import PlyData, PlyElement
    s = {k: v.detach().float().cpu() for k, v in splats.items()}
    n = s["means"].shape[0]
    arr = torch.cat([s["means"], torch.zeros(n, 3), s["sh0"].reshape(n, -1), s["shN"].transpose(1, 2).reshape(n, -1),
                     s["opacities"][:, None], s["scales"], F.normalize(s["quats"], dim=-1)], 1).numpy()
    names = (["x", "y", "z", "nx", "ny", "nz"] + [f"f_dc_{i}" for i in range(3)]
             + [f"f_rest_{i}" for i in range(s["shN"].shape[1] * 3)] + ["opacity"]
             + [f"scale_{i}" for i in range(3)] + [f"rot_{i}" for i in range(4)])
    rec = np.rec.fromarrays([arr[:, i] for i in range(arr.shape[1])], names=names)
    PlyData([PlyElement.describe(rec, "vertex")]).write(str(path))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("prep", help="prep_colmap.py 결과 폴더")
    ap.add_argument("out")
    ap.add_argument("--steps", type=int, default=30000)
    ap.add_argument("--eval-at", default="7000", help="평가·체크포인트 step (쉼표, 마지막 step 은 항상 포함)")
    ap.add_argument("--test-every", type=int, default=8, help="평가용 뷰 간격 (0=평가 없이 전부 학습)")
    ap.add_argument("--sh-degree", type=int, default=3)
    ap.add_argument("--strategy", choices=["default", "mcmc"], default="default")
    ap.add_argument("--cap-max", type=int, default=1_000_000, help="mcmc 일 때 가우시안 최대 개수")
    ap.add_argument("--app-affine", action="store_true", help="사진마다 색 affine(3x4)을 같이 학습 (노출·화이트밸런스가 제각각인 사진)")
    ap.add_argument("--alpha-mode", choices=["off", "black", "random"], default="off",
                    help="RGBA 사진(하늘 투명)일 때: black = 검은 배경에 합성 + alpha L1, random = 반복마다 무작위 배경색에 합성")
    ap.add_argument("--alpha-weight", type=float, default=0.25, help="black 일 때 alpha L1 가중치")
    ap.add_argument("--absgrad", action="store_true", help="AbsGS 식 densify (화면 기울기 절댓값; grow_grad2d 기본 0.0008)")
    ap.add_argument("--grow-grad2d", type=float, default=None, help="densify 기울기 문턱 (기본 0.0002, --absgrad 면 0.0008)")
    ap.add_argument("--refine-stop-frac", type=float, default=0.5, help="densify 를 멈출 step 비율 (기본 0.5, 최대 15000)")
    ap.add_argument("--depth-weight", type=float, default=0.0,
                    help="합성 장면 전용: 원본 렌더 옆 <이름>_depth.npy(Blender Z)와의 log 깊이 L1 가중치 (정답 alpha > 0.98 화소, 0 = 끔)")
    ap.add_argument("--mcmc-noise-lr", type=float, default=None,
                    help="mcmc 위치 잡음 세기 (기본: gsplat 의 5e5 ÷ 카메라 거리 중앙값² — 장면 길이를 1 로 맞추는 gsplat 과 같은 세기)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--ignore-dir", default="", help="프레임 이름 줄기 + .png (흰 = 손실에서 뺄 화소) 가 든 폴더")
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    dev = "cuda"
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    meta, frames, Ks, w2c, images = load_scene(a.prep, dev)
    train, test = split(len(frames), a.test_every)
    if all("split" in f for f in frames):   # prep_blender.py 처럼 프레임마다 정해 둔 경우
        train = [i for i, f in enumerate(frames) if f["split"] == "train"]
        test = [i for i, f in enumerate(frames) if f["split"] == "test"]
    use_alpha = a.alpha_mode != "off" and images[0].shape[-1] == 4
    keepw = {}   # 프레임마다 쓰는 화소 무게 [H,W] (1 = 씀, 0 = 무시)
    if a.ignore_dir:
        for i, f in enumerate(frames):
            mp = Path(a.ignore_dir) / (Path(f["name"]).stem + ".png")
            if mp.exists():
                m = np.asarray(Image.open(mp).convert("L").resize((f["width"], f["height"]), Image.NEAREST)) > 127
                keepw[i] = torch.from_numpy(~m).to(dev).float()
        print(f"무시 가림판: {len(keepw)}/{len(frames)} 프레임, 무시 화소 평균 {np.mean([1 - float(v.mean()) for v in keepw.values()]) * 100 if keepw else 0:.1f} %", flush=True)

    def target(i, bg=None):
        """정답 [H,W,3]: alpha 를 쓰면 배경(없으면 검정)에 합성. 두 번째 값은 정답 alpha (없으면 None)."""
        g = images[i].to(dev, non_blocking=True).float() / 255
        if not use_alpha:
            return g[..., :3], None
        ga = g[..., 3:]
        return g[..., :3] * ga + (0 if bg is None else (1 - ga) * bg), ga

    logd, nd = {}, {}   # 학습 뷰의 log 깊이 (카메라 평면 거리, 안 쓰는 화소는 -100)와 쓰는 화소 수
    if a.depth_weight > 0:
        for i in train:
            src = Path(frames[i]["src"])
            d = torch.from_numpy(np.load(src.with_name(src.stem + "_depth.npy"))).to(dev)
            if meta.get("depth") == "ray":   # 광선 길이 → 카메라 평면 거리
                K = Ks[i]
                v, u = torch.meshgrid(torch.arange(d.shape[0], device=dev) + 0.5, torch.arange(d.shape[1], device=dev) + 0.5,
                                      indexing="ij")
                d = d / torch.sqrt(((u - K[0, 2]) / K[0, 0]) ** 2 + ((v - K[1, 2]) / K[1, 1]) ** 2 + 1)
            ok = (d > 0) & (d < 1e4)
            if use_alpha:
                ok &= images[i][..., 3].to(dev) > 250
            logd[i] = torch.where(ok, d.clamp(min=1e-3).log(), -100.0)
            nd[i] = max(float(ok.sum()), 1.0)
    centers = camera_centers(w2c)
    scene_scale = float((centers - centers.mean(0)).norm(dim=1).max()) * 1.1
    cam_med = float((centers - centers.mean(0)).norm(dim=1).median())   # gsplat 이 장면 길이를 1 로 맞출 때 쓰는 길이
    pts = np.load(Path(a.prep) / "points.npz")
    mcmc = a.strategy == "mcmc"
    splats = init_splats(pts["xyz"], pts["rgb"], a.sh_degree, 0.5 if mcmc else 0.1, 0.1 if mcmc else 1.0, dev)
    lrs = dict(means=1.6e-4 * scene_scale, scales=5e-3, quats=1e-3, opacities=5e-2, sh0=2.5e-3, shN=2.5e-3 / 20)
    opts = {k: torch.optim.Adam([{"params": splats[k], "lr": lr, "name": k}], eps=1e-15) for k, lr in lrs.items()}
    sched = torch.optim.lr_scheduler.ExponentialLR(opts["means"], gamma=0.01 ** (1.0 / a.steps))
    if mcmc:
        # gsplat 의 위치 잡음은 공분산 × means lr × noise_lr 라 미터 장면에서는 길이³ 로 커진다 → 길이² 로 나눠 같은 세기로
        noise_lr = a.mcmc_noise_lr or 5e5 / cam_med ** 2
        strategy = MCMCStrategy(cap_max=a.cap_max, noise_lr=noise_lr, refine_stop_iter=min(25000, int(a.steps * 0.83)))
        state = strategy.initialize_state()
    else:
        strategy = DefaultStrategy(refine_stop_iter=min(15000, int(a.steps * a.refine_stop_frac)), absgrad=a.absgrad,
                                   grow_grad2d=a.grow_grad2d or (0.0008 if a.absgrad else 0.0002))
        state = strategy.initialize_state(scene_scale=scene_scale)
    strategy.check_sanity(splats, opts)
    eye34 = torch.eye(3, 4, device=dev)
    app = torch.nn.Parameter(eye34.repeat(len(frames), 1, 1)) if a.app_affine else None
    opt_app = torch.optim.Adam([app], lr=1e-3) if a.app_affine else None

    from torchmetrics.functional.image import peak_signal_noise_ratio, structural_similarity_index_measure
    from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity
    lpips = LearnedPerceptualImagePatchSimilarity(net_type="vgg", normalize=False)  # 평가 때만 GPU 로

    eval_at = sorted({int(s) for s in a.eval_at.split(",") if s.strip()} | {a.steps})
    res = dict(prep=str(Path(a.prep).resolve()), n_images=len(frames), n_train=len(train), n_test=len(test),
               size=[frames[0]["width"], frames[0]["height"]], steps=a.steps, strategy=a.strategy,
               alpha_mode=a.alpha_mode if use_alpha else "off",
               scene_scale=scene_scale, n_init=int(len(pts["xyz"])), evals=[])
    if logd:
        res["depth_weight"] = a.depth_weight
    if mcmc:
        res.update(cap_max=a.cap_max, mcmc_noise_lr=noise_lr, cam_median_dist=cam_med)
    win = ssim_window(dev)
    log = open(out / "train_log.jsonl", "w")
    peak_alloc = peak_res = 0.0
    t_eval = 0.0
    torch.cuda.reset_peak_memory_stats()

    @torch.no_grad()
    def evaluate(step):
        lp = lpips.to(dev)
        vals = []
        for k, i in enumerate(test):
            W, H = frames[i]["width"], frames[i]["height"]
            pred = render(splats, w2c[i], Ks[i], W, H, min(step // 1000, a.sh_degree))[0][0].clamp(0, 1)
            gt = target(i)[0]   # alpha 를 쓰면 둘 다 검은 배경 (가우시안 렌더는 배경 없이 미리 곱한 색)
            p, g = pred.permute(2, 0, 1)[None], gt.permute(2, 0, 1)[None]
            # 색 보정 PSNR: 평가 사진에 3x4 색 affine 을 최소제곱으로 맞춘 뒤 (노출 차이를 빼고 본 형태 오차)
            X = torch.cat([pred.reshape(-1, 3), pred.new_ones(pred.shape[0] * pred.shape[1], 1)], 1)
            Acc = torch.linalg.lstsq(X, gt.reshape(-1, 3)).solution
            pcc = (X @ Acc).clamp(0, 1).reshape(pred.shape).permute(2, 0, 1)[None]
            kw = keepw.get(i)
            if kw is None:
                pm = peak_signal_noise_ratio(p, g, data_range=1.0).item()
            else:
                mse = (((p - g) ** 2).sum(1)[0] * kw).sum() / (3 * kw.sum()).clamp(min=1.0)
                pm = float(-10 * torch.log10(mse.clamp(min=1e-10)))
            vals.append([peak_signal_noise_ratio(p, g, data_range=1.0).item(),
                         structural_similarity_index_measure(p, g, data_range=1.0).item(), lp(p, g).item(),
                         peak_signal_noise_ratio(pcc, g, data_range=1.0).item(), pm])
            if k < 3:
                side = (torch.cat([g, p], 3)[0].permute(1, 2, 0) * 255).byte().cpu().numpy()
                Image.fromarray(side).save(out / f"eval{step}_{k}_gt-vs-render.jpg", quality=90)
        lpips.cpu()
        torch.cuda.empty_cache()
        return np.mean(vals, 0).tolist() if vals else [None] * 5

    perm, pi = [], 0
    t0 = t_win = time.time()
    step = 0
    try:
        for step in range(a.steps):
            if pi >= len(perm):
                perm, pi = np.random.permutation(train), 0
            i = int(perm[pi])
            pi += 1
            W, H = frames[i]["width"], frames[i]["height"]
            bg = torch.rand(3, device=dev) if use_alpha and a.alpha_mode == "random" else None
            gt, ga = target(i, bg)
            img, alpha, info = render(splats, w2c[i], Ks[i], W, H, min(step // 1000, a.sh_degree), absgrad=a.absgrad,
                                      mode="RGB+ED" if logd else "RGB")
            ed, img = (img[0, ..., 3] if logd else None), img[..., :3]   # ED = 불투명도로 나눈 기대 깊이 (카메라 평면)
            strategy.step_pre_backward(splats, opts, state, step, info)
            pred = img[0] if bg is None else img[0] + (1 - alpha[0]) * bg
            if app is not None:
                pred = pred @ app[i, :, :3].T + app[i, :, 3]
            kw = keepw.get(i)
            if kw is None:
                loss = 0.8 * (pred - gt).abs().mean() + 0.2 * (
                    1 - ssim(pred.permute(2, 0, 1)[None], gt.permute(2, 0, 1)[None], win))
            else:
                loss = 0.8 * ((pred - gt).abs().sum(-1) * kw).sum() / (3 * kw.sum()).clamp(min=1.0) + 0.2 * (
                    1 - ssim(pred.permute(2, 0, 1)[None], gt.permute(2, 0, 1)[None], win, kw))
            if ga is not None and a.alpha_mode == "black":
                loss = loss + a.alpha_weight * ((alpha[0] - ga).abs()[..., 0] * (kw if kw is not None else 1.0)).mean()
            if i in logd:   # nan 없이 고른다 (안 쓰는 화소에 nan 기울기가 새지 않게)
                gl = logd[i]
                dl = torch.where(gl > -50, ed.clamp(min=1e-2).log() - gl, 0.0).abs().sum() / nd[i]
                loss = loss + a.depth_weight * dl
            if mcmc:   # 크기 규제는 길이 단위라 gsplat(길이 1) 과 같게 cam_med 로 나눈다
                loss = loss + 0.01 * torch.sigmoid(splats["opacities"]).mean() + 0.01 * torch.exp(splats["scales"]).mean() / cam_med
            if app is not None:
                loss = loss + 1e-3 * ((app[i] - eye34) ** 2).sum()
            loss.backward()
            for o in list(opts.values()) + ([opt_app] if opt_app else []):
                o.step()
                o.zero_grad(set_to_none=True)
            sched.step()
            if mcmc:
                strategy.step_post_backward(splats, opts, state, step, info, lr=sched.get_last_lr()[0])
            else:
                strategy.step_post_backward(splats, opts, state, step, info, packed=False)

            s1 = step + 1
            if s1 % 500 == 0 or s1 in eval_at:
                torch.cuda.synchronize()
                now = time.time()
                peak_alloc = max(peak_alloc, torch.cuda.max_memory_allocated() / 2**30)
                peak_res = max(peak_res, torch.cuda.max_memory_reserved() / 2**30)
                rec = dict(step=s1, loss=round(loss.item(), 4), n=int(splats["means"].shape[0]),
                           it_s=round(500 / max(now - t_win, 1e-6), 2), train_s=round(now - t0 - t_eval, 1),
                           peak_alloc_gb=round(peak_alloc, 2), peak_reserved_gb=round(peak_res, 2))
                if logd:
                    rec["depth_l1"] = round(dl.item(), 4)
                log.write(json.dumps(rec) + "\n")
                log.flush()
                print(json.dumps(rec), flush=True)
                t_win = now
            if s1 in eval_at:
                te = time.time()
                psnr, ss, lp, pcc, pm = evaluate(s1)
                torch.save({"splats": {k: v.detach() for k, v in splats.items()}, "step": s1,
                            "sh_degree": a.sh_degree, "scene_scale": scene_scale,
                            "app": app.detach() if app is not None else None}, out / f"ckpt_{s1}.pt")
                e = dict(step=s1, psnr=psnr, ssim=ss, lpips=lp, psnr_cc=pcc, psnr_masked=pm, n=int(splats["means"].shape[0]),
                         train_s=round(te - t0 - t_eval, 1), eval_s=round(time.time() - te, 1))
                res["evals"].append(e)
                print("[eval]", json.dumps(e), flush=True)
                t_eval += time.time() - te
                torch.cuda.reset_peak_memory_stats()
                t_win = time.time()
    except torch.cuda.OutOfMemoryError as ex:
        res["oom"] = dict(step=step, n=int(splats["means"].shape[0]), msg=str(ex)[:300])
        print("[OOM]", res["oom"], flush=True)

    res.update(train_s=round(time.time() - t0 - t_eval, 1), n_final=int(splats["means"].shape[0]),
               peak_alloc_gb=round(max(peak_alloc, torch.cuda.max_memory_allocated() / 2**30), 2),
               peak_reserved_gb=round(max(peak_res, torch.cuda.max_memory_reserved() / 2**30), 2))
    if "oom" not in res:
        save_ply(splats, out / "splat.ply")
    (out / "results.json").write_text(json.dumps(res, indent=1))
    print("[done]", json.dumps({k: v for k, v in res.items() if k != "evals"}), flush=True)
    raise SystemExit(3 if "oom" in res else 0)


if __name__ == "__main__":
    main()
