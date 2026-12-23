#!/bin/bash
# 새 피드포워드 모델 시험 → 평가 (내부 전용). 33곳 시험 길, VGGT var_view12 · MapAnything 과 같은 덩어리 (12뷰 · K=4 · 씨앗 15 m).
# 사용자 "VGGT-omega 승인했어" (2026-11-11, 앞 질문 "VGGT-Ω 승인 뒤 같이" 의 답).
# VGGT-Ω 가중치는 HF 저자 검토 대기라, DA3 Giant · DA3 Nested 를 먼저 돌린다. VGGT-Ω 는 가중치 파일이 있을 때만 돌린다.
# 사용: tmux 창에서 bash tools/ffm_tmux.sh   → 끝나면 work/ffm/chain.done
cd ~/lightlab/runs/streetview-recon
M=work/ffm; P=~/lightlab/runs/streetview/naver; IDS=$(cat work/proto_ids.txt)
V12=0:0,45:0,90:0,135:0,180:0,225:0,270:0,315:0,0:45,90:45,180:45,270:45
VO=weights/VGGT-Omega/vggt_omega_1b_512.pt
rm -f $M/chain.done
# 다른 계산이 GPU 메모리를 3 GB 넘게 잡고 있으면 기다린다 (ComfyUI 작업은 gpu_share_guard 가 따로 양보한다).
while [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)" -gt 3000 ]; do echo "GPU 메모리 사용 중, 2분 기다림 $(date +%T)"; sleep 120; done
run() {
  local name=$1; shift
  mkdir -p $M/$name
  if ls $M/$name/chunk_013.npz >/dev/null 2>&1; then echo "$name 이미 있음"; return; fi
  echo "$name 시작 $(date +%T)"
  bash tools/run_shared_gpu.sh $M/$name/run venv-ff/bin/python -I tools/ffm_chunks.py --panos $P/panos --index $P/index.csv \
    --ids $IDS --views $V12 --k 4 --seed-spacing 15 --out $M/$name "$@"
  tail -2 $M/$name/run.out
}
run da3_giant --model da3 --weights weights/DA3-GIANT-1.1
run da3_nested --model da3 --weights weights/DA3NESTED-GIANT-LARGE-1.1
run da3_giant_ray --model da3 --weights weights/DA3-GIANT-1.1 --ray-pose     # README: 광선 머리 자세가 더 정확 (기본값은 끔)
ARMS="work/var_view12:VGGT work/mapany/ma_img:MA_사진만 $M/da3_giant:DA3_Giant $M/da3_nested:DA3_Nested $M/da3_giant_ray:DA3_Giant_광선자세"
if [ -f $VO ]; then
  run vggt_omega --model vggt-omega --weights $VO
  ARMS="$ARMS $M/vggt_omega:VGGT-Ω"
else
  echo "VGGT-Ω 가중치 없음 ($VO) → 이번에는 뺀다"
fi
echo "평가 시작 $(date +%T)"
nice -n 10 ~/apt-recon/venv/bin/python -I tools/mapany_eval.py $M/summary.json $ARMS > $M/eval.out 2>&1; rc=$?
tail -8 $M/eval.out
~/apt-recon/venv/bin/python -I tools/ffm_heading.py $M/heading.json $ARMS > $M/heading.out 2>&1
~/apt-recon/venv/bin/python -I tools/ffm_rig_views.py $M/rig_views.json $ARMS > $M/rig_views.out 2>&1
tail -6 $M/heading.out; cat $M/rig_views.out
# VGGT-Ω 뷰어 자료 (뷰어는 다시 띄울 때 읽는다 · 띄우기는 접속이 없을 때 사람이 한다)
if [ -f $VO ] && [ ! -f work/viewer/mapany_vggt_omega.npz ]; then
  nice -n 10 ~/apt-recon/venv/bin/python -I tools/mapany_viewer_prep.py $M/vggt_omega:vggt_omega --no-labels > $M/viewer_prep_vo.out 2>&1
fi
echo "끝 rc=$rc $(date +%T)" | tee $M/chain.done
