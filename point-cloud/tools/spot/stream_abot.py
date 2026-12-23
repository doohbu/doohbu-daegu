"""9절: ABot-Recon (Amap, 가중치 CC BY-NC 4.0) 을 front 면 영상에 돌린다 (내부 전용).
사용: venv-abot/bin/python -I work/spot_lab/tools/stream_abot.py <frames_dir> <out_dir> [세로x가로, 기본 280x504]
- 공개 설정 그대로: 입력 504×280 (너비 맞춤 + 가운데 자름), 12장 국소 창, bf16, 고리 닫기 끔 (논문의 조밀 복원 평가 방식).
- 저장: poses.npy (N,4,4 카메라 → 세계, 첫 카메라 틀) · local_points.npy (N,280,504,3 float16, 카메라 틀 m?) · confidence.npy (float16) · run.json
"""
import glob, json, os, sys, time
import numpy as np, torch
from abot_recon import ABotRecon

FR, OUT = sys.argv[1], sys.argv[2]
HW = [int(x) for x in sys.argv[3].split('x')] if len(sys.argv) > 3 else [280, 504]   # 세로x가로, 14 의 배수
os.makedirs(OUT, exist_ok=True)
frames = sorted(glob.glob(os.path.join(FR, '*.jpg')))
t0 = time.time()
model = ABotRecon.from_pretrained('/home/doohbu/lightlab/runs/streetview-recon/weights/abot-recon/abot_recon.safetensors',
                                  device='cuda', attention_backend='auto', loop_closure=False, height=HW[0], width=HW[1])
t1 = time.time()
torch.cuda.reset_peak_memory_stats()
res = model.infer(frames, output_local_points=True, output_world_points=False, output_confidence=True, confidence_threshold=0.0)
torch.cuda.synchronize(); t2 = time.time()
np.save(os.path.join(OUT, 'poses.npy'), res.camera_poses.float().cpu().numpy())
np.save(os.path.join(OUT, 'local_points.npy'), res.local_points.float().cpu().numpy().astype(np.float16))
np.save(os.path.join(OUT, 'confidence.npy'), res.confidence.float().cpu().numpy().astype(np.float16))
json.dump(dict(frames=len(frames), load_s=round(t1 - t0, 1), infer_s=round(t2 - t1, 1), fps=round(len(frames) / (t2 - t1), 2),
               peak_gib=round(torch.cuda.max_memory_allocated() / 2**30, 2), metadata=res.metadata,
               local_points_shape=list(res.local_points.shape), torch=torch.__version__),
          open(os.path.join(OUT, 'run.json'), 'w'), ensure_ascii=False, indent=1, default=str)
print(open(os.path.join(OUT, 'run.json')).read())
