#!/bin/bash
# 한 동의 자동 단계. stageA.sh <동>. 모두 run.sh (상한 7 GB) 안에서 차례로
cd "$(dirname "$0")"; k=$1; W=../work; L=$W/stage_$k.log; : > $L; rm -f $W/stage_$k.done
r(){ echo "## $*" >> $L; ./run.sh "$@" >> $L 2>&1 || { echo "실패: $*" >> $L; exit 1; }; }
r b1_pose.py $k $W/pose_${k}_a.npz; r gray.py $W/pose_${k}_a.npz
export SG=.15; r b3_tiles.py $k $W/pose_${k}_a.npz $W/pose_${k}_e0.npz 2; r b4_gauge.py $W/pose_${k}_a.npz $W/pose_${k}_e0.npz $W/pose_$k.npz
r d0.py $k $W/pose_$k.npz; set -- $(tail -1 $L)
r d1_relief.py $k $W/pose_$k.npz S $2 $W/rl_${k}_S.npz; r d3_panels.py $W/rl_${k}_S.npz $W/panels_${k}_S.json
r d1_relief.py $k $W/pose_$k.npz N $4 $W/rl_${k}_N.npz; r d3_panels.py $W/rl_${k}_N.npz $W/panels_${k}_N.json
r h1_ends.py $k $W/pose_$k.npz; r l2_floors.py $k $W/pose_$k.npz S
for f in S N; do r e1_ortho.py $k $W/pose_$k.npz $f $W/rl_${k}_$f.npz ../figs/ortho_${k}_$f.png -4 75; done
touch $W/stage_$k.done
