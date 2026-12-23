"""층 줄: 남쪽 편 그림(잰 쪽) 의 세로 주기와 위상. 파노라마 세 무리로 따로"""
from e1_ortho import *
if __name__ == '__main__':
    k, pp, f = sys.argv[1:4]; P = load_poses(pp); r = np.load(f'../work/rl_{k}_{f}.npz'); R_ = []
    with ProcessPoolExecutor(NW) as ex:
        for g in ('0', '1', '2', 'fit'):
            im, S, Z, C = build(k, P, f, r['S'], r['dfit'], 6, 43, ex, g, 10); G = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(float); y = np.gradient(cv2.GaussianBlur(G, (0, 0), 1.5), axis=0); y = np.median(y[:, (S > S[0] + .06 * (S[-1] - S[0])) & (S < S[0] + (.8 if k == '203' else .94) * (S[-1] - S[0]))][:, ::4], 1); p = np.arange(2.3, 3.2, .002); A = np.array([np.exp(-2j * np.pi * Z / q) @ (y * np.hanning(len(y))) for q in p]); i = abs(A).argmax(); q = p[i]; ph = (np.angle(np.exp(2j * np.pi * Z / q) @ (y * np.hanning(len(y)))) / (2 * np.pi) * q) % q; pr = np.array([y[np.abs((Z - o + q / 2) % q - q / 2) < .04].mean() for o in np.arange(0, q, .02)]); lo = np.arange(0, q, .02)[pr.argmin()]; R_.append((g, q, lo)); print(g, '층 간격 %.3f' % q, '흰 띠 → 어두운 창으로 바뀌는 줄(가장 가파른 곳) z = %.2f + n·p' % lo)
    json.dump(dict(p=float(R_[-1][1]), z0=float(R_[-1][2]), groups=[(a, float(b), float(c)) for a, b, c in R_[:3]]), open(f'../work/floors_{k}.json', 'w'))
