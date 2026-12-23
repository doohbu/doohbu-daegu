#!/bin/bash
# 수집 전부 SfM 다시 (2026-11-09): work/sfm_all 의 특징 · 짝 (database) 을 그대로 쓰고, 지도만 GPS 위치 사전값을 넣어 다시 만든다.
# 사전값 없이 만든 큰 조각은 축척이 4천 배 다른 덩어리가 이어 붙어 GPS 와 맞지 않았다 (중앙 127 m).
# tmux 세션 sv-recon 에서 돈다. 끝나면 work/sfm_allp/chain.done 을 쓴다.
cd ~/lightlab/runs/streetview-recon
SF=work/sfm_allp; IDX=/home/doohbu/lightlab/runs/streetview/all-index.csv
# database 는 work/sfm_all 의 사본이고, 위치 사전값 z 를 땅 높이 + 2.15 m 로 다시 썼다 (tools/set_prior_z.py, $SF/set_prior_z.json).
# z 가 모두 0 이면 COLMAP 4.2.1 의 사전값 맞춤이 늘 실패해 사전값이 쓰이지 않는다 (첫 시도 run2_z0fail.out).
mkdir -p $SF
{ [ -f $SF/database.db ] && [ ! -L $SF/database.db ] && [ -f $SF/set_prior_z.json ]; } || { echo "database 사본 · 사전값 준비 안 됨 $(date +%T)" | tee $SF/chain.done; exit 1; }
[ -f $SF/rig.done ] || cp work/sfm_all/rig.done $SF/rig.done
rm -f $SF/chain.done
COMMON="--panos work/panos_all --index $IDX --out $SF --pair-radius 30 --prune-angle 100 --top-radius 20 --threads 16 --gpu --air-pairs --resume"
bash tools/run_guarded.sh $SF/run2 taskset -c 0-23 venv-mvs/bin/python -I tools/sfm_rig.py $COMMON --map-only --use-prior
grep -q "^rc=0" $SF/run2.out || { echo "지도 실패 $(date +%T)" | tee $SF/chain.done; exit 1; }
SV_SFM=$SF bash tools/after_sfm_all.sh > $SF/after.log 2>&1; rc=$?
echo "끝 rc=$rc $(date +%T)" | tee $SF/chain.done
