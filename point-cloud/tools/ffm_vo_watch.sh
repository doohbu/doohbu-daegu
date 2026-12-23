#!/bin/bash
# VGGT-Ω 가중치 승인 기다림 → 받기 → ffm_tmux.sh (VGGT-Ω 판을 더 돌리고 모든 판을 다시 평가). 내부 전용.
# 사용자 "VGGT-omega 승인했어" (2026-11-11). HF 는 13:1x 에 "awaiting a review from the repo authors" 로 답했다.
# 30분마다 가중치 파일에 HEAD 요청을 한 번 보낸다 (토큰은 ~/token 에서 읽고 출력하지 않는다). 승인되면 vggt_omega_1b_512.pt (4.6 GB) 만 받는다.
# 멈추기: touch work/ffm/STOP_VO · 최대 7일. 끝나면 work/ffm/vo.done
# 사용: tmux 창에서 bash tools/ffm_vo_watch.sh
cd ~/lightlab/runs/streetview-recon
M=work/ffm; VO=weights/VGGT-Omega/vggt_omega_1b_512.pt
rm -f $M/vo.done
end=$(( $(date +%s) + 7 * 24 * 3600 ))
while [ ! -f $VO ]; do
  if [ -f $M/STOP_VO ]; then echo "STOP_VO → 끝 $(date '+%F %T')" | tee $M/vo.done; exit 0; fi
  if [ "$(date +%s)" -gt $end ]; then echo "7일 지남 → 끝 $(date '+%F %T')" | tee $M/vo.done; exit 0; fi
  st=$(HF_TOKEN="$(cat ~/token)" venv-ff/bin/python -I - 2>/dev/null <<'EOF'
import huggingface_hub as h
try:
    h.get_hf_file_metadata(h.hf_hub_url('facebook/VGGT-Omega', 'vggt_omega_1b_512.pt'))
    print('ok')
except Exception as e:
    r = getattr(e, 'response', None)
    print('wait', getattr(r, 'status_code', type(e).__name__), (r.headers.get('X-Error-Message', '') if r is not None else '')[:80])
EOF
)
  echo "$(date '+%F %T') 접근 확인: $st"
  if [ "${st%% *}" = ok ]; then
    if HF_TOKEN="$(cat ~/token)" HF_HUB_DISABLE_PROGRESS_BARS=1 venv-ff/bin/python -I -c "
from huggingface_hub import hf_hub_download
for f in ['LICENSE.txt', 'vggt_omega_1b_512.pt']:
    hf_hub_download('facebook/VGGT-Omega', f, local_dir='weights/VGGT-Omega')
print('받음')"; then
      break
    fi
    echo "받기 실패 → 30분 뒤 다시"
  fi
  sleep 1800
done
echo "VGGT-Ω 가중치 있음 → 시험 $(date '+%F %T')"
# 앞선 사슬 (ffm) 이 돌고 있으면 끝날 때까지 기다린다
while tmux has-session -t ffm 2>/dev/null && [ ! -f $M/chain.done ]; do sleep 60; done
bash tools/ffm_tmux.sh
echo "VGGT-Ω 시험 끝 $(date '+%F %T'): $(cat $M/chain.done)" | tee $M/vo.done
