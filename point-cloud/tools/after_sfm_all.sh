#!/bin/bash
# 수집 전부 SfM (work/sfm_all, 2026-11-09) 뒤 점검. CPU 만 쓴다 (nice 10).
#  1) 조각마다 중력 + GPS 수평 닮음 맞춤 (eval_sfm.py) → 2) 조각 합치기 · 입면 점검 → 3) 가장 큰 조각의 메시 축척 → 4) 조각 표 (묶음별 틀 수 · GPS 차 · 수평).
# 사용: bash tools/after_sfm_all.sh   (다른 SfM 폴더는 SV_SFM=work/sfm_allp 처럼 준다)
set -e
cd ~/lightlab/runs/streetview-recon
PY="nice -n 10 $HOME/apt-recon/venv/bin/python -I"; S=~/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json; SF=${SV_SFM:-work/sfm_all}; N=work/panos_all
TAG=$(basename "$SF")
for m in $(ls $SF/sparse); do OMP_NUM_THREADS=4 $PY tools/eval_sfm.py $SF work/v5_scene.npz --model $m > $SF/eval_$m.out 2>&1 || echo "eval $m 실패"; done
$PY tools/merge_sfm.py $SF $SF/merged.npz --min-frames 5 --max-gps 3.0 | tail -3
$PY tools/facade_check.py $SF/merged.npz work/vworld_outlines.json $S figs/${TAG}_facade --title "COLMAP $TAG" 2>/dev/null | head -1
BIG=$(python3 -c "
import json, glob
e = [json.load(open(f)) for f in glob.glob('$SF/eval_*.json')]
print(max(e, key=lambda x: x['frames_registered_front'])['model_id'])")
echo "가장 큰 조각: $BIG"
OMP_NUM_THREADS=4 $PY tools/range_ratio_sfm.py $N $SF $BIG $SF/range_ratio_colmap$BIG.json | tail -1
$HOME/apt-recon/venv/bin/python -I - "$SF" <<'PY'
import json, glob, sys, collections, numpy as np
sf = sys.argv[1]; st = json.load(open(f'{sf}/stats.json')); sel = {s['pid']: s for s in st['sel']}
rows = []; seen = collections.Counter()
for f in glob.glob(f'{sf}/eval_*.json'):
    e = json.load(open(f)); m = e['model_id']; pids = [str(p) for p in np.load(f'{sf}/aligned_{m}.npz')['pano_pids']]
    seen.update(pids)
    b = collections.Counter(sel[p]['bundle'] for p in pids)
    rows.append((e['frames_registered_front'], m, dict(b), e['gps_residual_m']['median'], e['leveling_deg']['median'], e['mean_reproj_px']))
rows.sort(key=lambda r: -r[0])
tot = collections.Counter(s['bundle'] for s in st['sel']); got = collections.Counter(sel[p]['bundle'] for p in seen)
print('묶음별 붙은 곳 (서로 다른 파노라마):', {k: f'{got[k]}/{tot[k]}' for k in tot}, '모두', f'{len(seen)}/{len(sel)}')
print('조각 | 틀 | 묶음 | GPS 차 중앙 m | 수평 중앙 ° | 재투영 px')
for r in rows:
    print(r[1], '|', r[0], '|', r[2], '|', r[3], '|', r[4], '|', r[5])
json.dump({'models': [dict(zip(['frames', 'model', 'bundles', 'gps_median_m', 'leveling_median_deg', 'reproj_px'], r)) for r in rows],
           'registered_by_bundle': {k: [got[k], tot[k]] for k in tot}, 'registered': [len(seen), len(sel)]},
          open(f'{sf}/models_table.json', 'w'), ensure_ascii=False, indent=1)
PY
