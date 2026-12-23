"""8절: 파노라마 면 JPEG 의 품질 값 · 색 표본화 · 가는 무늬의 세기를 잰다. 사진은 내보내지 않고 숫자만 찍는다.

가는 무늬의 세기: 면 밝기의 지름 평균 파워 스펙트럼을 낮은 띠 (0.02–0.12 주기/화소) 의 거듭제곱 법칙으로
늘린 값과 견준다 (dB). 견줌 판은 같은 면을 1/2 · 3/4 로 줄였다가 다시 키운 사진이다 (그 크기보다 가는
세부가 없는 사진의 모습). 나이퀴스트는 0.5 주기/화소다.
사용: ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/pano_quality.py <pano_id> ...
"""
import sys, csv, numpy as np
from PIL import Image, JpegImagePlugin
ROOT = '/home/doohbu/lightlab/runs/streetview/'
rows = {r['pano_id']: r for r in csv.DictReader(open(ROOT + 'all-index.csv', encoding='utf-8'))}
STD_L = np.array([16,11,10,16,24,40,51,61,12,12,14,19,26,58,60,55,14,13,16,24,40,57,69,56,14,17,22,29,51,87,80,62,
 18,22,37,56,68,109,103,77,24,35,55,64,81,104,113,92,49,64,78,87,103,121,120,101,72,92,95,98,112,100,103,99], float)
FREQS = (0.20, 0.30, 0.40, 0.45)
SIDES = ('front', 'right', 'back', 'left')
def quality(q):
    """IJG 표준 밝기 표를 품질 값으로 늘린 표 가운데 가장 가까운 품질."""
    best = None
    for Q in range(1, 101):
        s = 5000 / Q if Q < 50 else 200 - 2 * Q
        t = np.clip(np.floor((STD_L * s + 50) / 100), 1, 255)
        e = np.abs(np.sort(t) - np.sort(np.array(q, float))).sum()
        if best is None or e < best[0]: best = (e, Q)
    return best[1]
def deficit(g):
    n = g.shape[0]; w = np.hanning(n); g = (g - g.mean()) * np.outer(w, w)
    P = np.abs(np.fft.fftshift(np.fft.fft2(g))) ** 2
    y, x = np.indices(P.shape); r = np.hypot(x - n / 2, y - n / 2) / n
    bins = np.linspace(0, 0.5, 101); idx = np.digitize(r.ravel(), bins)
    p = np.bincount(idx, P.ravel(), 102)[1:101] / np.maximum(np.bincount(idx, None, 102)[1:101], 1)
    f = (bins[:-1] + bins[1:]) / 2
    m = (f > 0.02) & (f < 0.12); a, b = np.polyfit(np.log(f[m]), np.log(p[m]), 1)
    return {fr: 10 * np.log10(p[np.argmin(abs(f - fr))] / np.exp(b + a * np.log(fr))) for fr in FREQS}
def reup(im, k):
    n = im.size[0]; s = int(round(n * k))
    return np.asarray(im.resize((s, s), Image.LANCZOS).resize((n, n), Image.BICUBIC), float)
side = {'원본': [], '3/4 키움': [], '1/2 키움': []}
for pid in sys.argv[1:]:
    r = rows[pid]; d = ROOT + r['폴더'] + '/'
    print(f"== {pid[:8]} {r['갈래']} {r['종류']} 3D={r['3D']} {r['촬영일시_네이버값'][:10]} 면 {r['면크기_px']}")
    for face in ('front', 'right', 'back', 'left', 'top', 'bottom'):
        im = Image.open(d + face + '.jpg'); L = im.convert('L')
        res = {'원본': deficit(np.asarray(L, float)), '3/4 키움': deficit(reup(L, 0.75)), '1/2 키움': deficit(reup(L, 0.5))}
        print(f"  {face:6s} Q≈{quality(im.quantization[0])} 표본화 {JpegImagePlugin.get_sampling(im)} | " +
              ' | '.join(k + ' ' + ' '.join(f"{fr:.2f}:{v:+.1f}" for fr, v in res[k].items()) for k in res))
        if face in SIDES:
            for k in res: side[k].append(res[k])
print(f"\n== 옆면 {len(side['원본'])}장 요약 (거듭제곱 법칙 대비 dB, 중앙 [최소 – 최대])")
for k, lst in side.items():
    print(f"  {k:7s} " + '  '.join(f"{fr:.2f}: {np.median([x[fr] for x in lst]):+.1f} [{min(x[fr] for x in lst):+.1f} – {max(x[fr] for x in lst):+.1f}]" for fr in FREQS))
for k in ('3/4 키움', '1/2 키움'):
    print(f"  원본 − {k}: " + '  '.join(f"{fr:.2f}: {np.median([a[fr] - b[fr] for a, b in zip(side['원본'], side[k])]):+.1f} dB [{min(a[fr] - b[fr] for a, b in zip(side['원본'], side[k])):+.1f} – {max(a[fr] - b[fr] for a, b in zip(side['원본'], side[k])):+.1f}]" for fr in FREQS))
