"""화각 비교 실험 전: DA3 Nested 에 뷰 한 장을 넣을 때 이 GPU (12 GB) 가 받는 가장 큰 크기를 잰다 (내부 전용).
사용: PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True venv-ff/bin/python -I work/spot_lab/tools/probe_res.py <out.json> [크기,크기,...]
- 뷰: 5_zHRfaM17xovyoDA4qsuw, 방위 0° · 올려본각 0° · 화각 90°. 크기마다 두 번 돌려 두 번째 시간을 쓴다 (첫 번째는 준비 시간이 섞인다).
- 메모리가 모자라면 (OOM) 그 크기에서 멈춘다.
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import spotlib

OUT = sys.argv[1]
SIZES = [int(s) for s in (sys.argv[2] if len(sys.argv) > 2 else '1008,1512,1764,2016').split(',')]
PID = '5_zHRfaM17xovyoDA4qsuw'
import torch
faces = spotlib.load_faces(PID)
spotlib.comfy_wait()
m, load_s = spotlib.get_model()
print(f'DA3 올림 {load_s}초', flush=True)
res_all = []
for R in SIZES:
    img, _ = spotlib.render(faces, 0.0, 0.0, R, 90.0)
    rec = dict(res=R, fov=90.0, f_true=spotlib.focal(R, 90.0))
    try:
        times = []
        for rep in range(2):
            torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize()
            t0 = time.time()
            pr = m.inference([img], process_res=R, process_res_method='upper_bound_resize')
            torch.cuda.synchronize(); times.append(time.time() - t0)
            d = np.asarray(pr.depth); K = np.asarray(pr.intrinsics)
            del pr
        rec.update(ok=True, seconds=[round(t, 2) for t in times], gpu_peak_gib=round(torch.cuda.max_memory_allocated() / 2 ** 30, 2),
                   gpu_reserved_gib=round(torch.cuda.max_memory_reserved() / 2 ** 30, 2), depth_shape=list(d.shape), f_pred=round(float(K[0, 0, 0]), 1),
                   f_ratio=round(float(K[0, 0, 0]) / spotlib.focal(R, 90.0), 3), depth_median=round(float(np.median(d)), 2))
    except torch.cuda.OutOfMemoryError as e:
        rec.update(ok=False, error='OOM'); print(f'{R} px: 메모리 모자람', flush=True)
        res_all.append(rec); break
    print(json.dumps(rec, ensure_ascii=False), flush=True)
    res_all.append(rec)
    torch.cuda.empty_cache()
json.dump(dict(pano=PID, load_seconds=load_s, runs=res_all), open(OUT, 'w'), ensure_ascii=False, indent=1)
print('끝', flush=True)
