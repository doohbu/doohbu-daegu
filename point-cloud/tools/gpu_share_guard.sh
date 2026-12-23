#!/bin/bash
# 과열 · ComfyUI 양보 멈춤 (thermal_guard.sh 에 ComfyUI 큐 확인을 더한 것).
# 5 초마다 CPU 온도 (x86_pkg_temp) 와 ComfyUI (127.0.0.1:8189) 큐를 본다. 큐에는 아무것도 넣지 않는다.
#  - CPU 90 °C 이상이면 멈추고, 75 °C 아래로 식을 때까지 기다린다.
#  - ComfyUI 에 실행 · 대기 작업이 있으면 멈추고, 큐가 비면 다시 돌린다 (GPU 를 웹 화면 생성에 양보).
#  - ComfyUI 가 꺼져 있으면 (응답 없음) 양보할 것이 없다고 본다.
# 멈춤 = SIGSTOP (GPU 메모리는 잡은 채로 계산만 멈춘다), 재개 = SIGCONT.
# 사용: bash gpu_share_guard.sh <pid> <기록 파일>   (대상이 끝나면 최고 온도 · 양보 횟수를 적고 끝난다)
PID=$1; LOG=$2
Z=""
for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type 2>/dev/null)" = x86_pkg_temp ] && Z=$z && break; done
paused=0; hot=0; yields=0
trap '[ "$paused" = 1 ] && kill -CONT $PID 2>/dev/null' EXIT
echo "$(date +%T) 시작 pid $PID (멈춤: CPU 90 °C 이상 또는 ComfyUI 작업 있음, 재개: 75 °C 아래이고 큐 빔)" >> "$LOG"
comfy_busy() {
  curl -s -m 3 http://127.0.0.1:8189/queue 2>/dev/null | python3 -c '
import json, sys
try:
    q = json.load(sys.stdin); print(len(q["queue_running"]) + len(q["queue_pending"]))
except Exception:
    print(0)'
}
n=0
while kill -0 $PID 2>/dev/null; do
  t=0; [ -n "$Z" ] && t=$(( $(cat $Z/temp) / 1000 ))
  [ "$t" -ge 90 ] && hot=1
  [ "$hot" = 1 ] && [ "$t" -le 75 ] && hot=0
  q=$(comfy_busy)
  want=0; why=""
  [ "$hot" = 1 ] && want=1 && why="CPU $t °C"
  [ "${q:-0}" -gt 0 ] && want=1 && why="$why ComfyUI $q 개"
  if [ "$want" = 1 ] && [ "$paused" = 0 ]; then
    kill -STOP $PID; paused=1; echo "$(date +%T) PAUSE ($why)" >> "$LOG"
    [ "${q:-0}" -gt 0 ] && yields=$((yields + 1))
  elif [ "$want" = 0 ] && [ "$paused" = 1 ]; then
    kill -CONT $PID; paused=0; echo "$(date +%T) RESUME (CPU $t °C, 큐 빔)" >> "$LOG"
  fi
  # 온도는 30 초마다만 적는다 (긴 작업에서 기록이 커지지 않게)
  [ $((n % 6)) = 0 ] && echo "$(date +%T) $t" >> "$LOG"
  n=$((n + 1)); sleep 5
done
awk '$2 ~ /^[0-9]+$/ {k++; s+=$2; if ($2>m) m=$2} END {printf "끝: 최고 %d °C · 평균 %.1f °C (%d 회)", m, (k? s/k:0), k}' "$LOG" >> "$LOG"
echo " · ComfyUI 양보 $yields 번" >> "$LOG"
