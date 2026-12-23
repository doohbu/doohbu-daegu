#!/bin/bash
# VGGT-Ω 전체 실행: 4–9절의 VGGT 전체 실행을 VGGT-Ω 로 다시 (내부 전용).
# 사용자 "VGGT-omega로 전부 돌려봐" (2026-11-11). 입력은 VGGT 전체 실행과 같다: 파노라마 365곳 · 덩어리 144개 (12뷰 · K=4 · 씨앗 15 m).
# 맞춤 · 그래프 · 대조는 VGGT 와 같은 도구 · 같은 설정이다. 결과 work/vggt_omega_full/, 끝나면 work/vggt_omega_full/chain.done
# 사용: tmux 창에서 bash tools/vo_full_tmux.sh   (다시 돌리면 끝난 추론은 건너뛴다)
cd ~/lightlab/runs/streetview-recon
D=work/vggt_omega_full; P=~/lightlab/runs/streetview/naver; SCENE=~/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json
V12=0:0,45:0,90:0,135:0,180:0,225:0,270:0,315:0,0:45,90:45,180:45,270:45
PY=~/apt-recon/venv/bin/python
mkdir -p $D; rm -f $D/chain.done
IDS=$($PY -I -c "import json; print(','.join(s['pid'] for s in json.load(open('work/vggt_full/chunks.json'))['sel']))")
step() { echo "== $1 $(date '+%F %T')"; }
# 1. 덩어리 추론 (GPU; 덩어리마다 ComfyUI 큐를 보고, gpu_share_guard 가 ComfyUI 작업에 양보한다)
if [ ! -f $D/chunk_143.npz ]; then
  while [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)" -gt 3000 ]; do echo "GPU 메모리 사용 중, 2분 기다림 $(date +%T)"; sleep 120; done
  step 추론
  bash tools/run_shared_gpu.sh $D/run venv-ff/bin/python -I tools/ffm_chunks.py --model vggt-omega --weights weights/VGGT-Omega/vggt_omega_1b_512.pt \
    --panos $P/panos --index $P/index.csv --ids $IDS --views $V12 --k 4 --seed-spacing 15 --out $D
  tail -3 $D/run.out
fi
[ -f $D/chunk_143.npz ] || { echo "추론이 끝나지 않음 → 멈춤" | tee $D/chain.done; exit 1; }
# 2. 덩어리마다 GPS 맞춤 (4절 수치; VGGT 의 align_raw70 과 같은 설정)
step 덩어리별맞춤
nice -n 10 $PY -I tools/vggt_align.py $D work/v5_scene.npz --conf-q 0.7 --max-depth 60 --tag raw70 > $D/align_raw70.out 2>&1; echo "rc=$?"
# 3. 덩어리 그래프 맞춤 + 합친 점구름 (5절; VGGT 와 같은 기본값)
step 그래프
nice -n 10 $PY -I tools/vggt_graph.py $D work/v5_scene.npz > $D/graph.out 2>&1; echo "rc=$?"; tail -5 $D/graph.out
# 4. 대조 (6 · 7 · 9절 + 11절 MVS)
step 대조
nice -n 10 $PY -I tools/reproj_check.py work/sfm_full/sparse/0 $D/views_world.npz $D/reproj_vs_colmap0.json --max-points 60000 > $D/reproj.out 2>&1; echo "재투영 rc=$?"
nice -n 10 $PY -I tools/pose_compare.py $D/views_world.npz work/sfm_full/aligned_0.npz $D/pose_vs_colmap0.json > $D/pose.out 2>&1; echo "자세 rc=$?"
nice -n 10 $PY -I tools/facade_check.py $D/fused_graph.npz work/vworld_outlines.json $SCENE $D/facade --title "VGGT-Omega full" > $D/facade.out 2>&1; echo "벽 rc=$?"
$PY -I tools/compare_walls.py figs/full_sfm_facade.json $D/facade.json COLMAP VGGT-Ω > $D/walls_vs_colmap.out 2>&1
$PY -I tools/compare_walls.py figs/full_vggt_facade.json $D/facade.json VGGT VGGT-Ω > $D/walls_vs_vggt.out 2>&1
nice -n 10 $PY -I tools/naver_mesh_check.py $P/panos $D/views_world.npz $D/fused_graph.npz $D/naver_mesh_check.json > $D/mesh.out 2>&1; echo "메시 rc=$?"
nice -n 10 $PY -I tools/range_ratio.py $P/panos $D/views_world.npz $D/fused_graph.npz $D/range_ratio.json > $D/range.out 2>&1; echo "거리 비 rc=$?"
nice -n 10 $PY -I tools/full_mvs_compare.py $D/mvs_compare.json work/vggt_full:VGGT $D:VGGT-Ω > $D/mvs_compare.out 2>&1; echo "MVS rc=$?"; cat $D/mvs_compare.out
# 5. 뷰어 자료 (뷰어는 다시 띄울 때 읽는다 · 띄우기는 접속이 없을 때 사람이 한다)
step 뷰어자료
# 16:56 첫 실행은 분위 0.7 (VGGT 와 같은 규칙) 이었다. 윗층이 크게 빠져 17:18 에 0.3 으로 다시 만들었다 (RESULT.md '점 고르기').
nice -n 10 venv/bin/python -I tools/viewer_prep.py --src vggt_omega_full --out-vggt vggt_omega_full.npz --only-vggt --conf-q 0.3 > $D/viewer_prep.out 2>&1; echo "rc=$?"; tail -2 $D/viewer_prep.out
echo "끝 $(date '+%F %T')" | tee $D/chain.done
