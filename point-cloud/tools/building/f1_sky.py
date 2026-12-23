"""윗선: 벽 평면을 위에서 내려오며 처음 하늘이 아닌 높이. SAM 하늘 판(daegu-pilot, 읽기만). f1_sky.py <동> <자세> <면> <요철> <출력> [거리 최소]"""
from c2_sweep import *; SD = '/mnt/hdd/recon/site2/depth/sky_mask/'
def sky(p, q, W):
    D = ((W - np.array(q[1:4])) @ RW(q).T).reshape(-1, 3); m = np.abs(D).argmax(1); f = np.where(m == 2, np.where(D[:, 2] > 0, 4, 5), np.where(m == 1, np.where(D[:, 1] > 0, 0, 2), np.where(D[:, 0] > 0, 1, 3))); o = np.zeros(len(D), np.uint8)
    for i in np.unique(f): k = np.flatnonzero(f == i); E = D[k] @ AN[i][1].T; g = cv2.imread(SD + p + '/skyshare_' + AN[i][0] + '.png', 0); o[k] = g[np.clip(E[:, 1] / E[:, 2] * 1024 + 1024, 0, 2047).astype(int), np.clip(E[:, 0] / E[:, 2] * 1024 + 1024, 0, 2047).astype(int)]
    return o.reshape(W.shape[:2])
if __name__ == '__main__':
    k, pp, f, rl, out = sys.argv[1:6]; dm = float(sys.argv[6]) if len(sys.argv) > 6 else 22; P = load_poses(pp); r = np.load(rl); c, t, n = side(k, f); S = r['S'][::2]; d = r['dfit'][::2]; Z = np.arange(60, 34, -.05); W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d[None, :, None]; W[..., 2] = Z[:, None]; T, I = [], []
    for sp, dp, p in choose(k, P, f, np.median(d), 'all', S[0], S[-1]):
        if dp < dm or not os.path.exists(SD + p): continue
        g = sky(p, P[p], W) < 128; run = cv2.erode(g.astype(np.uint8), np.ones((9, 1), np.uint8), anchor=(0, 0)); z = np.where(run.any(0), Z[run.argmax(0)], np.nan); z[np.abs(S - sp) > 1.3 * dp] = np.nan; T.append(z); I.append((p, round(float(sp)), round(float(dp)), bool(held(p))))
    T = np.array(T); np.savez(out, S=S, T=T, ids=np.array([i[0] for i in I]), held=np.array([i[3] for i in I])); print(k, f, I)
    for a in json.load(open(f'../work/panels_{k}_{f}.json')):
        m = (S > a['s0'] + .25) & (S < a['s1'] - .25)
        if m.sum() < 4: continue
        v = np.nanmedian(T[:, m], 1); v = v[np.isfinite(v)]; print('%.1f–%.1f' % (a['s0'], a['s1']), '윗선', np.round(v, 1).tolist(), '중앙 %.2f 폭(80%%) %.2f' % (np.median(v), np.subtract(*np.percentile(v, [90, 10]))) if len(v) else '')
