"""동마다 긴 두 면을 정면 원근으로 (앞면 고르기). v2_faces.py <출력> 동 …"""
from v1_front import *; from flib import frame
rows = []
for k in sys.argv[2:]:
    c, u, w = frame(k); r = V[k] - c; hw = np.ptp(r @ u) / 2; T = []
    for lab, n in (('S', -w), ('N', w)):
        f = (r @ n).max(); C = sorted([(abs((pos(p) - c) @ u) + .7 * abs((pos(p) - c) @ n - f - 32), p) for p in ROWS if 14 < (pos(p) - c) @ n - f < 55]); az = math.degrees(math.atan2(n[0], n[1])) % 360
        if not C: T.append(np.zeros((330, 520, 3), np.uint8)); continue
        p = C[0][1]; d = (pos(p) - c) @ n - f; x = min(1.35, (hw + 6) / d); s0 = (pos(p) - c) @ np.array([-n[1], n[0]]); I = Image.fromarray(view(p, pose0(p), az + 180, (-x - s0 / d, x - s0 / d), (-.12, 1.75), 180)); ImageDraw.Draw(I).text((4, 4), f'{k} {lab} az{az:.0f} d{d:.0f} n{len(C)}', fill=(255, 0, 255)); T.append(np.asarray(I))
    h = max(t.shape[0] for t in T); rows.append(np.hstack([np.pad(t, ((0, h - t.shape[0]), (0, 6), (0, 0))) for t in T])); print(k, '긴 축 길이 %.0f' % (2 * hw), 'u', u.round(2), 'w', w.round(2))
m = max(r.shape[1] for r in rows); Image.fromarray(np.vstack([np.pad(r, ((0, 6), (0, m - r.shape[1]), (0, 0))) for r in rows])).save(sys.argv[1])
