#!/bin/bash
# 수집 전부 MVS (2026-11-09): work/sfm_allg 의 조각 → work/mvs_all. 설정은 11절 (work/mvs_full) 과 같다 (1600 px, 원본 6장, 공유 점 8).
# work/sfm_allg = 강건 손실 판 (work/sfm_allp) 큰 조각을 축척이 같은 덩어리로 나눠 덩어리마다 GPS 에 맞춘 것 (tools/split_rigid.py) + 원래 작은 조각.
# 11절과 다른 점 두 가지:
#  - 파노라마가 280곳 넘는 조각은 구역 (280곳 이하, tools/mvs_tiles.py) 으로 나눠 돌린다. 한 작업 폴더면 깊이 지도가 수백 GB 까지 쌓인다.
#  - 원본 짝은 두 카메라에서 본 각이 3° 이상인 공유 점으로 센다 (--min-angle 3). 같은 자리에서 날짜만 다른 사진은 시차가 없다.
# tmux 세션 sv-recon 의 mvs 창에서 돈다. GPU 는 ComfyUI 와 나눠 쓴다 (gpu_share_guard.sh: 큐에 작업이 있거나 CPU 90 °C 면 멈춤).
# 사용: bash tools/mvs_all_tmux.sh [조각 id,…]   (주지 않으면 SV_SFM/sparse 의 모든 조각) → 끝나면 <SV_MVS>/chain.done
cd ~/lightlab/runs/streetview-recon
export SV_SFM=${SV_SFM:-work/sfm_allg} SV_MVS=${SV_MVS:-work/mvs_all} SV_PANOS=work/panos_all
M=$SV_MVS; MAXT=280; mkdir -p $M; rm -f $M/chain.done
LIST=${1:-$(ls $SV_SFM/sparse | sort -n | tr '\n' ',')}
IDS=""
for k in $(echo "$LIST" | tr ',' ' '); do
  n=$(venv-mvs/bin/python -I -c "import pycolmap; r = pycolmap.Reconstruction('$SV_SFM/sparse/$k'); print(len({im.name.split('/')[1] for im in r.images.values() if im.has_pose}))")
  if [ "$n" -gt $MAXT ]; then
    [ -f $M/tiles_$k.json ] || venv-mvs/bin/python -I tools/mvs_tiles.py $SV_SFM $k $M --max $MAXT > $M/tiles_$k.out 2>&1 || { echo "구역 나누기 실패 $k $(date +%T)" | tee $M/chain.done; exit 1; }
    T=$(python3 -c "import json; print(','.join('${k}t%d' % t['tile'] for t in json.load(open('$M/tiles_$k.json'))['tiles']))")
  else
    T=$k
  fi
  IDS=${IDS:+$IDS,}$T
done
echo "조각 · 구역: $IDS ($(date +%T))" | tee -a $M/ids.log
bash tools/run_shared_gpu.sh $M/main venv-mvs/bin/python -I tools/mvs_full.py $IDS --src 6 --gpu 0 --min-angle 3
grep -q "^rc=0" $M/main.out || { echo "MVS 실패 $(date +%T)" | tee $M/chain.done; exit 1; }
bash tools/after_mvs_full.sh > $M/after.log 2>&1; rc=$?
echo "끝 rc=$rc $(date +%T)" | tee $M/chain.done
