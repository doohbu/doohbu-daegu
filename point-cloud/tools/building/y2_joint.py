"""꺾임 자리: 앞으로 나온 판의 깊이에서 편 사진의 세로 모서리. y2_joint.py <동> <자세> <출력 json> <그림> 이름:s:d …
사진마다 z 8–36 의 가로 변화를 행 중앙값으로 모아 (층마다 바뀌는 것은 지워진다) ±0.6 m 에서 가장 센 줄. 그림은 z 19–22, 90 px/m, 초록 = 읽은 줄"""
from e1_ortho import *; px = 60; HW = 1.1
def one(a):
    p, q, c, t, n, s0, d = a; S = np.arange(s0 - HW, s0 + HW, 1 / px); Z = np.arange(36, 8, -1 / 20); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; I = cv2.GaussianBlur(rgb((p, q, W)).astype(np.float32), (0, 0), 1.6, sigmaY=.01); g = np.gradient(I, axis=1); m = np.linalg.norm(np.median(g, 0), axis=1); ok = np.abs(S - s0) < .6; j = np.flatnonzero(ok)[m[ok].argmax()]; Z2 = np.arange(22, 19, -1 / px); W2 = np.zeros((len(Z2), len(S), 3)); W2[..., :2] = W[0, :, :2]; W2[..., 2] = Z2[:, None]; im = rgb((p, q, W2)).copy()
    return float(S[j]), float(m[j] / (np.median(m) + 1e-3)), im, S
if __name__ == '__main__':
    k, pp, out, fig = sys.argv[1:5]; P = load_poses(pp); c, t, n = side(k, 'S'); res = {}; rows = []
    with ProcessPoolExecutor(NW) as ex:
        for a in sys.argv[5:]:
            nm, s0, d = a.split(':'); s0, d = float(s0), float(d); C = sorted([q for q in choose(k, P, 'S', d, 'all', s0, s0) if abs(q[0] - s0) < .8 * q[1]], key=lambda q: abs(q[0] - s0) / q[1])[:10]; C = sorted(C, key=lambda q: q[0]); R_ = list(ex.map(one, [(p, P[p], c, t, n, s0, d) for _, _, p in C])); v = [r[0] for r in R_]; res[nm] = dict(expected=s0, d=d, ids=[p for *_, p in C], s=v, q=[r[1] for r in R_]); o, e = np.median(v[::2]) if v else np.nan, np.median(v[1::2]) if len(v) > 1 else np.nan; res[nm].update(odd=float(o), even=float(e), n=len(v)); print(nm, 'n%d 처음 %.2f 홀 %.2f 짝 %.2f 차 %.2f 폭(10–90) %.2f' % (len(v), s0, o, e, abs(o - e), np.subtract(*np.percentile(v, [90, 10])) if v else np.nan), np.round(v, 2).tolist()); r = []
            for (sp, dp, p), (x, qq, im, S) in zip(C, R_):
                X = int((x - S[0]) * px); cv2.line(im, (X, 0), (X, 40), (0, 220, 0), 1); cv2.line(im, (X, 150), (X, 180), (0, 220, 0), 1); cv2.putText(im, f'{p[:4]}{"h" if held(p) else ""} {(sp-s0)/dp:+.1f}', (3, 145), 0, .38, (255, 0, 255), 1); r.append(cv2.copyMakeBorder(im, 0, 3, 0, 3, 0))
            r += [np.zeros((183, len(S) + 3, 3), np.uint8)] * (10 - len(r)); row = np.hstack([x[:183, :135] for x in r]); cv2.putText(row, nm, (3, 14), 0, .5, (0, 0, 255), 2); rows.append(row)
    cv2.imwrite(fig, np.vstack(rows)); json.dump(res, open(out, 'w'))
