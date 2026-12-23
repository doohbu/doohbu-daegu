"""조각별 MVS 점 (work/mvs_full/m<id>.npz, v5 좌표) 을 뷰어용 한 파일로. 겹친 조각은 그대로 겹쳐 둔다 (맞춤 차가 보이게).
사용: ~/apt-recon/venv/bin/python -I tools/mvs_full_merge.py [--max 8000000]
- 조각 0 에 맞춘 고침 (m<id>_reg.npz, frag_apply.py) 은 받아들여진 (register.json 의 accepted) 조각만 쓴다. 나머지는 GPS 로 둔 자리 그대로다.
- 결과: work/viewer/mvs_full.npz (P float32, C uint8, frag uint8 = 조각 번호, n_all = 줄이기 전 점 수). 많으면 고르게 무작위로 줄인다.
"""
import glob, json, os, re, sys
import numpy as np
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'work')
MX = int(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv else 8_000_000
M = os.path.abspath(os.environ.get('SV_MVS') or os.path.join(D, 'mvs_full'))   # SV_MVS (2026-11-09); 결과 이름은 work/viewer/<M 폴더 이름>.npz
rg = os.path.join(M, 'scale', 'register.json'); REG = json.load(open(rg))['fragments'] if os.path.exists(rg) else {}
Ps, Cs, Fs = [], [], []
for f in sorted(glob.glob(os.path.join(M, 'm*.npz'))):
    m = re.fullmatch(r'm(\d+)\.npz', os.path.basename(f))
    if not m:
        continue
    rf = f[:-4] + '_reg.npz'; use = os.path.exists(rf) and bool(REG.get(f'm{m.group(1)}', {}).get('accepted'))
    a = np.load(rf if use else f); Ps.append(a['P']); Cs.append(a['C']); Fs.append(np.full(len(a['P']), int(m.group(1)), np.uint8))
    print('조각', m.group(1), f'{len(a["P"]):,}', '(조각 0 에 맞춤)' if use else ('(GPS 자리 그대로)' if m.group(1) != '0' else ''))
P = np.concatenate(Ps); C = np.concatenate(Cs); F = np.concatenate(Fs); n = len(P)
if n > MX:
    k = np.sort(np.random.default_rng(0).choice(n, MX, replace=False)); P, C, F = P[k], C[k], F[k]
np.savez_compressed(os.path.join(D, 'viewer', os.path.basename(M) + '.npz'), P=P, C=C, frag=F, n_all=n)
print(f'모두 {n:,} → 뷰어 {len(P):,}')
