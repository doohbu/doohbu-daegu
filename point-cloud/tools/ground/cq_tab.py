"""판정에 띠를 붙인다. 사용: python -I cq_tab.py <key.npz> <judge.json> [--win <새 이긴 카메라 npy>]"""
import sys, json, numpy as np
k = np.load(sys.argv[1]); j = json.load(open(sys.argv[2])); n = np.arange(160); w = np.isin(n, j['wrong']); a = np.isin(n, j['ambiguous']); b = np.isin(n, j.get('blank', [])); B = k['band']; T = 0; o = {}
for q, nm in enumerate(('2.5-5', '5-8', '8-12', '12-18')): m = B == q; kp = m & ~b; o[nm] = dict(share=round(float(k['share'][q]), 3), n=int(kp.sum()), wrong=int((w & kp).sum()), ambiguous=int((a & kp).sum()), blank=int((b & m).sum())); T += k['share'][q] * (w & kp).sum() / max(kp.sum(), 1); print(nm, o[nm])
print('넓이로 무게를 준 틀린 칸 비율', round(float(T), 3), '8 m 안', round(float(sum(k['share'][q] * o[x]['wrong'] / max(o[x]['n'], 1) for q, x in ((0, '2.5-5'), (1, '5-8'))) / k['share'][:2].sum()), 3))
