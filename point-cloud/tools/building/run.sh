#!/bin/bash
# 모든 도구는 이것으로 돌린다: 메모리 상한 7 GB (넘으면 이 작업만 죽는다), 스왑 0, 일꾼 4, nice 10. 시작 전에 남은 메모리 12 GB 미만이면 그만둔다.
# 까닭: 2026-12-23 00:20 에 b3_tiles.py 첫 판이 약 44 GB 를 써서 컴퓨터 전체가 메모리 부족이 됐다.
a=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ "$a" -lt 12 ] && { echo "남은 메모리 ${a} GB — 돌리지 않음"; exit 75; }
export NW=${NW:-4} OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1; cd "$(dirname "$0")"
exec systemd-run --user --scope --quiet -p MemoryMax=7G -p MemorySwapMax=0 nice -n 10 ~/lightlab/runs/streetview-recon/venv/bin/python -W ignore "$@"
