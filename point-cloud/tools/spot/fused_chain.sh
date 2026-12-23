#!/bin/bash
# 6절: 7곳 (자기 메시 6곳 + SXE) 의 회전 뷰 전체를 DA3 에 한 장씩 넣고 (GPU), 면 깊이로 합친다 (CPU). 끝나면 fused/chain.done.
# 사용: tmux new-session -d -s spot-fused "bash work/spot_lab/tools/fused_chain.sh 2>&1 | tee work/spot_lab/fused/chain.log"
# - 이미 있는 da3.npz · faces.json 은 건너뛴다 (멈췄다 이어 돌리기). 15절 도구 (da3_spot.py · depth_to_faces.py) 는 고치지 않고 부른다.
cd /home/doohbu/lightlab/runs/streetview-recon
D=work/spot_lab/fused; mkdir -p $D
PY=~/apt-recon/venv/bin/python
MESH6="5_zHRfaM17xovyoDA4qsuw q5rT7C_T0qpY1nyhiWLQpA TtDz9GvalXchPlRtixbaaw gJDgd5gdh-6TMaoqItirVQ ZQIJzN62lVLIyWlRhCUpjw 8Jv2_DeAbHRybQZS0u7j-g"
SXE=SXE-8TBCNqMLn0QonR2xRg
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
echo "$(date +%T) GPU 시작"
for P in $MESH6 $SXE; do
  if [ ! -f $D/da3_s90r1008/$P/da3.npz ]; then
    mkdir -p $D/da3_s90r1008/$P
    bash tools/run_shared_gpu.sh $D/da3_s90r1008/$P/run venv-ff/bin/python -I -W ignore work/spot_lab/tools/da3_spot1.py $P $D/da3_s90r1008/$P --res 1008 --fov 90 --chunk 1 --rings 0:10,-40:10,40:10
    echo "$(date +%T) s90 $P $(tail -2 $D/da3_s90r1008/$P/run.out | head -1)"
  fi
  if [ ! -f $D/da3_s75r1568/$P/da3.npz ]; then
    mkdir -p $D/da3_s75r1568/$P
    bash tools/run_shared_gpu.sh $D/da3_s75r1568/$P/run venv-ff/bin/python -I -W ignore work/spot_lab/tools/da3_spot1.py $P $D/da3_s75r1568/$P --res 1568 --fov 75 --chunk 1 --rings 0:10,-35:10,35:10,-70:30,70:30
    echo "$(date +%T) s75 $P $(tail -2 $D/da3_s75r1568/$P/run.out | head -1)"
  fi
done
touch $D/gpu.done
echo "$(date +%T) GPU 끝, 면 깊이 시작"
faces() {   # faces <판 이름> <da3 폴더> <pano> [--ref …]
  local V=$1 DD=$2 P=$3; shift 3
  [ -f $D/$V/$P/faces.json ] && return
  mkdir -p $D/$V/$P
  if [ "$P" = "$SXE" ]; then
    taskset -c 16-23 $PY -I -W ignore tools/depth_to_faces.py $DD work/spot_SXE/colmap/sparse/0 $D/$V/$P --mask-root work/spot_SXE "$@" > $D/$V/$P/run.log 2>&1
  else
    taskset -c 16-23 $PY -I -W ignore tools/depth_to_faces.py $DD - $D/$V/$P --pose-npz work/spot_vo/vo/views_world.npz --mask-root work/spot_vo --mesh-pano $P "$@" > $D/$V/$P/run.log 2>&1
  fi
  echo "$(date +%T) $V $P: $(tail -1 $D/$V/$P/run.log)"
}
for P in $MESH6 $SXE; do
  faces faces_s90 $D/da3_s90r1008/$P $P &
  faces faces_s75 $D/da3_s75r1568/$P $P &
  wait
  faces faces_s75ref $D/da3_s75r1568/$P $P --ref $D/faces_s90/$P/rgbd.npz
done
echo "$(date +%T) 면 깊이 끝, SXE 투영 비교"
for V in faces_s90 faces_s75 faces_s75ref; do
  [ -f $D/compare_${V}_r1024/compare.json ] || $PY -I -W ignore tools/da3_spot_compare.py $D/$V/$SXE/rgbd.npz work/spot_SXE/colmap/sparse/0 $D/compare_${V}_r1024 --res 1024 > $D/compare_${V}_r1024.log 2>&1
done
touch $D/chain.done
echo "$(date +%T) 끝"
