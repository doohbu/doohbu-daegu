#!/bin/bash
# 접힌 벽: 맞춤 + 굽기. 사용: run_face.sh <자세> <이름 (폴더)> <면 json> <면> <꼭대기> <뺄 사진> [단단함] · 환경 변수 EXP · EXM: 맞춤 · 굽기에 더할 인자
cd /mnt/hdd/recon/site2/buildings/facade; mkdir -p $2; export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2; PY="nice -n 10 $HOME/apt-recon/venv/bin/python -I -W ignore"; L=work/$2_$4.log
$PY tools/fc_prep.py $1 $2 $4 work --face $3 --off 0 --h1 $5 --ncam 18 --exclude "$6" --stiff ${7:-4} --fold $EXP > $L 2>&1 && $PY tools/fc_make.py $1 work $2_$4 $2 --top $5 $EXM >> $L 2>&1; bash tools/view.sh $2/$2_$4 work/v$2_$4.jpg; grep -h '맞춤\|이음매 3\|filled\|Error' $L | cut -c1-150 | sed "s/^/$4 /"
