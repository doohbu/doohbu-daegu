"""frag_register.py 의 고침 (축척 · 방향 · 자리) 을 조각 MVS 점과 파노라마 자리에 적용하고, 벽 · 높이 · 층 간격 점검을 다시 돌린다.
사용: ~/apt-recon/venv/bin/python -I tools/frag_apply.py <register.json> [<조각 id> …] [--all]   (id 를 안 주면 json 의 모든 조각, 받아들인 고침만; --all 이면 거절된 고침도)
- 입력: work/mvs_full/m<id>.npz (P, C 색) · m<id>_check.npz (P, C = 파노라마 자리). json 의 조각 이름은 'm<id>'.
- 결과: m<id>_reg.npz · m<id>_reg_check.npz, check/m<id>_reg_facade.json (+ .png) · check/m<id>_reg_floor.json.
"""
import json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.abspath(os.path.join(HERE, '..', 'work')); M = os.path.abspath(os.environ.get('SV_MVS') or os.path.join(D, 'mvs_full'))   # SV_MVS (2026-11-09)
V5 = '/home/doohbu/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json'
reg = json.load(open(sys.argv[1]))['fragments']
ids = [x for x in sys.argv[2:] if not x.startswith('--')] or [k[1:] for k in reg]
for mid in ids:
    r = reg.get(f'm{mid}')
    if not r or not r.get('pairs'):
        print(f'조각 {mid}: 고침 없음, 건너뜀'); continue
    if not r.get('accepted') and '--all' not in sys.argv:          # 받아들이지 않은 고침은 쓰이지 않으니 만들지 않는다 (--all 이면 비교용으로 만든다)
        print(f'조각 {mid}: 받아들이지 않음 ({" · ".join(r.get("reject_reasons", []))}), 건너뜀'); continue
    s, th, t, c = r['s'], np.radians(r['theta_deg']), np.array(r['t_m']), np.array(r['c'])
    Rz = np.array([[np.cos(th), -np.sin(th), 0], [np.sin(th), np.cos(th), 0], [0, 0, 1]])
    f = lambda X: (s * (np.asarray(X, np.float64) - c) @ Rz.T + c + t)
    a = np.load(os.path.join(M, f'm{mid}.npz')); b = np.load(os.path.join(M, f'm{mid}_check.npz'))
    np.savez_compressed(os.path.join(M, f'm{mid}_reg.npz'), P=f(a['P']).astype(np.float32), C=a['C'])
    np.savez_compressed(os.path.join(M, f'm{mid}_reg_check.npz'), P=f(b['P']).astype(np.float32), C=f(b['C']), track=b['track'])
    pre = os.path.join(M, 'check', f'm{mid}_reg_facade')
    r1 = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'facade_check.py'), os.path.join(M, f'm{mid}_reg_check.npz'), os.path.join(D, 'vworld_outlines.json'),
                         V5, pre, '--title', f'MVS fragment {mid} (registered to 0)'], capture_output=True, text=True)
    r2 = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'floor_period.py'), os.path.join(M, f'm{mid}_reg_check.npz'), pre + '.json',
                         os.path.join(M, 'check', f'm{mid}_reg_floor.json'), '--max-points', '6000000', '--boot', '200'], capture_output=True, text=True)
    print(f'조각 {mid}: s {s:.4f} θ {r["theta_deg"]:.2f}° t {np.round(t, 2).tolist()} → 점검 rc {r1.returncode}/{r2.returncode}')
    for line in r2.stdout.strip().splitlines():
        print('   ', line[:160])
