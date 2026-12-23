import sys, numpy as np, cv2
T = []
for a in sys.argv[2:]:
    z = np.load(a); Q = np.nan_to_num(z['Q'], nan=0); S, d = z['S'], z['d']; q = np.clip(Q / .6, 0, 1); im = cv2.applyColorMap((q[::-1] * 255).astype(np.uint8), cv2.COLORMAP_INFERNO); im = cv2.resize(im, (int(len(S) * 1.0), len(d) * 5), interpolation=cv2.INTER_NEAREST); im = cv2.copyMakeBorder(im, 0, 16, 34, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    for x in range(int(np.ceil(S[0] / 5)) * 5, int(S[-1]) + 1, 5): X = 34 + int((x - S[0]) / .05); cv2.line(im, (X, 0), (X, im.shape[0] - 12), (120, 120, 120), 1); cv2.putText(im, str(x), (X + 2, im.shape[0] - 3), 0, .38, (0, 0, 0))
    for y in np.arange(np.ceil(d[0] * 2) / 2, d[-1], .5): Y = int((d[-1] - y) / .1 * 5) + 2; cv2.line(im, (28, Y), (34, Y), (0, 0, 255), 1); cv2.putText(im, f'{y:.1f}', (0, Y + 4), 0, .33, (0, 0, 255))
    cv2.putText(im, a.split('/')[-1], (60, 14), 0, .45, (0, 255, 0)); T.append(im)
w = max(t.shape[1] for t in T); cv2.imwrite(sys.argv[1], np.vstack([cv2.copyMakeBorder(t, 0, 6, 0, w - t.shape[1], cv2.BORDER_CONSTANT) for t in T]))
