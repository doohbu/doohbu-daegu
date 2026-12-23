#!/bin/bash
# 15-10절: SXE-8TB 둘레 19곳 (15 m 안, 다섯 날짜) — SAM 3 가림판 → DA3 회전 뷰 깊이 → 면 깊이 (VGGT-Ω 자세) (내부 전용).
# 사용자 "VGGT-omega로 자세 맞추고 DA3로 복원한 점을 정합해봐" (2026-11-12).
# VGGT-Ω 덩어리 · 그래프는 먼저 돌려 둔다 (work/spot_vo/vo/views_world.npz; tools/spot_vo_chunks.py → vggt_align.py → vggt_graph.py).
# 사용: tmux 창에서 bash tools/spot_vo_tmux.sh  → 끝나면 work/spot_vo/chain.done  (다시 돌리면 끝난 파노라마는 건너뛴다)
cd ~/lightlab/runs/streetview-recon
D=work/spot_vo; PY=~/apt-recon/venv/bin/python
IDS=$(cat $D/ids.txt)
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True   # DA3 1008 px 4장 묶음은 이것 없이 메모리 부족 재시도를 반복한다 (15-6 · 15-8 실행과 같은 설정)
rm -f $D/chain.done
step() { echo "== $1 $(date '+%F %T')"; }
comfy_wait() { while curl -s -m 5 http://127.0.0.1:8189/queue | python3 -c "import json,sys; q=json.load(sys.stdin); sys.exit(0 if (q['queue_running'] or q['queue_pending']) else 1)"; do echo "ComfyUI 큐에 일이 있어 1분 기다림 $(date +%T)"; sleep 60; done; }
# 1. SAM 3 가림판 (차 · 사람 / 하늘). SXE 는 15절 가림판을 복사해 두었다 (있으면 건너뛴다)
step 가림판
comfy_wait
venv-sam3/bin/python -I tools/sam3_cars.py $D/cube $D/cube_mask_ignore --prompts car,vehicle,person 2>&1 | grep -v -i warn | tail -2
venv-sam3/bin/python -I tools/sam3_cars.py $D/cube $D/cube_mask_sky --prompts sky --dilate 2 2>&1 | grep -v -i warn | tail -2
# 2. DA3 회전 뷰 깊이 (GPU, 1008 px · 10° 간격 · 고리 0 / −40 / +40 = 108장, 4장씩) — 뒤에서 돌리고, 끝나는 파노라마부터 3 을 한다.
#    파노라마마다 새 프로세스로 돌린다 (모델 올리기 8초). 한 프로세스에서 이어 돌리면 GPU 메모리 조각으로 추론이
#    파노라마마다 느려지고 (120 → 171 → 259초) 메모리 부족 재시도가 쌓였다 (2026-11-12 첫 시도, da3_run.out).
step DA3
da3_loop() {
  for p in $(echo $IDS | tr ',' ' '); do
    [ -f $D/da3/$p/da3_info.json ] && continue
    comfy_wait
    bash tools/run_shared_gpu.sh $D/da3_run_$p venv-ff/bin/python -I tools/da3_spot.py $p $D/da3/$p --res 1008 --step 10 --pitches 0,-40,40 --chunk 4
    echo "  DA3 $p $(grep -o '"seconds": [0-9.]*' $D/da3/$p/da3_info.json 2>/dev/null) $(date +%T)"
  done
}
da3_loop &
GPID=$!
# 3. 면 깊이 (CPU): 파노라마마다 da3.npz 가 생기면 VGGT-Ω 자세로 면 화소 깊이를 모은다 (카메라 높이 2.40 m 는 임시 축척 · 정합에서 다시 정한다)
step 면깊이
for p in $(echo $IDS | tr ',' ' '); do
  while [ ! -f $D/da3/$p/da3_info.json ]; do
    if ! kill -0 $GPID 2>/dev/null && [ ! -f $D/da3/$p/da3_info.json ]; then echo "DA3 가 $p 전에 끝남 → 멈춤"; break 2; fi
    sleep 20
  done
  [ -f $D/faces/$p/faces.json ] && continue
  MP=$($PY -I -c "import json; print(json.load(open('$D/mesh_pano.json'))['$p'])")
  OMP_NUM_THREADS=4 nice -n 10 $PY -I -W ignore tools/depth_to_faces.py $D/da3/$p - $D/faces/$p --pose-npz $D/vo/views_world.npz \
    --mask-root $D --mesh-pano $MP > $D/faces_$p.log 2>&1
  echo "  $p rc=$? $(date +%T) $(grep -o '점검:.*' $D/faces_$p.log | cut -c1-160)"
done
wait $GPID
tail -1 $D/da3_run_*.out | tail -4
echo "끝 $(date '+%F %T')" | tee $D/chain.done
