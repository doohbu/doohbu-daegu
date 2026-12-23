"""보고서 그림: 단지 전체 MVS 로 잰 동별 층 간격 (수치만, 사진 없음).
사용: ~/apt-recon/venv/bin/python -I tools/fig_mvs_full.py work/mvs_full/summary.json figs/fig_mvs_full_floor.png [제목 앞부분]
- 동마다: 동 값 (파랑 점, 믿는 조각의 모든 벽을 모은 점 수 무게 중앙값) 과 90 % 구간 (파랑 세로 막대, 벽 3 m 토막 붓스트랩).
  쓴 벽의 봉우리가 모두 0.2 아래인 동 값은 속 빈 파랑 점이다 (봉우리 0.1–0.2 는 같은 점의 70 % 표본으로도 값이 갈린다).
- 오른쪽 옆: 벽별 값 (회색 점; 봉우리 0.2 이상은 채운 점, 0.1–0.2 는 속 빈 점). 한 동의 벽끼리 차가 붓스트랩 구간보다 크면 벽마다의 치우침이 있다는 뜻이다.
- 왼쪽 옆 (동 값이 없는 동은 가운데): 축척을 못 맞춘 조각의 동 값 (summary 의 floor_untrusted_by_fragment, 속 빈 네모) — 동 값에 넣지 않는다.
- 가로 점선 = v5 규칙 2.9 m, 옅은 띠 = 시험 구역 5동 (2.57–2.65 m, 10절); 둘 다 범례에 적는다 (점과 글자가 겹치지 않게). 세로축은 주기를 찾는 창 2.2–3.6 m 를 다 보인다.
- 층 간격을 못 잰 동은 x 축에 이름만 두고 점이 없다.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import figstyle as S
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
sm, out = sys.argv[1:3]
head = sys.argv[3] if len(sys.argv) > 3 else '동별 층 간격 — 단지 전체 MVS'   # 2026-11-10: 12절 그림은 '수집 전부 MVS' 로 부른다
d = json.load(open(sm)); T = d['towers']
names = sorted([k for k in T if k.isdigit()], key=int) + sorted([k for k in T if k.startswith('S')])
S.setup()
fig, ax = plt.subplots(figsize=(10.5, 4.8))
ax.axhspan(2.566, 2.645, color=S.CAT[0], alpha=0.10, lw=0)
ax.axhline(2.9, color=S.INK2, lw=1.2, ls=(0, (4, 3)))
x = np.arange(len(names)); got = 0; un = 0; ci = 0; weak = 0; wt = 0
for i, k in enumerate(names):
    v = T[k]
    pu = list(v.get('floor_untrusted_by_fragment', {}).values())
    if pu:
        ax.scatter(np.full(len(pu), i - 0.24 if v.get('floor_m') else i), pu, s=18, marker='s', facecolor='none', edgecolor=S.NEUTRAL, linewidth=1.0, zorder=3); un += len(pu)
    wd = [w for w in v.get('floor_walls_detail', []) if w['used']]
    st = [w['period_m'] for w in wd if w['peak_ac'] >= 0.2]; wk = [w['period_m'] for w in wd if w['peak_ac'] < 0.2]
    if st:
        ax.scatter(np.full(len(st), i + 0.24), st, s=14, color=S.NEUTRAL, zorder=3, lw=0)
    if wk:
        ax.scatter(np.full(len(wk), i + 0.24), wk, s=14, facecolor='none', edgecolor=S.NEUTRAL, linewidth=0.9, zorder=3); weak += len(wk)
    if not v.get('floor_m'):
        continue
    got += 1
    if v.get('floor_ci90'):
        lo, hi = v['floor_ci90']; ci += 1
        ax.plot([i, i], [lo, hi], color=S.CAT[0], lw=1.6, zorder=3, solid_capstyle='round')
    if (v.get('floor_peak_max') or 0) >= 0.2:
        ax.scatter([i], [v['floor_m']], s=46, color=S.CAT[0], zorder=4, edgecolor=S.SURFACE, linewidth=1.5)
    else:                                   # 쓴 벽의 봉우리가 모두 0.2 아래 = 약한 동 값
        ax.scatter([i], [v['floor_m']], s=46, facecolor=S.SURFACE, edgecolor=S.CAT[0], linewidth=1.6, zorder=4); wt += 1
ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8)
ax.set_xlim(-0.7, len(names) - 0.3); ax.set_ylim(2.15, 3.65)
ax.set_ylabel('층 간격 (m)'); ax.set_xlabel('동 (S = 이웃 상도현대, 대장 높이 있음)')
fa = d.get('floor_all', {})
nt = fa.get('towers', 0)                    # 단지 동 (이웃 S 동은 중앙값에서 뺀다)
title = f"{head} (단지 {nt}개 동"
if fa.get('median_m'):
    title += f" 중앙값 {fa['median_m']:.2f} m" + (f", 90 % {fa['median_ci90'][0]:.2f}–{fa['median_ci90'][1]:.2f}" if fa.get('median_ci90') else '')
if got > nt:
    title += f"; 이웃 동 {got - nt}개는 따로"
ax.set_title(title + ')', loc='left')
h = [Line2D([], [], marker='o', ls='-' if ci else '', color=S.CAT[0], ms=7, lw=1.6, label='동 값 · 90 % 구간 (벽 3 m 토막 붓스트랩)' if ci else '동 값'),
     Line2D([], [], marker='o', ls='', color=S.NEUTRAL, ms=4, label='벽별 값 (봉우리 0.2 이상)')]
if wt:
    h.append(Line2D([], [], marker='o', ls='', markerfacecolor=S.SURFACE, markeredgecolor=S.CAT[0], ms=7, mew=1.6, label='동 값 (쓴 벽 봉우리 모두 0.2 아래)'))
if weak:
    h.append(Line2D([], [], marker='o', ls='', markerfacecolor='none', markeredgecolor=S.NEUTRAL, ms=4.5, label='벽별 값 (봉우리 0.1–0.2)'))
if un:
    h.append(Line2D([], [], marker='s', ls='', markerfacecolor='none', markeredgecolor=S.NEUTRAL, ms=4.5, label='축척 못 맞춘 조각 (동 값에 안 넣음)'))
h += [Line2D([], [], ls=(0, (4, 3)), color=S.INK2, lw=1.2, label='v5 규칙 2.9 m'),
      Patch(facecolor=S.CAT[0], alpha=0.10, lw=0, label='시험 구역 5동 2.57–2.65 m (10절)')]
# 범례는 그림 아래에 둔다 (2026-11-10: 12절에서 113동 값 3.51 m 가 그림 안 범례에 가렸다)
ax.legend(handles=h, loc='upper center', bbox_to_anchor=(0.5, -0.16), fontsize=8, ncol=4, frameon=False)
plt.tight_layout(); plt.savefig(out, dpi=140, bbox_inches='tight'); print('저장', out)
