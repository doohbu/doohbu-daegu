#!/bin/bash
# 14절: SAM 3 차 가림판 (조각 0 · 1 큐브 옆면 3,357장, 약 30분). tmux 'sam3-cars' 에서 돈다.
# GPU 는 ComfyUI 와 나눠 쓴다: tools/gpu_share_guard.sh 가 ComfyUI 에 일이 있으면 멈추고, 큐가 비면 잇는다 (큐에 넣지 않는다).
# 끝나면 work/texground/sam3_car/.done (sam3_cars.py 가 쓴다). 멈췄다 다시 띄우면 만든 가림판은 건너뛴다.
cd ~/lightlab/runs/streetview-recon
OUT=work/texground/sam3_car; mkdir -p $OUT
venv-sam3/bin/python -I tools/sam3_cars.py work/texmass/cams_1.npz,work/texmass/cams_0.npz $OUT >> $OUT/run.log 2>&1 &
P=$!
bash tools/gpu_share_guard.sh $P $OUT/guard.log
wait $P; echo "$(date +%T) 끝 (코드 $?)" >> $OUT/run.log
