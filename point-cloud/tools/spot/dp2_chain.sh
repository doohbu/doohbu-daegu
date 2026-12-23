#!/bin/bash
# 11절: Depth Pro 2 면 깊이 (dp2_spot.py 의 views_*) 를 6절과 같은 도구로 합치고 (CPU), SXE 는 다른 사진 자리 투영 비교까지 한다. 끝나면 dp2/chain.done.
# 6절 fused_chain.sh 와 같은 인자에 --min-n 1 만 더한다 (면 여섯은 겹치지 않아 화소마다 표본 1).
cd /home/doohbu/lightlab/runs/streetview-recon
D=work/spot_lab/dp2; PY=~/apt-recon/venv/bin/python
MESH6="5_zHRfaM17xovyoDA4qsuw q5rT7C_T0qpY1nyhiWLQpA TtDz9GvalXchPlRtixbaaw gJDgd5gdh-6TMaoqItirVQ ZQIJzN62lVLIyWlRhCUpjw 8Jv2_DeAbHRybQZS0u7j-g"
SXE=SXE-8TBCNqMLn0QonR2xRg
faces() {   # faces <판> <pano> <cpu 범위>
  local V=$1 P=$2 C=$3
  [ -f $D/faces_$V/$P/faces.json ] && return
  mkdir -p $D/faces_$V/$P
  if [ "$P" = "$SXE" ]; then
    taskset -c $C $PY -I -W ignore tools/depth_to_faces.py $D/views_$V/$P work/spot_SXE/colmap/sparse/0 $D/faces_$V/$P --mask-root work/spot_SXE --min-n 1 > $D/faces_$V/$P/run.log 2>&1
  else
    taskset -c $C $PY -I -W ignore tools/depth_to_faces.py $D/views_$V/$P - $D/faces_$V/$P --pose-npz work/spot_vo/vo/views_world.npz --mask-root work/spot_vo --mesh-pano $P --min-n 1 > $D/faces_$V/$P/run.log 2>&1
  fi
  echo "$(date +%T) $V $P: $(tail -1 $D/faces_$V/$P/run.log)"
}
for V in H_c1 H_c4 L_c1 L_c6; do
  set -- $MESH6 $SXE
  while [ $# -gt 0 ]; do
    faces $V $1 0-7 & [ -n "$2" ] && faces $V $2 8-15 & [ -n "$3" ] && faces $V $3 16-23 & wait
    shift 3 2>/dev/null || shift $#
  done
done
echo "$(date +%T) 면 깊이 끝, SXE 투영 비교"
for V in H_c1 H_c4 L_c1 L_c6; do
  [ -f $D/compare_${V}_r1024/compare.json ] || $PY -I -W ignore tools/da3_spot_compare.py $D/faces_$V/$SXE/rgbd.npz work/spot_SXE/colmap/sparse/0 $D/compare_${V}_r1024 --res 1024 > $D/compare_${V}_r1024.log 2>&1
  echo "$(date +%T) compare $V: $(tail -1 $D/compare_${V}_r1024.log)"
done
touch $D/chain.done
echo "$(date +%T) 끝"
