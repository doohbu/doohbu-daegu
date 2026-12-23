import sys, numpy as np; import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
A = sys.argv[2:]; fig, ax = plt.subplots(len(A), 1, figsize=(24, 5.2 * len(A)), squeeze=False)
for a, x in zip(A, ax[:, 0]):
    z = np.load(a); S = z['S']; x.imshow(np.clip(np.nan_to_num(z['Qfit']), 0, .7), extent=(S[0], S[-1], z['ds'][0], z['ds'][-1]), origin='lower', aspect='auto', cmap='gray_r')
    for g, c in zip('012', ('tab:red', 'tab:green', 'tab:blue')): d = np.where(z['q' + g] > .25, z['d' + g], np.nan); x.plot(S, d, c=c, lw=1)
    d = np.where(z['qfit'] > .2, z['dfit'], np.nan); x.plot(S, d, 'k', lw=2, alpha=.6); x.set_xticks(np.arange(np.ceil(S[0]), S[-1], 2)); x.grid(alpha=.4); x.set_title(a.split('/')[-1]); x.set_ylim(np.nanpercentile(d, 1) - 1, np.nanpercentile(d, 99) + 1)
plt.tight_layout(); plt.savefig(sys.argv[1], dpi=62)
