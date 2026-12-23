"""벽 단면 그림: 한 벽 (동 + 변) 둘레 점의 '윤곽에서의 부호 거리 × 높이' 를 근거마다 작은 그림으로. 형상만.
사용: ~/apt-recon/venv/bin/python -I fig_slab.py <out.png> <동> <facade.json (벽 자리)> 이름=점.npz …"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import figstyle as S
import matplotlib.pyplot as plt
S.setup()
out, tw, fj = sys.argv[1:4]; items = [a.split('=', 1) for a in sys.argv[4:]]
f = json.load(open(fj))
seg = max([s for s in f['segments'] if s['tower'] == tw], key=lambda s: s['len_m'])
m = np.array(seg['mid']); n = np.array(seg['n_dir']); u = np.array([-n[1], n[0]]); L = seg['len_m']
fig, axs = plt.subplots(1, len(items), figsize=(3.2 * len(items), 5.2), sharey=True)
rng = np.random.default_rng(0)
for ax, (name, fp) in zip(np.atleast_1d(axs), items):
    P = np.load(fp)['P'].astype(np.float64)
    rel = P[:, :2] - m; al = rel @ u; d = rel @ n
    mk = (np.abs(al) < min(10, L / 2 - 1)) & (d > -6) & (d < 6)
    Q = P[mk]; dd = d[mk]
    if len(Q) > 60000:
        ix = rng.choice(len(Q), 60000, replace=False); Q = Q[ix]; dd = dd[ix]
    z0 = np.percentile(Q[:, 2], 2) if len(Q) else 0
    ax.scatter(dd, Q[:, 2] - z0, s=0.3, color=S.CAT[0], alpha=0.5, linewidths=0, rasterized=True)
    ax.axvline(0, color=S.INK2, lw=1)
    face = dd[(Q[:, 2] - z0 > 10) & (Q[:, 2] - z0 < 40)]
    if len(face):
        h, e = np.histogram(face, bins=np.arange(-6, 6.25, 0.25)); mode = e[np.argmax(np.convolve(h, np.ones(4) / 4, 'same'))] + 0.125
        mad = np.median(np.abs(face[np.abs(face - mode) < 2] - mode))
        ax.set_title(f'{name}\n점 {mk.sum():,} · 입면 {mode:+.2f} m · 퍼짐 {mad:.2f} m', fontsize=8.5)
    ax.set_xlabel('V-World 윤곽에서 (m, 밖 +)'); ax.set_xlim(-6, 6); ax.set_ylim(-4, 48)
np.atleast_1d(axs)[0].set_ylabel('높이 (m, 구역 아래 2 % 기준)')
fig.suptitle(f'{tw}동 가장 긴 벽 (길이 {L:.0f} m) 가운데 20 m 단면 — 근거마다', fontsize=10)
plt.tight_layout(); plt.savefig(out, dpi=130); print('저장', out)
