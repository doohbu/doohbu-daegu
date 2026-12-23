#!/bin/bash
# GPU 를 ComfyUI 와 나눠 쓰는 긴 작업용 (run_guarded.sh 와 같고, 감시만 gpu_share_guard.sh).
# 사용: bash run_shared_gpu.sh <기록 접두> <명령 ...>   → <접두>.out (출력) · <접두>.guard (온도 · 양보 기록)
P=$1; shift
nice -n 10 "$@" > "$P.out" 2>&1 &
PID=$!
echo "$PID" > "$P.pid"
bash "$(dirname "$0")/gpu_share_guard.sh" $PID "$P.guard" &
wait $PID; RC=$?
sleep 10
echo "rc=$RC $(date +%T)" >> "$P.out"
tail -1 "$P.guard" >> "$P.out"
