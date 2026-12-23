#!/bin/bash
# 굽기만 다시. 사용: bake.sh <자세> <동> "<벽>" [fc_make 인자]
cd /mnt/hdd/recon/site2/buildings/facade; export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2; for j in $3; do nice -n 10 ~/apt-recon/venv/bin/python -I -W ignore tools/fc_make.py $1 work $2_$j $2 $(cat tops/$2_$j) $4 | grep "이음매\|filled" | sed "s/^/$2_$j /" | cut -c1-120; done
