#!/bin/bash
# 15절: SXE-8TBCNqMLn0QonR2xRg 자리 3DGS 학습 (tmux 'gs-spot'). ComfyUI 와 GPU 를 나눠 쓴다 (gpu_share_guard).
# 끝나면 work/spot_SXE/gs/.done
cd ~/lightlab/runs/streetview-recon
OUT=work/spot_SXE/gs; mkdir -p $OUT
~/apt-recon/venv/bin/python -I -W ignore tools/gs/train_gs_mask.py work/spot_SXE/prep $OUT --steps 30000 --eval-at 7000,15000 \
  --alpha-mode black --app-affine --ignore-dir work/spot_SXE/ignore --test-every 8 > $OUT/train.out 2>&1 &
P=$!
bash tools/gpu_share_guard.sh $P $OUT/guard.log
wait $P; rc=$?
echo "$(date +%T) 끝 rc=$rc" >> $OUT/train.out; echo "$(date '+%F %T') rc=$rc" > $OUT/.done
