#!/bin/bash
# 사용: run_tower.sh <자세> <동> "<벽 번호들>" <뺄 사진 앞 8자,…> [옥상 높이] : 벽마다 맞춤 → 굽기 → 줄인 그림
cd /mnt/hdd/recon/site2/buildings/facade; export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2; PY="nice -n 10 $HOME/apt-recon/venv/bin/python -I -W ignore"
for j in $3; do $PY tools/fc_prep.py $1 $2 $j work --ncam 16 --exclude "$4" --h1 ${5:-50} $(cat tops/$2_$j.off 2>/dev/null) > work/$2_$j.log 2>&1 && $PY tools/fc_make.py $1 work $2_$j $2 $(cat tops/$2_$j 2>/dev/null) >> work/$2_$j.log 2>&1; bash tools/view.sh $2/$2_$j work/v$2_$j.jpg; echo "$2_$j $(grep -h '찾은' work/$2_$j.log | cut -c1-60) | $(grep -h '맞춤 4' work/$2_$j.log | cut -c1-80) | $(tail -1 work/$2_$j.log | cut -c1-120)"; done
