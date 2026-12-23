#!/bin/bash
# 15-10절 뒤처리 (CPU): 정합 · 잣대 → 판 A 위에서 본 뷰 (파노라마별 땅 판) → 땅 맞춤 (판 G) → G 를 더해 잣대 다시
#   → 판마다 위에서 본 뷰 (땅 판 밀림) → 그림 · 뷰어 점 · 14절 '30' 원 대조 (내부 전용).
# 사용: bash tools/spot_vo_after.sh   (tools/spot_vo_tmux.sh 가 끝난 뒤, work/spot_vo/chain.done). 약 25분.
cd ~/lightlab/runs/streetview-recon
D=work/spot_vo; PY=~/apt-recon/venv/bin/python
export OMP_NUM_THREADS=8
# SKIP_REG=1 이면 첫 정합 (판 A–F · ICP, 약 11분) 을 건너뛴다 (그 결과는 이 사슬의 다른 단계에 따라 바뀌지 않는다)
[ "$SKIP_REG" = 1 ] || { nice -n 10 $PY -I -W ignore tools/spot_register.py $D > $D/register.out 2>&1; echo "정합 rc=$? $(date +%T)"; }
nice -n 10 $PY -I -W ignore tools/multi_topdown.py $D/register $D/topdown_A --var A --keep > $D/topdown_A.out 2>&1; echo "위에서 본 뷰 A rc=$? $(date +%T)"
nice -n 10 $PY -I tools/ground_align.py $D/register $D/topdown_A > $D/ground_align.out 2>&1; echo "땅 맞춤 rc=$? $(date +%T)"
nice -n 10 $PY -I -W ignore tools/spot_register.py $D --add-var G > $D/register_g.out 2>&1; echo "정합 (G 더함) rc=$? $(date +%T)"
for v in G E F C; do
  nice -n 10 $PY -I -W ignore tools/multi_topdown.py $D/register $D/topdown_$v --var $v --keep > $D/topdown_$v.out 2>&1; echo "위에서 본 뷰 $v rc=$? $(date +%T)"
done
nice -n 10 $PY -I -W ignore tools/fig_register.py $D/register figs/fig_register_15_10.png --vars C,A,E,G > $D/fig_register.out 2>&1; echo "단면 그림 rc=$? $(date +%T)"
$PY -I -W ignore tools/fig_topdown.py shape $D/topdown_G figs/fig_topdown_15_10.png \
  --title '19곳 정합 (VGGT-Ω 자세 + 땅 맞춤) 위에서 본 형상 (2 cm 칸, 사진 색 없음). 검정 선 = 단지 동 윤곽 · 회색 선 = 둘레 건물 · 주황 원 = 카메라 (큰 원 SXE)' > /dev/null; echo "형상 그림 rc=$?"
for v in G A; do $PY -I -W ignore tools/fig_topdown.py photo $D/topdown_$v $D/topdown_$v/photo.jpg > /dev/null; done; echo "사진 색 그림 (내부) rc=$?"
for v in G A; do $PY -I -W ignore work/spot_SXE/topdown/marks_vs_section14.py $D/topdown_$v > $D/topdown_$v/marks_vs_section14.txt 2>&1; done; echo "14절 대조 rc=$?"
$PY -I tools/fused_points_level.py $D/register work/viewer/da3_vo_fused_SXE.npz --var G --max 4000000; echo "뷰어 점 rc=$?"
