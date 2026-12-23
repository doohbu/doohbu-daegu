"""9절: HF 형식 DINOv3 ViT-S/16 (facebook/dinov3-vits16-pretrain-lvd1689m, 사용자 계정 접근 허락) 을 원래 (torch hub) 키 이름으로 바꾼다.
MetricTrail (ViPE) 은 원래 형식 .pth 를 SHA256 으로 확인해 받는다. 원래 파일은 Meta 신청서로만 받으므로, 같은 가중치를 키 이름만 바꿔 쓴다.
검증: 같은 사진 한 장에서 HF transformers 모델과 ViPE 의 DINOv3 (바꾼 가중치) 의 마지막 패치 토큰을 견준다 (CPU, fp32).
사용: venv-vipe/bin/python -I work/spot_lab/tools/convert_dinov3.py <hf 폴더> <출력 .pth> <검증 사진>
"""
import hashlib, importlib.util, json, sys
import numpy as np, torch
from PIL import Image
from safetensors.torch import load_file

HF, OUT, IMG = sys.argv[1], sys.argv[2], sys.argv[3]
spec = importlib.util.spec_from_file_location('vdino', '/home/doohbu/lightlab/runs/streetview-recon/third_party/vipe/vipe/priors/depth/dap/dino.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
model = m.make_dinov3_backbone('vits').eval()
ref = model.state_dict()
hf = load_file(f'{HF}/model.safetensors')
new = {'cls_token': hf['embeddings.cls_token'], 'storage_tokens': hf['embeddings.register_tokens'],
       'mask_token': hf['embeddings.mask_token'].reshape(ref['mask_token'].shape),
       'patch_embed.proj.weight': hf['embeddings.patch_embeddings.weight'], 'patch_embed.proj.bias': hf['embeddings.patch_embeddings.bias'],
       'rope_embed.periods': ref['rope_embed.periods'].clone(), 'norm.weight': hf['norm.weight'], 'norm.bias': hf['norm.bias']}
D = 384
for i in range(12):
    a, b = f'layer.{i}.', f'blocks.{i}.'
    new[b + 'norm1.weight'], new[b + 'norm1.bias'] = hf[a + 'norm1.weight'], hf[a + 'norm1.bias']
    new[b + 'norm2.weight'], new[b + 'norm2.bias'] = hf[a + 'norm2.weight'], hf[a + 'norm2.bias']
    new[b + 'attn.qkv.weight'] = torch.cat([hf[a + 'attention.q_proj.weight'], hf[a + 'attention.k_proj.weight'], hf[a + 'attention.v_proj.weight']], 0)
    new[b + 'attn.qkv.bias'] = torch.cat([hf[a + 'attention.q_proj.bias'], torch.zeros(D), hf[a + 'attention.v_proj.bias']], 0)
    new[b + 'attn.qkv.bias_mask'] = torch.cat([torch.ones(D), torch.zeros(D), torch.ones(D)], 0)
    new[b + 'attn.proj.weight'], new[b + 'attn.proj.bias'] = hf[a + 'attention.o_proj.weight'], hf[a + 'attention.o_proj.bias']
    new[b + 'ls1.gamma'], new[b + 'ls2.gamma'] = hf[a + 'layer_scale1.lambda1'], hf[a + 'layer_scale2.lambda1']
    new[b + 'mlp.fc1.weight'], new[b + 'mlp.fc1.bias'] = hf[a + 'mlp.up_proj.weight'], hf[a + 'mlp.up_proj.bias']
    new[b + 'mlp.fc2.weight'], new[b + 'mlp.fc2.bias'] = hf[a + 'mlp.down_proj.weight'], hf[a + 'mlp.down_proj.bias']
assert set(new) == set(ref), (set(ref) ^ set(new))
for k in ref:
    assert new[k].shape == ref[k].shape, k
new = {k: v.contiguous().float() for k, v in new.items()}
model.load_state_dict(new, strict=True)
torch.save(new, OUT)

from transformers import DINOv3ViTModel
hfm = DINOv3ViTModel.from_pretrained(HF, torch_dtype=torch.float32).eval()
im = Image.open(IMG).convert('RGB').resize((448, 448), Image.BICUBIC)
x = torch.from_numpy(np.asarray(im, np.float32) / 255).permute(2, 0, 1)[None]
x = (x - torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)) / torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
with torch.no_grad():
    a = hfm(pixel_values=x).last_hidden_state[:, 5:]
    b = model.get_intermediate_layers(x, n=1, reshape=False, norm=True)[0]   # MetricTrail 의 DINOv3PatchTokens 와 같은 호출
cos = torch.nn.functional.cosine_similarity(a.flatten(0, 1), b.flatten(0, 1), dim=-1)
rel = float((a - b).norm() / a.norm())
sha = hashlib.sha256(open(OUT, 'rb').read()).hexdigest()
rep = dict(out=OUT, sha256=sha, tokens=list(a.shape), cos_min=round(float(cos.min()), 6), cos_mean=round(float(cos.mean()), 6), rel_err=round(rel, 6),
           max_abs=round(float((a - b).abs().max()), 5))
print(json.dumps(rep, ensure_ascii=False))
json.dump(rep, open(OUT + '.check.json', 'w'), ensure_ascii=False, indent=1)
