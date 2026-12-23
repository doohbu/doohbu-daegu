"""보고서 그림 (12절): 두 MVS 판의 점 덮임을 위에서 본 형상만으로 견준다 (사진 색 없음).
사용: ~/apt-recon/venv/bin/python -I tools/fig_mvs_coverage.py <A 점 npz> <B 점 npz 들 (쉼표)> <동 윤곽 json> <그림 png> <수치 json> [--names A,B]
- 점 npz 는 P (n×3, v5 지역 좌표 m) 를 담는다. 여러 파일이면 모두 합친다.
  11절은 work/viewer/mvs_full.npz (588만 점 전부, 맞춘 조각은 맞춘 자리), 12절은 work/mvs_all/m<조각>.npz (2,370만 점 전부, 모두 GPS 자리) 를 쓴다.
- 지도: 1 m 칸마다 점 수 (log10) 를 파랑 한 색조로 칠한다. 검정 선 = V-World 동 윤곽, 숫자 = 동 번호.
- 동 둘레 덮임: 윤곽 변을 0.5 m 마다 표본으로 잡는다.
  - 표본에서 수평 2.5 m 안의 점 가운데, 그 점들의 높이 5 분위보다 6 m 넘게 위인 점이 500개 이상이면 '덮임' 이다.
  - 땅 점만 있는 곳은 덮이지 않은 것으로 센다. 6 m 는 층 간격을 재는 높이 창 (벽 앞 땅 위 6–36 m, 11절) 의 아래 끝이다.
  - 동마다 덮인 표본의 비율을 적는다. 윤곽 고리가 여럿이면 (안뜰 등) 모두 센다.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.spatial import cKDTree
import figstyle as S
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

a_p, b_ps, ol_p, out_png, out_json = sys.argv[1:6]
names = sys.argv[sys.argv.index('--names') + 1].split(',') if '--names' in sys.argv else ['A', 'B']
STEP, R, DZ, KMIN = 0.5, 2.5, 6.0, 500   # R 2.5 m: 벽 입면 자리 − 윤곽의 |차| 는 중앙 0.9–1.1 m, 2 m 안 72–86 % 다 (11 · 12절)
X0, X1, Y0, Y1 = -300.0, 205.0, -250.0, 215.0


def load(ps):
    return np.concatenate([np.load(p)['P'].astype(np.float32) for p in ps.split(',')])


def samples(ring):
    r = np.asarray(ring, float); out = []
    for p, q in zip(r[:-1], r[1:]):
        n = max(int(np.linalg.norm(q - p) / STEP), 1)
        out.append(p + (q - p) * (np.arange(n) / n)[:, None])
    return np.concatenate(out)


def coverage(P, tree, S2):
    ok = np.zeros(len(S2), bool)
    for i, idx in enumerate(tree.query_ball_point(S2, R)):
        if len(idx) < KMIN:
            continue
        z = P[idx, 2]
        ok[i] = (z > np.percentile(z, 5) + DZ).sum() >= KMIN
    return ok


OL = json.load(open(ol_p))['towers']
towers = sorted(OL, key=lambda k: (not k.isdigit(), int(k) if k.isdigit() else 0, k))
res = {'rule': f'윤곽 변 {STEP} m 표본, 수평 {R} m 안 · 높이 5 분위 + {DZ} m 위 점 {KMIN}개 이상 = 덮임', 'runs': {}}
S.setup()
fig, axs = plt.subplots(1, 2, figsize=(12.6, 6.0))
H = []
for ax, nm, ps in zip(axs, names, (a_p, b_ps)):
    P = load(ps); m = (P[:, 0] > X0) & (P[:, 0] < X1) & (P[:, 1] > Y0) & (P[:, 1] < Y1)
    h, xe, ye = np.histogram2d(P[m, 0], P[m, 1], bins=[np.arange(X0, X1 + 1), np.arange(Y0, Y1 + 1)])
    H.append(h)
    tree = cKDTree(P[:, :2])
    per = {}
    for k in towers:
        S2 = np.concatenate([samples(r) for r in OL[k]['rings']])
        per[k] = round(float(coverage(P, tree, S2).mean()), 3)
    cov = [v for k, v in per.items() if k.isdigit() and k != '1']   # '1' 은 단지 밖 큰 건물 (윤곽 파일의 첫 줄)
    res['runs'][nm] = {'points': int(len(P)), 'cells_ge10': int((h >= 10).sum()), 'tower_perimeter_covered': per,
                       'towers_median': round(float(np.median(cov)), 3), 'towers_ge50pct': int(sum(v >= 0.5 for v in cov)), 'towers': len(cov)}
    print(nm, '점', f'{len(P):,}', '· 점 10개 이상 1 m 칸', f"{res['runs'][nm]['cells_ge10']:,}",
          '· 동 둘레 덮임 중앙', res['runs'][nm]['towers_median'], '· 50 % 이상 동', res['runs'][nm]['towers_ge50pct'], '/', len(cov))
vmax = max(float(h.max()) for h in H)
for ax, nm, h in zip(axs, names, H):
    im = ax.imshow(np.ma.masked_less(h.T, 1), origin='lower', extent=(X0, X1, Y0, Y1), cmap=S.SEQ, norm=LogNorm(1, vmax), interpolation='nearest')
    for k in towers:
        for r in OL[k]['rings']:
            r = np.asarray(r); ax.plot(r[:, 0], r[:, 1], color=S.INK, lw=0.7)
        if k.isdigit() and k != '1':
            c = np.asarray(OL[k]['rings'][0])[:-1].mean(0)
            ax.text(c[0], c[1], k, fontsize=6.5, ha='center', va='center', color=S.INK,
                    bbox=dict(boxstyle='round,pad=0.12', fc=S.SURFACE, ec='none', alpha=0.85))
    run = res['runs'][nm]
    ax.set_title(f"{nm}: 점 {run['points'] / 1e4:,.0f}만 개 · 동 둘레 덮임 중앙 {run['towers_median'] * 100:.0f} % "
                 f"(50 % 이상인 동 {run['towers_ge50pct']}/{run['towers']})", loc='left', fontsize=9.5)
    ax.set_aspect('equal'); ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1); ax.grid(False)
    ax.set_xlabel('x (동, m)'); ax.set_ylabel('y (북, m)')
cb = fig.colorbar(im, ax=axs, shrink=0.75, pad=0.015); cb.set_label('1 m 칸의 MVS 점 수 (로그)')
plt.savefig(out_png, dpi=140, bbox_inches='tight'); print('저장', out_png)
json.dump(res, open(out_json, 'w'), ensure_ascii=False, indent=1)
