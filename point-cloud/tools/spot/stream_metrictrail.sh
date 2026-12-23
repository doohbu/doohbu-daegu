#!/bin/bash
# 9절: MetricTrail (ViPE pipeline=metrictrail, 국소 판 · 기본 설정) 을 front 면 영상에 돌린다 (내부 전용).
# 알려진 내부값: front 면 2048 px, 90° → fx = fy = cx = cy = 1024 (원본 화소). 기본 cover_crop 이 280×504 로 줄이고 자른다 (fx 252 · cy 140).
# 사용: bash work/spot_lab/tools/stream_metrictrail.sh <frames_dir> <out_dir>
set -e
R=/home/doohbu/lightlab/runs/streetview-recon
FR=$(realpath "$1"); OUT=$(realpath -m "$2"); mkdir -p "$OUT"
export TORCH_HOME=$R/weights/torchhub-mt
export VIPE_DINOV3_VITS16_CHECKPOINT=$TORCH_HOME/hub/checkpoints/dinov3_vits16_from_hf.pth
export VIPE_DINOV3_CONVERTED_SHA256=$(python3 -c "import json;print(json.load(open('$VIPE_DINOV3_VITS16_CHECKPOINT.check.json'))['sha256'])")
export VIPE_MOGE2_CHECKPOINT=$TORCH_HOME/hub/checkpoints/moge-2-vitl.pt
export HF_HUB_OFFLINE=1 PYTHONNOUSERSITE=1
cd $R/third_party/vipe
$R/venv-vipe/bin/python run.py pipeline=metrictrail streams=frame_dir_stream streams.base_path="$FR" \
  'pipeline.optional.intrinsics={fx: 1024.0, fy: 1024.0, cx: 1024.0, cy: 1024.0, source_hw: [2048, 2048]}' \
  pipeline.output.path="$OUT/vipe"
$R/venv-vipe/bin/python -I $R/work/spot_lab/tools/stream_mt_export.py "$OUT/vipe" "$(basename "$FR")" "$OUT"
