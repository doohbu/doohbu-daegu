#!/bin/bash
# walls.json 의 벽면 자리 + 좋은 자세로 굽기. 사용: run_final.sh <자세> <동> "<벽>" <뺄 사진> <작업> <단단함>
cd /mnt/hdd/recon/site2/buildings/facade; export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2; PY="nice -n 10 $HOME/apt-recon/venv/bin/python -I -W ignore"
for j in $3; do set -- "$1" "$2" "$3" "$4" "$5" "$6"; read O G H <<< $(python3 -c "import json;d=json.load(open('work/off_$2.json'))['$j'];print(d['off'],d['gz'],d['top'])"); $PY tools/fc_prep.py $1 $2 $j $5 --ncam 16 --exclude "$4" --h1 50 --off $O --gz $G --stiff $6 > $5/$2_$j.log 2>&1; $PY tools/fc_make.py $1 $5 $2_$j $5/$2 --top $H >> $5/$2_$j.log 2>&1; echo "$2_$j off $O top $H $(grep -h '맞춤 1' $5/$2_$j.log | cut -c1-70) $(grep -h '맞춤 4' $5/$2_$j.log | cut -c1-80) $(tail -1 $5/$2_$j.log | cut -c1-90)"; done
