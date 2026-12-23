"""틀린 칸 표본 그림. 사용: python -I cq_sheet.py <자세> <판> <사진> <out 접두> --seed 0 [--rgb <땅 그림>] [--win <이긴 카메라 npy>] [--only <번호 목록>]
번호 순서는 섞여 있고 띠는 <out>_key.npz 에만 적는다 (판정 뒤에 연다)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cq import *
from PIL import ImageDraw
s = Site(*sys.argv[1:4]); out = sys.argv[4]; h = s.h; W0 = h['win_g']; yy, xx = np.mgrid[:s.NY, :s.NX]; X, Y = s.x0 + (xx + .5) * s.H, s.y1 - (yy + .5) * s.H; ok = h['inside'] & (h['state'] == 1) & (W0 >= 0); d = np.full(W0.shape, np.nan); d[ok] = np.hypot(X[ok] - s.C[W0[ok], 0], Y[ok] - s.C[W0[ok], 1]); B = [(2.5, 5), (5, 8), (8, 12), (12, 18.1)]; r = np.random.default_rng(arg('--seed', 0))
idx = np.concatenate([r.choice(np.flatnonzero(ok & (d >= a) & (d < b)), 40, replace=False) for a, b in B]); band = np.repeat(np.arange(4), 40); o = r.permutation(160); idx, band = idx[o], band[o]; np.savez(out + '_key.npz', idx=idx, band=band, share=np.array([(ok & (d >= a) & (d < b)).sum() for a, b in B]) / ok.sum())
win = np.load(arg('--win', '')) if '--win' in sys.argv else W0; g = Image.open(arg('--rgb', s.plate + '/ground_rgb.png')); bg = Image.new('RGB', g.size, (255, 0, 255)); bg.paste(g, (0, 0), g); L = [int(v) for v in arg('--only', '').split(',') if v] or list(range(160)); S, nc = 132, 10
for a in range(0, len(L), 80):
    M = L[a:a + 80]; im = Image.new('RGB', (nc * (2 * S + 6), (len(M) + nc - 1) // nc * (S + 4)))
    for q, n in enumerate(M):
        y, x = divmod(int(idx[n]), s.NX); A = bg.crop((2 * x - 29, 2 * y - 29, 2 * x + 31, 2 * y + 31)).resize((S, S), 0); w = int(win[y, x]); Bm = Image.new('RGB', (S, S), (255, 0, 255))
        if w >= 0: f, u, v = s.proj(w, np.array([[X[y, x], Y[y, x], h['ground_z'][y, x]]])); u, v = int(u[0]), int(v[0]); Bm = s.img(w, f[0]).crop((u - 60, v - 60, u + 61, v + 61)).resize((S, S))
        for t in (A, Bm): D = ImageDraw.Draw(t); D.ellipse((S / 2 - 5, S / 2 - 5, S / 2 + 5, S / 2 + 5), outline=(255, 0, 0))
        ImageDraw.Draw(A).text((2, 1), str(n), fill=(255, 255, 0)); px, py = q % nc * (2 * S + 6), q // nc * (S + 4); im.paste(A, (px, py)); im.paste(Bm, (px + S, py))
    im.save(f'{out}_{a // 80}.jpg', quality=91)
