"""2단계 판정: 규칙마다 띠별 틀린 칸 · 바른 칸 손실을 넓이 무게로 낸다. 사용: python -I cq_eval.py <cand 폴더> <key.npz> <judge.json> [--re <바뀐 칸 재판정 json {규칙: 번호 → W/A/O}>]"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from cq_apply import pick
z = np.load(sys.argv[1] + '/cand.npz'); z = {k: z[k] for k in z.files}; q = np.load(sys.argv[2]); J = json.load(open(sys.argv[3])); n = np.arange(160); lab = np.where(np.isin(n, J['wrong']), 'W', np.where(np.isin(n, J['ambiguous']), 'A', 'O')); re = {int(k): v for k, v in J.get('changed', {}).items()}; pos = np.searchsorted(z['idx'], q['idx']); sh = q['share']; bd = q['band']; Z = {k: (v[pos] if len(v) == len(z['idx']) else v) for k, v in z.items()}
for R in ('', '1', '12', '3', '123'):
    j, ok = pick(Z, R); L = lab.copy()
    for i in np.flatnonzero(ok & (j > 0)): L[i] = re.get(i, '?')
    row = []; tw = tl = tk = tw0 = to0 = 0
    for b in range(4):
        m = bd == b; k = m & ok; w = sh[b] / m.sum(); tw += w * (k & (L == 'W')).sum(); tk += w * k.sum(); tw0 += w * (m & (lab == 'W')).sum(); to0 += w * (m & (lab == 'O')).sum(); tl += w * ((m & (lab == 'O')) & (~ok | (L == 'W'))).sum(); row.append(f"{(k & (L == 'W')).sum()}+{(k & (L == 'A')).sum()}?/{k.sum()}")
    print(f'{R or "없음":4s} 띠별 틀림+애매/남음 {row} · 넓이 무게: 틀린 칸 {tw / tk:.3f} (전 {tw0:.3f}) · 틀린 칸 양 {tw / tw0:.2f}배 · 바른 칸 손실 {tl / to0:.3f} · 남은 넓이 {tk:.3f} · 미판정 {(L[ok] == "?").sum()}')
