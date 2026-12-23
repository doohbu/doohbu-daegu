#!/bin/bash
# 14절: 섞은 판 hyb_m (Depth Pro 2 미터, 위 · 아래는 15-10 DA3 채움) 을 SXE 둘레 19곳에 만들고, 15-10 도구로 정합 · 땅 맞춤 · 위에서 본 판까지. 끝나면 hyb19/chain.done.
# 사용: tmux new-session -d -s hyb19 "bash work/spot_lab/tools/hyb19_chain.sh 2>&1 | tee work/spot_lab/hyb19/chain.log"
cd /home/doohbu/lightlab/runs/streetview-recon
S=work/spot_lab/hyb19; PY=~/apt-recon/venv/bin/python
ELO=$($PY -I -c "import json;print(json.load(open('work/spot_lab/hyb/calib.json'))['e_low'])"); EHI=$($PY -I -c "import json;print(json.load(open('work/spot_lab/hyb/calib.json'))['e_high'])")
IDS=$(tr ',' ' ' < $S/ids.txt)
echo "$(date +%T) 시작 · 전환 $ELO / $EHI · 19곳 합치기"
faces() {   # faces <pano> <cpu 범위>
  local P=$1 C=$2 MP=5_zHRfaM17xovyoDA4qsuw
  [ -f $S/faces/$P/faces.json ] && return
  [ -f work/panos_all/$P/model.npz ] && MP=$P
  mkdir -p $S/faces/$P
  taskset -c $C $PY -I -W ignore work/spot_lab/tools/hybrid_faces.py work/spot_lab/hyb/views_eval/$P - $S/faces/$P --pose-npz work/spot_vo/vo/views_world.npz \
    --mask-root work/spot_vo --mesh-pano $MP --min-n 1 --abs metric --da3-faces work/spot_vo/faces/$P --e-low $ELO --e-high $EHI > $S/faces/$P/run.log 2>&1
  echo "$(date +%T) $P: $(tail -1 $S/faces/$P/run.log | cut -c1-120)"
}
set -- $IDS
while [ $# -gt 0 ]; do
  faces $1 0-7 & [ -n "$2" ] && faces $2 8-15 & [ -n "$3" ] && faces $3 16-23 & wait
  shift 3 2>/dev/null || shift $#
done
echo "$(date +%T) 정합 (판 A–F)"
[ -f $S/register/register.json ] || taskset -c 0-23 $PY -I -W ignore work/spot_lab/tools/hyb_register.py $S --min-n 1 > $S/register.out 2>&1
tail -3 $S/register.out | cut -c1-200
echo "$(date +%T) 위에서 본 판 B · 땅 맞춤"
[ -f $S/topdown_B/meta.json ] || $PY -I -W ignore tools/multi_topdown.py $S/register $S/topdown_B --var B > $S/topdown_B.out 2>&1
tail -2 $S/topdown_B.out | cut -c1-200
[ -f $S/register/ground_align.json ] || $PY -I -W ignore tools/ground_align.py $S/register $S/topdown_B --base B > $S/ground_align.out 2>&1
tail -2 $S/ground_align.out | cut -c1-200
echo "$(date +%T) 판 G 잣대"
taskset -c 0-23 $PY -I -W ignore work/spot_lab/tools/hyb_register.py $S --min-n 1 --add-var G > $S/register_g.out 2>&1
tail -2 $S/register_g.out | cut -c1-200
[ -f $S/topdown_G/meta.json ] || $PY -I -W ignore tools/multi_topdown.py $S/register $S/topdown_G --var G > $S/topdown_G.out 2>&1
tail -3 $S/topdown_G.out | cut -c1-200
touch $S/chain.done
echo "$(date +%T) 끝"
