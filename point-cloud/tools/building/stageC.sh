#!/bin/bash
# 각 보정을 넣은 자동 단계 (stageA 뒤). stageC.sh <동> [z0 z1 (요철을 훑는 높이, 기본 8 28)]. 평평한 벽 → 보정 1 → 요철 → 보정 2 → 요철
cd "$(dirname "$0")"; k=$1; ZR="${2:-8} ${3:-28}"; W=../work; L=$W/stageC_$k.log; : > $L; rm -f $W/stageC_$k.done; export CB=/mnt/hdd/recon/site2/buildings/cand/
[ -f $W/pose_${k}_raw.npz ] || cp $W/pose_$k.npz $W/pose_${k}_raw.npz
r(){ echo "## $*" >> $L; ./run.sh "$@" >> $L 2>&1 || { echo "실패: $*" >> $L; exit 1; }; }
r d0.py $k $W/pose_${k}_raw.npz; D=$(tail -1 $L | awk '{print $2}'); N=$(tail -1 $L | awk '{print $4}')
r x0_boot.py $k $W/pose_${k}_raw.npz $D; r x1_tilt.py $k $W/pose_${k}_raw.npz $W/pose_${k}_t1.npz
r d1_relief.py $k $W/pose_${k}_t1.npz S $D $W/rl_${k}_S.npz $ZR; r d3_panels.py $W/rl_${k}_S.npz $W/panels_${k}_S.json
r x0_boot.py $k $W/pose_${k}_t1.npz $D $W/panels_${k}_S.json; r x1_tilt.py $k $W/pose_${k}_raw.npz $W/pose_${k}_t.npz; cp $W/pose_${k}_t.npz $W/pose_$k.npz
r d1_relief.py $k $W/pose_$k.npz S $D $W/rl_${k}_S.npz $ZR; r d3_panels.py $W/rl_${k}_S.npz $W/panels_${k}_S.json
r d1_relief.py $k $W/pose_$k.npz N $N $W/rl_${k}_N.npz; r d3_panels.py $W/rl_${k}_N.npz $W/panels_${k}_N.json
r h1_ends.py $k $W/pose_$k.npz; r e1_ortho.py $k $W/pose_$k.npz S $W/rl_${k}_S.npz ../figs/ortho_${k}_S.png -4 75
touch $W/stageC_$k.done
