"""판 경계 다듬기. ① 탑: 하늘 윤곽이 난간+3.5 m 를 지나는 s (가까운 파노라마) ② 나머지: 편 그림에서 세로 경계가 가장 센 곳 (±0.8 m). m1_edges.py <동> <자세>"""
from e1_ortho import *
if __name__ == '__main__':
    k, pp = sys.argv[1:3]; P = load_poses(pp)
    z = np.load(f'../work/sky_{k}_S.npz'); S, T = z['S'], z['T']; c, t, n = side(k, 'S'); A = json.load(open(f'../work/panels_{k}_S.json')); tw = []
    for a in A:
        if not a.get('top') or a['top'] < 48: continue
        mid = (a['s0'] + a['s1']) / 2; L, R_, D_ = [], [], []
        for p, Tz in zip(z['ids'], T):
            sp = (np.array(P[str(p)][1:3]) - c) @ t; hi = (Tz > 47.5) & np.isfinite(Tz); i = np.argmin(abs(S - mid))
            if abs(sp - mid) > 45 or not hi[i]: continue
            l = i; r = i
            while l > 0 and hi[l - 1]: l -= 1
            while r < len(S) - 1 and hi[r + 1]: r += 1
            L.append((S[l], sp)); R_.append((S[r], sp)); D_.append(abs(sp - mid))
        if len(L) < 3: print('탑 %.1f: 하늘 판 있는 파노라마 %d장 — 경계 모름' % (mid, len(L))); continue
        q = np.argsort(D_)[:6]; L, R_ = [L[i] for i in q], [R_[i] for i in q]
        l = [x for x, sp in L if sp <= x + 1] or [x for x, _ in L]; r = [x for x, sp in R_ if sp >= x - 1] or [x for x, _ in R_]   # 옆벽이 안 보이는 쪽에서 본 값
        tw.append(dict(s0=float(np.median(l)), s1=float(np.median(r)), n0=len(l), n1=len(r), sp0=float(np.ptp(l)), sp1=float(np.ptp(r)), top=a['top'])); print('탑', '왼 %.2f (%d장, 폭 %.2f)' % (tw[-1]['s0'], len(l), tw[-1]['sp0']), '오른 %.2f (%d장, 폭 %.2f)' % (tw[-1]['s1'], len(r), tw[-1]['sp1']), '너비 %.2f' % (tw[-1]['s1'] - tw[-1]['s0']))
    json.dump(tw, open(f'../work/towers_{k}.json', 'w'))
    with ProcessPoolExecutor(NW) as ex:
        for f in 'SN':
            A = json.load(open(f'../work/panels_{k}_{f}.json')); r = np.load(f'../work/rl_{k}_{f}.npz'); im, S2, Z, C = build(k, P, f, r['S'], r['dfit'], -3, 54, ex, 'fit', 12); cv2.imwrite(f'../figs/ortho_{k}_{f}.png', mark(im, S2, Z)); G = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), 1.2).astype(float)[(Z > 10) & (Z < 40)]; g = np.median(np.abs(np.gradient(G, axis=1)), 0); E_ = []
            for a, b in zip(A[:-1], A[1:]):
                if not (a['known'] and b['known']): continue
                s = a['s1']; tt = [x for w in tw for x in (w['s0'], w['s1'])] if f == 'S' else []; near = [x for x in tt if abs(x - s) < 1.6]
                if near: e = min(near, key=lambda x: abs(x - s)); src = '하늘 윤곽'
                else: m = np.abs(S2 - s) < .8; e = float(S2[m][g[m].argmax()]); src = '편 사진의 세로 경계'
                a['s1'] = b['s0'] = float(e); a['edge_src'] = src; E_.append('%.1f→%.2f' % (s, e))
            json.dump(A, open(f'../work/panels_{k}_{f}_e.json', 'w'), indent=1); print(f, ' '.join(E_))
