"""SAM 3 (글 프롬프트) 로 거리뷰 큐브 면의 차를 잡아 가림판을 만든다 (14절 땅 · 벽 사진 입히기에서 뺄 화소). 내부 전용.
사용: venv-sam3/bin/python -I tools/sam3_cars.py <cams npz,… | 영상 폴더> <out 폴더> [--prompts car,vehicle] [--thr 0.4] [--dilate 6] [--limit N]
      [--names <txt>] [--preview <폴더>]
- 첫 인자가 폴더면 그 아래 '<면>/<pano>.jpg' 영상을 모두 한다 (15절: 한 자리 SfM 의 images 폴더).
- cams npz: tools/tex_cams.py 가 만든 카메라. 그 MVS 작업 폴더의 images/<면>/<pano>.jpg 를 읽는다. 같은 영상은 한 번만 한다.
- 나오는 것: <out>/<면>/<pano>.png (1024×1024, 흰 = 차). 이미 있으면 건너뛴다 (멈췄다 이어 돌리기).
  - 프롬프트마다 점수 --thr 이상인 마스크를 모두 합치고, --dilate 화소 (1024 기준) 만큼 넓힌다 (차 가장자리 · 그림자 덜 남기기).
- <out>/log.jsonl: 영상마다 프롬프트별 마스크 수 · 넓이 비율 · 걸린 시간.
- --names: 할 영상 이름 ('<면>/<pano>.jpg') 목록 파일. --preview: 겹쳐 본 점검 그림 (사진이 들어 있으니 내부 전용).
GPU 를 쓴다. ComfyUI 와 함께 쓸 때는 tools/gpu_share_guard.sh 로 감싼다 (큐에 넣지 않고, 일이 있으면 멈춘다).
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
sys.path.insert(0, os.path.join(R0, 'third_party', 'sam3'))
import numpy as np, torch
from PIL import Image, ImageFilter

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
camp, out = sys.argv[1], sys.argv[2]
PROMPTS = arg('--prompts', 'car,vehicle').split(','); THR = arg('--thr', 0.4); DIL = arg('--dilate', 6); LIMIT = arg('--limit', 0)
PREV = arg('--preview', '')
OUTW = 1024
jobs, seen = [], set()
if os.path.isdir(camp):
    for face in sorted(os.listdir(camp)):
        if os.path.isdir(os.path.join(camp, face)):
            for fn in sorted(os.listdir(os.path.join(camp, face))):
                if fn.endswith('.jpg'):
                    jobs.append((os.path.join(camp, face, fn), f'{face}/{fn}'))
else:
    for p_ in camp.split(','):
        cs = np.load(p_)
        for i, n in enumerate(cs['name']):
            n = str(n)
            if n in seen:
                continue
            seen.add(n); jobs.append((os.path.join(str(cs['ws_dirs'][cs['ws'][i]]), 'images', n), n))
if '--names' in sys.argv:
    want = [l.strip() for l in open(sys.argv[sys.argv.index('--names') + 1]) if l.strip()]
    jd = dict((n, p) for p, n in jobs); jobs = [(jd[n], n) for n in want if n in jd]
if LIMIT:
    jobs = jobs[:LIMIT]
todo = [(p, n) for p, n in jobs if not os.path.exists(os.path.join(out, n[:-4] + '.png'))]
print(f'영상 {len(jobs)}장 · 할 것 {len(todo)}장 · 프롬프트 {PROMPTS} · 점수 {THR} 이상 · 넓히기 {DIL} px', flush=True)
if not todo:
    sys.exit(0)
from sam3.model_builder import build_sam3_image_model
from sam3.model.sam3_image_processor import Sam3Processor
t0 = time.time()
model = build_sam3_image_model(checkpoint_path=os.path.join(R0, 'weights/sam3/sam3.pt'), load_from_HF=False)
proc = Sam3Processor(model)
print(f'모델 올림 {time.time() - t0:.0f}초', flush=True)
_ac = torch.autocast('cuda', dtype=torch.bfloat16); _ac.__enter__(); torch.inference_mode().__enter__()
os.makedirs(out, exist_ok=True); logf = open(os.path.join(out, 'log.jsonl'), 'a')
st_all = time.time()
for k, (path, name) in enumerate(todo):
    t1 = time.time()
    img = Image.open(path).convert('RGB')
    st = proc.set_image(img)
    union = np.zeros((img.height, img.width), bool); rec = {'name': name}
    for prompt in PROMPTS:
        o = proc.set_text_prompt(state=st, prompt=prompt)
        masks, scores = o['masks'], o['scores']
        masks = masks.detach().float().cpu().numpy() if torch.is_tensor(masks) else np.asarray(masks)
        scores = scores.detach().float().cpu().numpy() if torch.is_tensor(scores) else np.asarray(scores)
        masks = masks.reshape(-1, *masks.shape[-2:]) > 0.5; scores = scores.reshape(-1)
        keep = scores >= THR
        if keep.any():
            union |= masks[keep].any(0)
        rec[prompt] = dict(n=int(keep.sum()), area=round(float(masks[keep].any(0).mean()) if keep.any() else 0.0, 4),
                           scores=[round(float(s), 2) for s in scores[:8]])
    mi = Image.fromarray((union * 255).astype(np.uint8)).resize((OUTW, OUTW), Image.NEAREST)
    if DIL:
        mi = mi.filter(ImageFilter.MaxFilter(2 * DIL + 1))   # 네모 넓히기 (venv-sam3 에 scipy 가 없다)
    m = np.asarray(mi) > 127
    os.makedirs(os.path.dirname(os.path.join(out, name)), exist_ok=True)
    Image.fromarray(m).save(os.path.join(out, name[:-4] + '.png'), optimize=True)
    rec.update(area=round(float(m.mean()), 4), sec=round(time.time() - t1, 2))
    logf.write(json.dumps(rec, ensure_ascii=False) + '\n'); logf.flush()
    if PREV:
        os.makedirs(PREV, exist_ok=True)
        a = np.asarray(img.resize((512, 512)), np.float32); mm = np.asarray(Image.fromarray(m).resize((512, 512), Image.NEAREST))[..., None]
        ov = np.where(mm, a * 0.4 + np.array([255, 0, 255], np.float32) * 0.6, a)
        Image.fromarray(ov.astype(np.uint8)).save(os.path.join(PREV, name.replace('/', '_')), quality=85)
    if k % 100 == 99 or k == len(todo) - 1:
        el = time.time() - st_all
        print(f'  {k + 1}/{len(todo)} · {el:.0f}초 · 장당 {el / (k + 1):.2f}초 · GPU 최대 {torch.cuda.max_memory_allocated() / 2 ** 30:.1f} GiB', flush=True)
print('끝', flush=True)
open(os.path.join(out, '.done'), 'w').write(time.strftime('%F %T'))
