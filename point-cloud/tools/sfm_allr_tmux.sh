#!/bin/bash
# 수집 전부 SfM 네 번째 (2026-11-09 23시 40분): 강건 손실 판 (work/sfm_allp) 큰 조각을 축척이 같은 덩어리로 나눈 뒤 (tools/split_rigid.py → work/sfm_allg),
# 덩어리에 못 든 파노라마 (work/sfm_allr/ids.txt, 항공 뺌) 만 같은 database 로 다시 짓는다. 사전값은 강건 손실 (sfm_allp 와 같음).
# tmux 세션 sv-recon 에서 돈다. 끝나면 work/sfm_allr/chain.done 을 쓴다.
cd ~/lightlab/runs/streetview-recon
SF=work/sfm_allr; IDX=/home/doohbu/lightlab/runs/streetview/all-index.csv
[ -s $SF/ids.txt ] || { echo "ids.txt 없음 $(date +%T)" | tee $SF/chain.done; exit 1; }
rm -f $SF/chain.done
[ -f $SF/database.db ] || cp work/sfm_allp/database.db $SF/database.db
for f in rig.done set_prior_z.json; do [ -f $SF/$f ] || cp work/sfm_allp/$f $SF/$f; done
COMMON="--panos work/panos_all --index $IDX --out $SF --pair-radius 30 --prune-angle 100 --top-radius 20 --threads 12 --gpu --air-pairs --resume"
bash tools/run_guarded.sh $SF/run2 taskset -c 0-11 venv-mvs/bin/python -I tools/sfm_rig.py $COMMON --map-only --use-prior --prior-loss cauchy --ids "$(cat $SF/ids.txt)"
grep -q "^rc=0" $SF/run2.out || { echo "지도 실패 $(date +%T)" | tee $SF/chain.done; exit 1; }
# 사전값 z 를 이 폴더 stats.json 의 sel 순서로 다시 쓴다 (split_rigid · eval 이 zip(sel, prior_z) 로 읽는다)
$HOME/apt-recon/venv/bin/python -I - <<'PY'
import json, numpy as np
full = json.load(open('work/sfm_allp/stats.json'))['sel']; z = np.load('work/sfm_allp/database.db.prior_z.npy')
m = {s['pid']: v for s, v in zip(full, z)}
sub = json.load(open('work/sfm_allr/stats.json'))['sel']
np.save('work/sfm_allr/database.db.prior_z.npy', np.array([m[s['pid']] for s in sub]))
print('사전값 z', len(sub))
PY
SV_SFM=$SF bash tools/after_sfm_all.sh > $SF/after.log 2>&1; rc=$?
echo "끝 rc=$rc $(date +%T)" | tee $SF/chain.done
