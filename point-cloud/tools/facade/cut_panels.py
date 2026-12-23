"""접힌 벽 그림을 판 id 마다 잘라 0–1 UV 에 맞는 PNG 로 낸다. 사용: python -I cut_panels.py <면 json> <그림 폴더> <이름> <out> <뺄 id,…>"""
import json, os, sys, cv2, numpy as np
fj, D, NM, OUT, NO = sys.argv[1:6]; F = json.load(open(fj)); os.makedirs(OUT, exist_ok=True); idx = {}
for f, d in F.items():
    A = cv2.imread(f'{D}/{NM}_{f}.png', -1); J = json.load(open(f'{D}/{NM}_{f}.json')); r = J['m_per_px']; T = J['top_m']; px = np.load(f'{D}/{NM}_{f}_px.npy')
    for k, i in enumerate(d['ids']):
        x0, x1, _, cap = d['tab'][k]; h0, h1 = d['zb'][k] - d['gz'], d['zt'][k] - d['gz']
        if i in NO.split(','): idx[i] = dict(made=False, reason='품질 실패, 비움'); continue
        H, W = int(round((h1 - h0) / r)), int(round((x1 - x0) / r)); o = np.zeros((H, W, 4), np.uint8); y0 = int(round((T - h1) / r)); c0 = int(round(x0 / r)); s = A[max(0, y0):y0 + H, c0:c0 + W]; o[max(0, -y0):max(0, -y0) + s.shape[0], :s.shape[1]] = s; cv2.imwrite(f'{OUT}/{i}.png', o); n = np.arange(H) < H - 3 / r; q = px[int(max(0, T - h1) / .25):, int(x0 / .25):max(int(x0 / .25) + 1, int(x1 / .25))]
        idx[i] = dict(made=True, file=i + '.png', status=d['status'][k], m_per_px=[round((x1 - x0) / W, 5), round((h1 - h0) / H, 5)], filled_above_3m=round(float((o[n][..., 3] > 0).mean()), 3), source_px_m=round(float(np.median(q)), 3))
json.dump(idx, open(f'{OUT}/index.json', 'w'), ensure_ascii=False, indent=1); print({k: (v.get('filled_above_3m'), v.get('status')) if v['made'] else '비움' for k, v in idx.items()})
