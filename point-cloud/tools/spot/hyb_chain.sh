#!/bin/bash
# 12절: 섞은 판 (Depth Pro 2 옆면 묶음 + ±35° 고리 묶음, 범위 밖은 DA3 s75ref) 을 7곳 합치고 SXE 투영 비교까지 한다. 끝나면 hyb/chain.done.
# 전환 올려본각은 보정 6곳에서 정한 값 (hyb/calib.json) 을 쓴다.
cd /home/doohbu/lightlab/runs/streetview-recon
D=work/spot_lab/hyb; PY=~/apt-recon/venv/bin/python
V=${V:-hyb}; EXTRA=${EXTRA:-}; DA3ROOT=${DA3ROOT:-work/spot_lab/fused/faces_s75ref}   # [14절] DA3ROOT=work/spot_vo/faces 면 15-10 DA3 채움   # [13절] V=hyb_m EXTRA="--abs metric" 이면 미터 축척 판
ELO=$($PY -I -c "import json;print(json.load(open('$D/calib.json'))['e_low'])"); EHI=$($PY -I -c "import json;print(json.load(open('$D/calib.json'))['e_high'])")
MESH6="5_zHRfaM17xovyoDA4qsuw q5rT7C_T0qpY1nyhiWLQpA TtDz9GvalXchPlRtixbaaw gJDgd5gdh-6TMaoqItirVQ ZQIJzN62lVLIyWlRhCUpjw 8Jv2_DeAbHRybQZS0u7j-g"
SXE=SXE-8TBCNqMLn0QonR2xRg
echo "$(date +%T) 전환 올려본각 $ELO / $EHI"
faces() {   # faces <pano> <cpu 범위>
  local P=$1 C=$2
  [ -f $D/faces_$V/$P/faces.json ] && return
  mkdir -p $D/faces_$V/$P
  local COMMON="--min-n 1 --da3-faces $DA3ROOT/$P --e-low $ELO --e-high $EHI $EXTRA"
  if [ "$P" = "$SXE" ]; then
    taskset -c $C $PY -I -W ignore work/spot_lab/tools/hybrid_faces.py $D/views_eval/$P work/spot_SXE/colmap/sparse/0 $D/faces_$V/$P --mask-root work/spot_SXE $COMMON > $D/faces_$V/$P/run.log 2>&1
  else
    taskset -c $C $PY -I -W ignore work/spot_lab/tools/hybrid_faces.py $D/views_eval/$P - $D/faces_$V/$P --pose-npz work/spot_vo/vo/views_world.npz --mask-root work/spot_vo --mesh-pano $P $COMMON > $D/faces_$V/$P/run.log 2>&1
  fi
  echo "$(date +%T) $P: $(tail -1 $D/faces_$V/$P/run.log)"
}
set -- $MESH6 $SXE
while [ $# -gt 0 ]; do
  faces $1 0-7 & [ -n "$2" ] && faces $2 8-15 & [ -n "$3" ] && faces $3 16-23 & wait
  shift 3 2>/dev/null || shift $#
done
[ -f $D/compare_${V}_r1024/compare.json ] || $PY -I -W ignore tools/da3_spot_compare.py $D/faces_$V/$SXE/rgbd.npz work/spot_SXE/colmap/sparse/0 $D/compare_${V}_r1024 --res 1024 > $D/compare_${V}_r1024.log 2>&1
echo "$(date +%T) compare: $(tail -1 $D/compare_${V}_r1024.log)"
touch $D/chain_$V.done
echo "$(date +%T) 끝"
