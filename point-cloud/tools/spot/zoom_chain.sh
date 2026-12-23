#!/bin/bash
# 7-4 가 (사용자 승인 뒤에만 돌린다): 키운 뷰 판 s45z — 45° · 1512 px (사진의 1.78배), 7곳 × 140장을 DA3 에 한 장씩 (GPU),
# 면 깊이 두 판 (s45z: 기준 판 없이, s45zref: s90 저주파에 맞춤) (CPU), SXE 투영 비교. 끝나면 fused/zoom.done.
# 사용: tmux new-session -d -s spot-zoom "bash work/spot_lab/tools/zoom_chain.sh 2>&1 | tee work/spot_lab/fused/zoom_chain.log"
# - 이미 있는 da3.npz · faces.json 은 건너뛴다. 15절 도구 (depth_to_faces.py · da3_spot_compare.py) 는 고치지 않고 부른다.
cd /home/doohbu/lightlab/runs/streetview-recon
D=work/spot_lab/fused; mkdir -p $D
PY=~/apt-recon/venv/bin/python
MESH6="5_zHRfaM17xovyoDA4qsuw q5rT7C_T0qpY1nyhiWLQpA TtDz9GvalXchPlRtixbaaw gJDgd5gdh-6TMaoqItirVQ ZQIJzN62lVLIyWlRhCUpjw 8Jv2_DeAbHRybQZS0u7j-g"
SXE=SXE-8TBCNqMLn0QonR2xRg
RINGS=0:15,-20:15,20:15,-40:20,40:20,-60:30,60:30,-80:90,80:90     # 24·24·24·18·18·12·12·4·4 = 140장
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
echo "$(date +%T) GPU 시작"
for P in $MESH6 $SXE; do
  if [ ! -f $D/da3_s45r1512/$P/da3.npz ]; then
    mkdir -p $D/da3_s45r1512/$P
    bash tools/run_shared_gpu.sh $D/da3_s45r1512/$P/run venv-ff/bin/python -I -W ignore work/spot_lab/tools/da3_spot1.py $P $D/da3_s45r1512/$P --res 1512 --fov 45 --chunk 1 --rings $RINGS
    echo "$(date +%T) s45 $P $(tail -2 $D/da3_s45r1512/$P/run.out | head -1)"
  fi
done
touch $D/zoom_gpu.done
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
  faces faces_s45z $D/da3_s45r1512/$P $P &
  faces faces_s45zref $D/da3_s45r1512/$P $P --ref $D/faces_s90/$P/rgbd.npz &
  wait
done
echo "$(date +%T) 면 깊이 끝, SXE 투영 비교"
for V in faces_s45z faces_s45zref; do
  [ -f $D/compare_${V}_r1024/compare.json ] || $PY -I -W ignore tools/da3_spot_compare.py $D/$V/$SXE/rgbd.npz work/spot_SXE/colmap/sparse/0 $D/compare_${V}_r1024 --res 1024 > $D/compare_${V}_r1024.log 2>&1
done
touch $D/zoom.done
echo "$(date +%T) 끝"
