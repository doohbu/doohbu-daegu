"""화각 비교 실험 (spot_lab 3절): 자기 네이버 메시가 있는 6곳에서, 같은 방향 12개를 화각마다 다시 그려 DA3 Nested 에 한 장씩 넣는다 (내부 전용).
사용자 "파노라마에서 복원한 사진의 화각을 바꾸어 가면서, DA3 결과의 품질을 비교", "해상도는 무조건 최고 해상도로".
사용: PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True venv-ff/bin/python -I -W ignore work/spot_lab/tools/fov_sweep.py <out 폴더> [--limit N] [--only 조건,…]
- 조건: 화각 45 · 60 · 75 · 90 · 105 · 120° 를 2016 px 로 그린다. 2016 px 는 이 GPU (12 GB) 가 뷰 한 장에 받는 가장 큰 크기다 (fov/probe, 최대 10.2 GiB).
  대조: 2016 px 가 사진보다 화소가 큰 (늘린) 좁은 화각은, 사진 화소 크기 (초점 1024 px 에 가장 가까운 14 의 배수) 로도 그린다: 45°@854 · 60°@1176 · 75°@1568 px.
- 방향 12개: 올려본각 0° 에 방위 0 · 60 · … · 300°, 올려본각 −40° 에 방위 30 · 90 · … · 330°. 15-10 의 10° 간격 108장에 모두 들어 있어, 그 4장 묶음 판을 대조로 잴 수 있다.
- 뷰마다 DA3 를 한 번 돌린다 (한 장씩). 돌리기 전 ComfyUI 큐를 보고, 돌린 뒤 GPU 캐시를 비운다. 메모리가 모자라면 60초 기다렸다 다시 한다 (6번까지).
- 그리기는 CPU 프로세스 4개가 앞서 해 둔다 (spotlib.render = tools/da3_spot.py 와 같은 계산).
- 나오는 것: <out>/<조건>/<pano>/<방향>.npz (depth float16 · conf float16 · sky packbits · K_true · K_pred · R_view),
  <out>/<조건>/<pano>/<방향>_view.jpg · _depth.jpg (보기용, 가로 1008 px 이하), <out>/log.jsonl (뷰마다 한 줄), 끝나면 <out>/sweep.done.
- 이미 있는 npz 는 건너뛴다 (멈췄다 이어 돌리기).
"""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import multiprocessing as mp
import numpy as np
from PIL import Image
import spotlib

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
OUT = sys.argv[1]; LIMIT = arg('--limit', 0); ONLY = arg('--only', ''); DONE = arg('--done', 'sweep.done')
# --conds 45:1008,60:1008,… 를 주면 아래 기본 조건 대신 그 조건을 그 순서로 돌린다 (4절 격자).
SPOTS = ['5_zHRfaM17xovyoDA4qsuw', 'q5rT7C_T0qpY1nyhiWLQpA', 'TtDz9GvalXchPlRtixbaaw', 'gJDgd5gdh-6TMaoqItirVQ', 'ZQIJzN62lVLIyWlRhCUpjw', '8Jv2_DeAbHRybQZS0u7j-g']
DIRS = [(float(y), 0.0) for y in range(0, 360, 60)] + [(float(y), -40.0) for y in range(30, 360, 60)]
CONDS = [(90, 2016, None), (60, 2016, None), (120, 2016, None), (45, 2016, None), (105, 2016, None), (75, 2016, None), (45, 854, None), (60, 1176, None), (75, 1568, None)]
# 5절: '67:1008x756' 처럼 주면 가로 1008 · 세로 756 px 직사각형 뷰다 (화각은 가로 화각).
if '--conds' in sys.argv:
    CONDS = []
    for s in arg('--conds', '').split(','):
        fv, sz = s.split(':'); w, h = (sz.split('x') + [None])[:2]
        CONDS.append((int(fv), int(w), int(h) if h else None))
cname = lambda fov, res, h=None: f'f{fov:03d}r{res}' + (f'x{h}' if h else '')
dname = lambda y, p: f'y{int(y):03d}_p{int(p):+03d}'
LIGHT = np.array([0xE6, 0xF1, 0xFB], np.float32); DARK = np.array([0x04, 0x2C, 0x53], np.float32)
_FACES = {}


def render_job(job):
    fov, res, h, pid, yaw, pitch = job
    if pid not in _FACES:
        _FACES[pid] = spotlib.load_faces(pid)
    img, R = spotlib.render(_FACES[pid], yaw, pitch, res, fov, h)
    return img, R


def depth_rgb(d, sky):
    t = (math.log(60.0) - np.log(np.clip(d, 1e-3, None))) / (math.log(60.0) - math.log(1.5))
    rgb = LIGHT * (1 - np.clip(t, 0, 1)[..., None]) + DARK * np.clip(t, 0, 1)[..., None]
    rgb[sky | ~np.isfinite(d) | (d <= 0)] = 255
    return np.clip(rgb + 0.5, 0, 255).astype(np.uint8)


def small(a):
    H, W = a.shape[:2]
    if W <= 1008:
        return a
    return np.asarray(Image.fromarray(a).resize((1008, round(1008 * H / W)), Image.LANCZOS))


def main():
    os.makedirs(OUT, exist_ok=True)
    conds = [c for c in CONDS if not ONLY or cname(*c) in ONLY.split(',')]
    jobs = []
    for fov, res, h in conds:
        for pid in SPOTS:
            for (y, p) in DIRS:
                o = os.path.join(OUT, cname(fov, res, h), pid, dname(y, p) + '.npz')
                if not os.path.exists(o):
                    jobs.append((fov, res, h, pid, y, p))
    if LIMIT:
        jobs = jobs[:LIMIT]
    print(f'할 뷰 {len(jobs)}개 (조건 {len(conds)} · 자리 {len(SPOTS)} · 방향 {len(DIRS)})', flush=True)
    pool = mp.get_context('fork').Pool(4)                # CUDA 를 올리기 전에 만든다
    import torch
    m, load_s = spotlib.get_model()
    print(f'DA3 올림 {load_s}초', flush=True)
    B = 8; batches = [jobs[i:i + B] for i in range(0, len(jobs), B)]
    t0 = time.time(); done = 0
    pending = pool.map_async(render_job, batches[0]) if batches else None
    logf = open(os.path.join(OUT, 'log.jsonl'), 'a')
    for bi in range(len(batches)):
        rendered = pending.get()
        if bi + 1 < len(batches):
            pending = pool.map_async(render_job, batches[bi + 1])
        for (fov, res, h, pid, y, p), (img, R) in zip(batches[bi], rendered):
            H = h or res
            for attempt in range(6):
                spotlib.comfy_wait()
                try:
                    torch.cuda.reset_peak_memory_stats(); ts = time.time()
                    pr = m.inference([img], process_res=res, process_res_method='upper_bound_resize')
                    torch.cuda.synchronize(); dt = time.time() - ts
                    d = np.asarray(pr.depth)[0].astype(np.float32); Kp = np.asarray(pr.intrinsics)[0]
                    sky = np.asarray(pr.sky)[0].astype(bool) if getattr(pr, 'sky', None) is not None else np.zeros(d.shape, bool)
                    conf = np.asarray(pr.conf)[0] if getattr(pr, 'conf', None) is not None else np.ones(d.shape, np.float32)
                    peak = torch.cuda.max_memory_allocated() / 2 ** 30
                    del pr; torch.cuda.empty_cache()
                    break
                except torch.cuda.OutOfMemoryError:
                    pr = None; torch.cuda.empty_cache()
                    print(f'  메모리 모자람 ({cname(fov, res, h)} {pid[:8]} {dname(y, p)}) → 60초 뒤 다시 ({attempt + 1}/6)', flush=True); time.sleep(60)
            else:
                raise RuntimeError('메모리 모자람 6번')
            assert d.shape == (H, res), d.shape
            od = os.path.join(OUT, cname(fov, res, h), pid); os.makedirs(od, exist_ok=True)
            ft = spotlib.focal(res, fov)
            K = np.array([[ft, 0, res / 2], [0, ft, H / 2], [0, 0, 1.0]])
            np.savez_compressed(os.path.join(od, dname(y, p) + '.npz'), depth=d.astype(np.float16), conf=conf.astype(np.float16), sky=np.packbits(sky),
                                sky_shape=np.array(sky.shape), K_true=K, K_pred=Kp, R_view=R, yaw=y, pitch=p, fov=fov, res=res, height=H, seconds=dt)
            Image.fromarray(small(img)).save(os.path.join(od, dname(y, p) + '_view.jpg'), quality=88)
            Image.fromarray(small(depth_rgb(d, sky))).save(os.path.join(od, dname(y, p) + '_depth.jpg'), quality=88)
            rec = dict(cond=cname(fov, res, h), pano=pid, dir=dname(y, p), yaw=y, pitch=p, fov=fov, res=res, height=H, f_true=round(ft, 2), f_pred=round(float(Kp[0, 0]), 2),
                       f_ratio=round(float(Kp[0, 0]) / ft, 4), seconds=round(dt, 2), gpu_peak_gib=round(peak, 2), depth_median=round(float(np.median(d[~sky])) if (~sky).any() else -1, 3),
                       sky_share=round(float(sky.mean()), 4), t=time.strftime('%H:%M:%S'))
            logf.write(json.dumps(rec, ensure_ascii=False) + '\n'); logf.flush()
            done += 1
            if done % 12 == 0 or done == len(jobs):
                el = time.time() - t0
                print(f'  {done}/{len(jobs)} · {el / 60:.1f}분 · 남은 약 {el / done * (len(jobs) - done) / 60:.1f}분 · 마지막 {rec["cond"]} {pid[:8]} f비 {rec["f_ratio"]}', flush=True)
    pool.close()
    if not LIMIT:
        open(os.path.join(OUT, DONE), 'w').write(f'{time.strftime("%Y-%m-%d %H:%M:%S")} 뷰 {done}개 · {(time.time() - t0) / 60:.1f}분\n')
    print(f'끝: 뷰 {done}개 · {(time.time() - t0) / 60:.1f}분', flush=True)


if __name__ == '__main__':
    main()
