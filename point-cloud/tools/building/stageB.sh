#!/bin/bash
# 새 자세로 한 동의 자동 단계 (자세 맞춤 없음). stageB.sh <동> [자세 파일]
cd "$(dirname "$0")"; k=$1; Q=${2:-../../pose_final_v2.npz}; W=../work; L=$W/stageB_$k.log; : > $L; rm -f $W/stageB_$k.done
r(){ echo "## $*" >> $L; ./run.sh "$@" >> $L 2>&1 || { echo "실패: $*" >> $L; exit 1; }; }
r u1_import.py $Q $k; r gray.py $W/pose_$k.npz; r d0.py $k $W/pose_$k.npz; set -- $(tail -1 $L)
r d1_relief.py $k $W/pose_$k.npz S $2 $W/rl_${k}_S.npz; r d3_panels.py $W/rl_${k}_S.npz $W/panels_${k}_S.json
r d1_relief.py $k $W/pose_$k.npz N $4 $W/rl_${k}_N.npz; r d3_panels.py $W/rl_${k}_N.npz $W/panels_${k}_N.json
r h1_ends.py $k $W/pose_$k.npz; r l2_floors.py $k $W/pose_$k.npz S; r e1_ortho.py $k $W/pose_$k.npz S $W/rl_${k}_S.npz ../figs/ortho_${k}_S.png -4 75
touch $W/stageB_$k.done
