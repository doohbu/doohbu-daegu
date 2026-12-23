#!/bin/bash
# setup_v2 (+ continue) 뒤 VM 에서 고친 것. 2026-11-07 120동 생성은 이 순서로 돌았다. 기록: /content/fix.log
# 사용 (VM): bash trellis_after_setup.sh <DINOv3 tar 의 sha256>
# 앞서 로컬에서 할 일 (토큰은 VM 에 보내지 않는다):
#   1) HF_TOKEN="$(cat ~/token)" HF_HOME=weights/hfcache 로 facebook/dinov3-vitl16-pretrain-lvd1689m
#      (revision ea8dc2863c51be0a264bab82070e3e8836b02d51: config.json · preprocessor_config.json · model.safetensors) 를 받는다.
#   2) weights/hfcache/hub 의 models--facebook--dinov3-vitl16-pretrain-lvd1689m 를 tar --dereference 로 묶는다.
#   3) split -b 20M 조각을 colab upload 로 /content/dino_part_NNN 에 올린다 (100 MB 조각과 없는 하위 폴더는 업로드가 400 으로 실패).
set -x
SHA=${1:?DINOv3 tar sha256}
export MAMBA_ROOT_PREFIX=/content/mamba
eval "$(/content/bin/micromamba shell hook -s bash)"; micromamba activate t2b
cd /content
# 1) DINOv3 (잠금 모델) 을 HF 캐시 자리에 푼다
cat dino_part_* > dinov3_cache.tar && rm dino_part_*
[ "$(sha256sum dinov3_cache.tar | cut -c1-64)" = "$SHA" ] || { echo SHA_BAD; exit 1; }
mkdir -p /root/.cache/huggingface/hub && tar -xf dinov3_cache.tar -C /root/.cache/huggingface/hub && rm dinov3_cache.tar
# 2) transformers 5.x 에서는 'DINOv3ViTModel' object has no attribute 'layer' 로 멈춘다 → 4.57.x
{ python -c "import transformers;print('전', transformers.__version__)"; pip install -q "transformers>=4.56,<4.58"; python -c "import transformers;print('후', transformers.__version__)"; } > /content/fix.log 2>&1
# 3) 배경 제거 모델 (briaai/RMBG-2.0, 잠금) 은 받지 않는다. 입력이 이미 SAM 3 알파를 가지므로 못 불러오면 건너뛰게 고친다.
python - <<'EOF'
p = '/content/TRELLIS.2/trellis2/pipelines/trellis2_image_to_3d.py'
s = open(p).read()
old = "        pipeline.rembg_model = getattr(rembg, args['rembg_model']['name'])(**args['rembg_model']['args'])"
new = ("        try:\n            pipeline.rembg_model = getattr(rembg, args['rembg_model']['name'])(**args['rembg_model']['args'])\n"
       "        except Exception as e:  # 잠금 모델 (RMBG-2.0) 을 못 받으면 건너뜀: 입력이 이미 알파 마스크를 가짐\n"
       "            print('rembg 건너뜀:', type(e).__name__); pipeline.rembg_model = None")
print('고침' if old in s else '줄을 못 찾음'); open(p, 'w').write(s.replace(old, new))
EOF
# 4) 잠금 모델을 다시 받으려 하지 않게 오프라인으로 돌린다 (TRELLIS.2-4B 가중치는 setup 때 받은 캐시를 쓴다)
HF_HUB_OFFLINE=1 bash /content/run_trellis.sh > /content/run.log 2>&1
