#!/bin/bash
# 이 폴더의 도구를 돌리는 껍데기: buildings/tools/run.sh 와 같은 규칙 (남은 메모리 12 GB 미만이면 그만둠, 상한 7 GB, 스왑 0, nice 10). 사용: tools/run.sh <도구.py | 셸.sh> <인자 …>
a=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ "$a" -lt 12 ] && { echo "남은 메모리 ${a} GB — 돌리지 않음"; exit 75; }
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2; cd /mnt/hdd/recon/site2/buildings/facade; G="systemd-run --user --scope --quiet -p MemoryMax=7G -p MemorySwapMax=0 nice -n 10"
case "$1" in *.sh) exec $G bash "$@";; *) exec $G ~/apt-recon/venv/bin/python -I -W ignore "$@";; esac
