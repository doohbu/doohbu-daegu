"""북쪽 꺾임: 앞으로 나온 판의 깊이에서 편 사진의 세로 모서리, 사진 한 장씩 (잰 쪽만). n4_edge.py <출력 json> <그림> 이름:s:d …  y2_joint 와 같은 셈"""
from nlib import *; import y2_joint as Y
if __name__ == '__main__':
    out, fig = sys.argv[1:3]; res = {}; rows = []
    with ProcessPoolExecutor(NW) as ex:
        for a in sys.argv[3:]:
            nm, s0, d = a.split(':'); s0, d = float(s0), float(d); C = sorted(sorted(cams(s0, s0, d), key=lambda q: abs(q[0] - s0) / q[1])[:12]); r = list(ex.map(Y.one, [(p, P[p], c, t, n, s0, d) for *_, p in C])); v = [x[0] for x in r]; o, e = np.median(v[::2]), np.median(v[1::2]); res[nm] = dict(expected=s0, d=d, ids=[q[2] for q in C], s=v, odd=float(o), even=float(e), med=float(np.median(v)), n=len(v)); print(nm, 'n%d 처음 %.2f 중앙 %.2f 홀짝 차 %.2f 폭 %.2f' % (len(v), s0, np.median(v), abs(o - e), np.subtract(*np.percentile(v, [90, 10]))), np.round(v, 2).tolist(), flush=True); T = []
            for (sp, dp, p), (x, qq, im, S) in zip(C, r):
                X = int((x - S[0]) * Y.px); [cv2.line(im, (X, y), (X, y + 30), (0, 220, 0), 1) for y in (0, 75, 150)]; cv2.putText(im, f'{p[:4]} {(sp-s0)/dp:+.1f}', (3, 140), 0, .4, (255, 0, 255), 1); T.append(cv2.copyMakeBorder(im[:180, :132], 0, 3, 0, 3, 0))
            T += [np.zeros((183, 135, 3), np.uint8)] * (12 - len(T)); w = np.hstack(T); cv2.putText(w, nm, (3, 14), 0, .5, (0, 0, 255), 2); rows.append(w)
    cv2.imwrite(fig, np.vstack(rows)); json.dump(res, open(out, 'w'), indent=1)
