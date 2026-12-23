"""SAM 3 (글 프롬프트) 로 120동 마스크 → TRELLIS.2 입력 RGBA. 사용: venv-sam3/bin/python -I sam3_mask.py
- 프롬프트 'building' · 'apartment building' 의 마스크 중 v5 모델 120동 실루엣 (sil_120.npy) 과 IoU 가 가장 큰 것.
- 결과: work/trellis/private/input_120_sam3.png (자른 1024², 알파 = SAM 3 마스크), sam3_mask.json (점수 · IoU).
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
sys.path.insert(0, os.path.join(R0, 'third_party', 'sam3'))
import numpy as np, torch
from PIL import Image
from sam3.model_builder import build_sam3_image_model
from sam3.model.sam3_image_processor import Sam3Processor
meta = json.load(open(os.path.join(R0, 'work/trellis/input_120.json')))
img = Image.open(os.path.join(R0, f"work/trellis/private/view_{meta['pid'][:6]}.png")).convert('RGB')
sil = np.load(os.path.join(R0, 'work/trellis/private/sil_120.npy'))
model = build_sam3_image_model(checkpoint_path=os.path.join(R0, 'weights/sam3/sam3.pt'), load_from_HF=False)
proc = Sam3Processor(model)
_ac = torch.autocast('cuda', dtype=torch.bfloat16); _ac.__enter__(); torch.inference_mode().__enter__()
st = proc.set_image(img)
best = None; rows = []
for prompt in ('building', 'apartment building'):
    out = proc.set_text_prompt(state=st, prompt=prompt)
    masks = out['masks']; scores = out['scores']
    masks = masks.detach().float().cpu().numpy() if torch.is_tensor(masks) else np.asarray(masks)
    scores = scores.detach().float().cpu().numpy() if torch.is_tensor(scores) else np.asarray(scores)
    masks = masks.reshape(-1, *masks.shape[-2:]) > 0.5
    for i, (mk, s) in enumerate(zip(masks, scores.reshape(-1))):
        iou = (mk & sil).sum() / max((mk | sil).sum(), 1)
        rows.append({'prompt': prompt, 'i': i, 'score': round(float(s), 3), 'iou_with_model_120': round(float(iou), 3), 'pixels': int(mk.sum())})
        if best is None or iou > best[0]:
            best = (iou, mk, prompt, i, float(s))
print(json.dumps(rows, ensure_ascii=False))
iou, mk, prompt, i, s = best
rgba = np.dstack([np.asarray(img), (mk * 255).astype(np.uint8)])
x0, y0, x1, y1 = meta['crop_box']
Image.fromarray(rgba).crop((x0, y0, x1, y1)).resize((1024, 1024), Image.LANCZOS).save(os.path.join(R0, 'work/trellis/private/input_120_sam3.png'))
a = np.asarray(Image.open(os.path.join(R0, 'work/trellis/private/input_120_sam3.png'))); al = a[..., 3:4] / 255.0
Image.fromarray((a[..., :3] * al + 255 * (1 - al)).astype(np.uint8)).resize((512, 512)).save(os.path.join(R0, 'work/trellis/private/input_120_sam3_preview.jpg'), quality=85)
json.dump({'chosen': {'prompt': prompt, 'i': i, 'score': s, 'iou_with_model_120': float(iou)}, 'all': rows}, open(os.path.join(R0, 'work/trellis/sam3_mask.json'), 'w'), ensure_ascii=False, indent=1)
print('고름', prompt, i, round(s, 3), 'IoU', round(float(iou), 3), '최대 GPU', round(torch.cuda.max_memory_allocated() / 2 ** 30, 2), 'GiB')
