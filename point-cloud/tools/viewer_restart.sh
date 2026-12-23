#!/bin/bash
# 뷰어 서버 다시 띄우기: PID 파일의 프로세스를 끄고, 8793 이 비면 분리 실행, 실제 python PID 를 적는다.
# 2026-11-10: 준비 기다림 60 → 180초 (그날 띄우기가 60초를 넘겨 PID 파일이 빈 채로 끝났다)
# 2026-11-11: 띄우기 전에 기록을 비운다 (옛 기록의 '뷰어 준비' 줄을 읽고 바로 끝나 PID 파일이 빈 채로 끝났다)
cd ~/lightlab/runs/streetview-recon
PIDF=work/viewer/serve-8793.pid
[ -f $PIDF ] && kill $(cat $PIDF) 2>/dev/null
for i in $(seq 1 20); do ss -ltn | grep -q ":8793 " || break; sleep 0.5; done
ss -ltn | grep -q ":8793 " && { echo "8793 이 아직 쓰이는 중 — 멈춤"; exit 1; }
: > work/viewer/serve-8793.log
setsid bash -c 'cd ~/lightlab/runs/streetview-recon && exec venv/bin/python -I tools/viewer.py --host 0.0.0.0 --port 8793 > work/viewer/serve-8793.log 2>&1 < /dev/null' &
for i in $(seq 1 180); do grep -q "뷰어 준비" work/viewer/serve-8793.log 2>/dev/null && break; sleep 1; done
P=$(ss -ltnp 2>/dev/null | grep ":8793 " | sed 's/.*pid=\([0-9]*\).*/\1/'); echo $P > $PIDF
tail -1 work/viewer/serve-8793.log; echo "pid $P"; curl -s -o /dev/null -w "HTTP %{http_code}\n" http://127.0.0.1:8793/
