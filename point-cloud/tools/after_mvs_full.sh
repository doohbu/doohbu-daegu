#!/bin/bash
# 단지 전체 MVS (mvs_full.py) 뒤 분석을 차례로: 작은 조각을 조각 0 에 맞추기 → 고친 점검 → 단지 하나로 합친 점검 (조각 0 + 받아들인 조각) → 모으기 → 그림 → 뷰어 파일.
# 사용: bash tools/after_mvs_full.sh   (CPU 만 쓴다)
set -e
cd "${ROOT:-$HOME/lightlab/runs/streetview-recon}"   # ROOT = 시험용 사본 자리 (기본은 이 폴더)
PY=~/apt-recon/venv/bin/python
# 2026-11-09: 수집 전부 판은 SV_MVS=work/mvs_all SV_SFM=work/sfm_all SV_PANOS=work/panos_all 로 돌린다 (기본은 옛 판 그대로).
MV=${SV_MVS:-work/mvs_full}; TAG=$(basename "$MV"); export SV_MVS="$MV"
mkdir -p $MV/scale $MV/check work/viewer figs
S=/home/doohbu/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json
ARGS=""
for f in $MV/m*.npz; do
  b=$(basename "$f" .npz)
  [[ $b =~ ^m[0-9]+$ ]] && [ "$b" != m0 ] && ARGS="$ARGS $b=$f"
done
SF=${SV_SFM:-work/sfm_full}; PN=${SV_PANOS:-$HOME/lightlab/runs/streetview/naver/panos}
echo "== -1) 작은 조각의 메시 축척 (없을 때만; 2026-11-09 더함, 옛 판은 손으로 만들었다)"
for f in $MV/m*.npz; do
  b=$(basename "$f" .npz); [[ $b =~ ^m[0-9]+$ ]] && [ "$b" != m0 ] || continue
  [ -f $MV/scale/range_ratio_${b#m}.json ] || OMP_NUM_THREADS=4 nice -n 10 $PY -I tools/range_ratio_sfm.py $PN $SF ${b#m} $MV/scale/range_ratio_${b#m}.json | tail -1
done
echo "== 0) 조각마다 층 간격을 붓스트랩 (벽 3 m 토막 200번) 과 함께 다시 (mvs_full.py 는 붓스트랩 없이 잰다; 값은 같다)"
for f in $MV/m*_check.npz; do
  b=$(basename "$f" _check.npz); [[ $b =~ ^m[0-9]+$ ]] || continue
  [ -f $MV/check/${b}_facade.json ] || continue
  echo "-- $b"; nice -n 10 $PY -I tools/floor_period.py "$f" $MV/check/${b}_facade.json $MV/check/${b}_floor.json --max-points 6000000 --boot 200 | tail -12
done
echo "== 1) 조각 0 에 맞추기:$ARGS"
nice -n 10 $PY -I tools/frag_register.py $MV/m0.npz $MV/scale/register.json $ARGS
echo "== 2) 고친 점으로 다시 점검"
nice -n 10 $PY -I tools/frag_apply.py $MV/scale/register.json
echo "== 3) 단지 하나로 합친 점검 (조각 0 + 맞춘 조각)"
$PY -I - <<'EOF'
import glob, json, os, re, numpy as np
MV = os.environ['SV_MVS']
REG = json.load(open(f'{MV}/scale/register.json'))['fragments']
P, C, used = [], [], []
for f in sorted(glob.glob(f'{MV}/m*_check.npz')):
    m = re.fullmatch(r'm(\d+)_check\.npz', os.path.basename(f))
    if not m:
        continue
    k = m.group(1); rf = f.replace('_check.npz', '_reg_check.npz')
    if k != '0' and not (REG.get(f'm{k}', {}).get('accepted') and os.path.exists(rf)):
        continue                      # 축척을 못 맞춘 조각은 합친 점검에 넣지 않는다
    a = np.load(f if k == '0' else rf); P.append(a['P']); C.append(a['C']); used.append(k)
np.savez_compressed(f'{MV}/all_check.npz', P=np.concatenate(P), C=np.concatenate(C), track=np.full(sum(len(p) for p in P), 3, np.int16))
print('합친 조각', used, '점', sum(len(p) for p in P), '파노라마', sum(len(c) for c in C))
EOF
nice -n 10 $PY -I tools/facade_check.py $MV/all_check.npz work/vworld_outlines.json $S figs/${TAG}_facade --title "MVS whole complex" --max-points 8000000 | head -3
nice -n 10 $PY -I tools/floor_period.py $MV/all_check.npz figs/${TAG}_facade.json $MV/floor_all.json --max-points 8000000 --boot 200 | tail -30
echo "== 4) 모으기 · 그림 · 뷰어 파일"
$PY -I tools/mvs_full_summary.py | tail -32
$PY -I tools/local_scale.py $MV/check/m0_floor.json $MV/local_scale_m0.json | tail -16
$PY -I tools/fig_mvs_full.py $MV/summary.json figs/fig_${TAG}_floor.png
$PY -I tools/mvs_full_merge.py
echo "== 끝"
