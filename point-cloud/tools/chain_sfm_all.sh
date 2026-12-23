#!/bin/bash
# 수집 전부 SfM (2026-11-09): 1단계 (특징 · 짝, GPU, run1) 가 끝나면 2단계 (지도, CPU, run2) 와 뒤 점검 (after_sfm_all.sh) 을 잇는다.
# 사용: bash tools/chain_sfm_all.sh   (1단계를 run_shared_gpu.sh 로 띄운 뒤)
cd ~/lightlab/runs/streetview-recon
SF=work/sfm_all; P1=$(cat $SF/run1.pid)
while kill -0 "$P1" 2>/dev/null; do sleep 30; done
sleep 20
grep -q "^rc=0" $SF/run1.out || { echo "1단계 실패"; grep -v "^I20\|^W20" $SF/run1.out | tail -5; exit 1; }
grep -v "^I20\|^W20" $SF/run1.out | tail -4
echo "2단계 (지도) 시작 $(date +%T)"
bash tools/run_guarded.sh $SF/run2 taskset -c 16-23 venv-mvs/bin/python -I tools/sfm_rig.py --panos work/panos_all \
  --index /home/doohbu/lightlab/runs/streetview/all-index.csv --out $SF --pair-radius 30 --prune-angle 100 --top-radius 20 \
  --threads 8 --gpu --air-pairs --resume --map-only
grep -q "^rc=0" $SF/run2.out || { echo "2단계 실패"; grep -v "^I20\|^W20" $SF/run2.out | tail -5; exit 1; }
grep -v "^I20\|^W20" $SF/run2.out | tail -4 | cut -c1-600
echo "뒤 점검 시작 $(date +%T)"
bash tools/after_sfm_all.sh > $SF/after.log 2>&1; echo "뒤 점검 rc=$? $(date +%T)"
tail -40 $SF/after.log | cut -c1-300
