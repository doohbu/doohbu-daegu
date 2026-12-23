#!/bin/bash
# VGGT-Ω 전체 실행의 점 고르기 시험 (내부 전용): 그래프 맞춤은 그대로, 깊이 신뢰도 분위만 바꿔 합친 점구름을 다시 뽑고
# 11절 MVS · V-World 벽 · COLMAP 벽과 견준다. VGGT 전체 실행도 같은 분위로 뽑는다. 결과 work/vggt_omega_full/sens/, 끝나면 sens/done
cd ~/lightlab/runs/streetview-recon
S=work/vggt_omega_full/sens; PY=~/apt-recon/venv/bin/python; SCENE=~/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json
mkdir -p $S; rm -f $S/done
for q in 60 50 30; do [ -f $S/vo_q$q.npz ] || nice -n 10 $PY -I tools/fuse_at_q.py work/vggt_omega_full 0.$q $S/vo_q$q.npz; done
for q in 50 30; do [ -f $S/vggt_q$q.npz ] || nice -n 10 $PY -I tools/fuse_at_q.py work/vggt_full 0.$q $S/vggt_q$q.npz; done
nice -n 10 $PY -I tools/full_mvs_compare.py $S/mvs_compare.json work/vggt_full:VGGT_q70 $S/vggt_q50.npz:VGGT_q50 $S/vggt_q30.npz:VGGT_q30 \
  work/vggt_omega_full:VGGT-Ω_q70 $S/vo_q60.npz:VGGT-Ω_q60 $S/vo_q50.npz:VGGT-Ω_q50 $S/vo_q30.npz:VGGT-Ω_q30
for f in vggt_q50 vggt_q30 vo_q60 vo_q50 vo_q30; do
  [ -f $S/${f}_facade.json ] || nice -n 10 $PY -I tools/facade_check.py $S/$f.npz work/vworld_outlines.json $SCENE $S/${f}_facade --title "$f" > $S/${f}_facade.out 2>&1
done
echo "끝 $(date '+%F %T')" | tee $S/done
