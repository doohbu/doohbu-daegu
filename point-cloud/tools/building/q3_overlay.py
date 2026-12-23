"""안 쓴 사진 위에 형상의 모서리 선. q2_overlay.py <동> <자세> <출력>"""
from e1_ortho import *; from v1_front import color; k, pp, out = sys.argv[1:4]; SK = sys.argv[4:]; P = load_poses(pp); D = json.load(open(B + 'walls.json'))['towers'][k]; T = []
for f, hw in (('S', 1.25),):
    c, t, n = side(k, f); C = [q for q in choose(k, P, f, float(np.median([-((np.array(a['corners'][0][:2]) - side(k, 'S')[0]) @ -side(k, 'S')[2]) for a in D['walls'] if a['kind'] == 'panel' and a['face'] == 'S'])), 'held', -40, 40) if q[1] > (30 if f == 'S' else 25)]; C = [q for q in C if q[2][:4] not in SK] or C; sp, dp, p = min(C, key=lambda q: abs(q[0] - 0)); q = P[p]; az = math.atan2(-n[0], -n[1]); fw = np.array([math.sin(az), math.cos(az), 0]); rt = np.array([math.cos(az), -math.sin(az), 0]); sc = 620; x = np.arange(-hw, hw, 1 / sc); y = np.arange(1.75, -.12, -1 / sc); X, Y = np.meshgrid(x, y); W = (X[..., None] * rt + fw + Y[..., None] * np.array([0, 0, 1.])).reshape(-1, 3); I = color(p, W @ RW(q).T).reshape(X.shape + (3,)).clip(0, 255).astype('uint8')[:, :, ::-1].copy(); C0 = np.array(q[1:4])
    for a in D['walls']:
        if a['face'] != f and a['kind'] != 'end': continue
        if np.dot(np.array(a['normal'][:2]), n) < .5: continue
        v = np.array(a['corners']) - C0; zf = v @ fw; pt = np.stack([(v @ rt / zf + hw) * sc, (1.75 - v[:, 2] / zf) * sc], 1); col = (0, 220, 0) if a['status'] == 'measured' else (0, 140, 255); cv2.polylines(I, [np.round(pt * 8).astype(np.int32)], True, col, 1, cv2.LINE_AA, 3)
    cv2.putText(I, f'{k} {f} held {p[:8]} d{dp:.0f}  green=measured orange=uncertain', (10, 20), 0, .6, (255, 0, 255), 2); T.append(I)
cv2.imwrite(out, np.vstack(T)); print([t.shape for t in T])
