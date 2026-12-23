#!/bin/bash
# MapAnything 시험 (Apache 가중치, 33곳 시험 길, VGGT var_view12 와 같은 덩어리: 12뷰 · K=4 · 씨앗 15 m) → 평가.
# 사용자 "MapAnything 시험" (2026-11-10). GPU 는 MVS (work/mvs_all) 가 끝난 뒤에 쓴다 (사용자에게 그렇게 알림).
# 사용: tmux 창에서 bash tools/mapany_tmux.sh   → 끝나면 work/mapany/chain.done
cd ~/lightlab/runs/streetview-recon
M=work/mapany; P=~/lightlab/runs/streetview/naver; IDS=$(cat work/proto_ids.txt)
V12=0:0,45:0,90:0,135:0,180:0,225:0,270:0,315:0,0:45,90:45,180:45,270:45
rm -f $M/chain.done
echo "MVS 끝 기다림 $(date +%T)"
until [ -f work/mvs_all/chain.done ] && [ work/mvs_all/chain.done -nt work/mvs_all/ids.log ]; do sleep 120; done
echo "MVS 끝 확인 $(date +%T): $(cat work/mvs_all/chain.done)"
# 다른 계산이 GPU 메모리를 3 GB 넘게 잡고 있으면 기다린다 (ComfyUI 작업은 gpu_share_guard 가 따로 양보한다).
while [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)" -gt 3000 ]; do echo "GPU 메모리 사용 중, 2분 기다림 $(date +%T)"; sleep 120; done
run() {
  local name=$1; shift
  mkdir -p $M/$name
  if ls $M/$name/chunk_013.npz >/dev/null 2>&1; then echo "$name 이미 있음"; return; fi
  echo "$name 시작 $(date +%T)"
  bash tools/run_shared_gpu.sh $M/$name/run venv-mapany/bin/python -I tools/mapany_chunks.py --panos $P/panos --index $P/index.csv \
    --ids $IDS --views $V12 --k 4 --seed-spacing 15 --out $M/$name "$@"
  tail -2 $M/$name/run.out
}
run ma_img
run ma_intr --intr
run ma_pose --intr --pose --pano-z $M/pano_z_proto.json
run ma_pose_nm --intr --pose --no-metric --pano-z $M/pano_z_proto.json
echo "평가 시작 $(date +%T)"
nice -n 10 ~/apt-recon/venv/bin/python -I tools/mapany_eval.py $M/summary.json work/var_view12:VGGT $M/ma_img:MA_사진만 \
  $M/ma_intr:MA_내부값 $M/ma_pose:MA_자세 $M/ma_pose_nm:MA_자세_축척끔 > $M/eval.out 2>&1; rc=$?
tail -8 $M/eval.out
echo "끝 rc=$rc $(date +%T)" | tee $M/chain.done
