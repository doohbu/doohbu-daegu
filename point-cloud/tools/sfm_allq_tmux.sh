#!/bin/bash
# 수집 전부 SfM 세 번째 (2026-11-09 21시): work/sfm_allp 와 같은 database (사전값 z = 땅 + 2.15 m) 로, 사전값 손실만 squared 로 바꿔 지도를 다시 만든다.
# work/sfm_allp (cauchy 강건 손실) 은 동쪽 496곳은 GPS 와 10 m 안으로 맞았으나, 서쪽 430곳이 4,500배 크게 지어진 채 남았다 (강건 손실은 멀리 벗어난 틀을 끌어오지 않는다).
# tmux 세션 sv-recon 에서 돈다. 끝나면 work/sfm_allq/chain.done 을 쓴다.
cd ~/lightlab/runs/streetview-recon
SF=work/sfm_allq; IDX=/home/doohbu/lightlab/runs/streetview/all-index.csv
mkdir -p $SF
{ [ -f $SF/database.db ] && [ ! -L $SF/database.db ] && [ -f $SF/set_prior_z.json ]; } || { echo "database 사본 · 사전값 준비 안 됨 $(date +%T)" | tee $SF/chain.done; exit 1; }
[ -f $SF/rig.done ] || cp work/sfm_all/rig.done $SF/rig.done
rm -f $SF/chain.done
COMMON="--panos work/panos_all --index $IDX --out $SF --pair-radius 30 --prune-angle 100 --top-radius 20 --threads 16 --gpu --air-pairs --resume"
bash tools/run_guarded.sh $SF/run2 taskset -c 0-23 venv-mvs/bin/python -I tools/sfm_rig.py $COMMON --map-only --use-prior --prior-loss squared
grep -q "^rc=0" $SF/run2.out || { echo "지도 실패 $(date +%T)" | tee $SF/chain.done; exit 1; }
SV_SFM=$SF bash tools/after_sfm_all.sh > $SF/after.log 2>&1; rc=$?
echo "끝 rc=$rc $(date +%T)" | tee $SF/chain.done
