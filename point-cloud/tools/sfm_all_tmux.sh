#!/bin/bash
# 수집 전부 SfM 을 tmux 안에서 끝까지 (2026-11-09, 사용자: tmux 로): 1단계 (특징 · 짝, 이어 하기) → 2단계 (지도) → 뒤 점검.
# 끝나면 work/sfm_all/chain.done 에 결과를 적는다. 사용: tmux new-session -d -s sv-recon "bash tools/sfm_all_tmux.sh"
cd ~/lightlab/runs/streetview-recon
SF=work/sfm_all; IDX=/home/doohbu/lightlab/runs/streetview/all-index.csv
COMMON="--panos work/panos_all --index $IDX --out $SF --pair-radius 30 --prune-angle 100 --top-radius 20 --threads 8 --gpu --air-pairs --resume"
rm -f $SF/chain.done
echo "1단계 (특징 · 짝, 이어 하기) 시작 $(date +%T)"
bash tools/run_shared_gpu.sh $SF/run1b taskset -c 16-23 venv-mvs/bin/python -I tools/sfm_rig.py $COMMON --no-map
grep -q "^rc=0" $SF/run1b.out || { echo "1단계 실패 $(date +%T)" | tee $SF/chain.done; exit 1; }
grep -v "^I20\|^W20" $SF/run1b.out | tail -3
echo "2단계 (지도) 시작 $(date +%T)"
bash tools/run_guarded.sh $SF/run2 taskset -c 16-23 venv-mvs/bin/python -I tools/sfm_rig.py $COMMON --map-only
grep -q "^rc=0" $SF/run2.out || { echo "2단계 실패 $(date +%T)" | tee $SF/chain.done; exit 1; }
grep -v "^I20\|^W20" $SF/run2.out | tail -3 | cut -c1-600
echo "뒤 점검 시작 $(date +%T)"
bash tools/after_sfm_all.sh > $SF/after.log 2>&1; rc=$?
echo "끝 rc=$rc $(date +%T)" | tee $SF/chain.done
