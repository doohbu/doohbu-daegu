"""15-8절: 사진 면 (2048×2048) 해상도의 깊이를 사진과 화소 단위로 견준다 (내부 전용 그림은 사진이 들어간다).
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/fig_face_depth.py <mode> …
- edges <out.json> <pano> name=src …                        : 옆면 넷 (앞 · 오른쪽 · 뒤 · 왼쪽) 에서 깊이 경계가 사진 경계와 몇 화소 안에 있는지 잰다.
- photo <out.jpg> <pano> <면> <x0,y0,size> name=src …        : 내부용. 사진 조각 | 판마다 깊이 조각 / 판마다 사진 + 깊이 경계 (모두 1:1 화소).
- depth <out.png> <pano> <면> <x0,y0,size> name=src …        : 보고서용. 판마다 깊이 조각만 (사진 없음, 같은 확대, 차 · 사람 자리는 모든 판에서 비움).
src: depth_to_faces.py 의 out 폴더 (depth_<면>.npy) 또는 da3_spot_rays.py 의 rgbd.npz (등장방형, 면 화소마다 가장 가까운 광선을 읽는다).
깊이 경계 [규칙]: 로그 깊이의 이웃 화소 차 (가로 · 세로 중 큰 것) > 0.1. 하늘 · 표본 없음 (NaN) 과 닿은 화소는 뺀다.
사진 경계 [규칙]: 밝기 Sobel 크기의 그 면 상위 10 %.
수치: 깊이 경계 화소 가운데 사진 경계가 k 화소 (k = 0, 1, 2, 4) 안에 있는 비율 (정밀도). 높을수록 깊이 경계가 사진 경계 자리에 있다.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
import cube

HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}
mode = sys.argv[1]


FACE_KO = {'front': '앞', 'right': '오른쪽', 'back': '뒤', 'left': '왼쪽', 'top': '위', 'bottom': '아래'}


def face_depth(src, pano, face, box=None, blank_ignore=False):
    """그 면 (또는 box = (x0, y0, size) 조각) 의 z 깊이 (m). 하늘 · 표본 없음은 NaN. blank_ignore 면 차 · 사람 자리도 NaN (rgbd.npz 판과 같게)."""
    if os.path.isdir(src):
        d = np.load(os.path.join(src, f'depth_{face}.npy'))
        m = np.asarray(Image.open(os.path.join(src, f'mask_{face}.png')))
        d = d.copy(); d[(m == 1) | (m == 3) | ((m == 2) & blank_ignore)] = np.nan
        if box:
            x0, y0, s = box; d = d[y0:y0 + s, x0:x0 + s]
        return d
    z = np.load(src); er = z['depth']; GH, GW = er.shape
    FN = Image.open(os.path.join(R0, 'work', 'panos_all', pano, face + '.jpg')).size[0]
    x0, y0, s = box if box else (0, 0, FN)
    fj, fi = np.meshgrid(np.arange(x0, x0 + s) + 0.5, np.arange(y0, y0 + s) + 0.5)
    ray = np.stack([(fj - FN / 2) / (FN / 2), (fi - FN / 2) / (FN / 2), np.ones_like(fj)], -1).reshape(-1, 3)
    nrm = np.linalg.norm(ray, axis=1); dp = (ray @ FR[face]) / nrm[:, None]
    yy = np.degrees(np.arctan2(dp[:, 0], dp[:, 1])); pp = np.degrees(np.arcsin(np.clip(dp[:, 2], -1, 1)))
    gx = np.clip(((yy + 180) / 360 * GW).astype(int), 0, GW - 1); gy = np.clip(((90 - pp) / 180 * GH).astype(int), 0, GH - 1)
    return (er[gy, gx] / nrm).reshape(s, s).astype(np.float32)


def photo(pano, face, box=None):
    im = np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pano, face + '.jpg')).convert('RGB'))
    if box:
        x0, y0, s = box; im = im[y0:y0 + s, x0:x0 + s]
    return im


def depth_edges(d):
    ld = np.log(d)
    gx = np.zeros_like(ld); gy = np.zeros_like(ld)
    gx[:, :-1] = np.abs(ld[:, 1:] - ld[:, :-1]); gy[:-1] = np.abs(ld[1:] - ld[:-1])
    g = np.fmax(gx, gy)
    bad = ~np.isfinite(ld); bad = ndimage.binary_dilation(bad, iterations=1)
    return (g > 0.1) & ~bad & np.isfinite(g), bad


def photo_edges(im, q=90):
    gr = im.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    mag = np.hypot(ndimage.sobel(gr, 1), ndimage.sobel(gr, 0))
    return mag >= np.percentile(mag, q)


def srcs(args):
    return [a.split('=', 1) for a in args]


def font(sz):
    try:
        return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', sz)
    except Exception:
        return ImageFont.load_default()


def label(im, txt, sz=22):
    dr = ImageDraw.Draw(im); f = font(sz); bb = dr.textbbox((10, 8), txt, font=f)
    dr.rectangle((bb[0] - 6, bb[1] - 4, bb[2] + 6, bb[3] + 4), fill=(0, 0, 0)); dr.text((10, 8), txt, fill=(255, 255, 255), font=f)
    return im


SEQ = ['#cde2fb', '#86b6ef', '#3987e5', '#1c5cab', '#0d366b']        # figstyle.SEQ (파랑 한 색조, 짙을수록 가깝다)


def colorize(d, lo, hi):
    from matplotlib.colors import LinearSegmentedColormap
    cm = LinearSegmentedColormap.from_list('seq_blue', SEQ)
    inv = 1.0 / d; t = np.clip((inv - lo) / max(1e-9, hi - lo), 0, 1)
    rgb = (cm(t)[..., :3] * 255).astype(np.uint8)
    rgb[~np.isfinite(d)] = (252, 252, 251)
    return rgb


if mode == 'edges':
    out, pano = sys.argv[2], sys.argv[3]; S_ = srcs(sys.argv[4:])
    res = {}
    for name, src in S_:
        per = {}
        tot = np.zeros(4); cnt = 0
        for face in ('front', 'right', 'back', 'left'):
            d = face_depth(src, pano, face); de, bad = depth_edges(d); pe = photo_edges(photo(pano, face))
            dist = ndimage.distance_transform_edt(~pe)
            dd = dist[de]
            prec = [float((dd <= k).mean()) for k in (0, 1, 2, 4)]
            per[face] = dict(depth_edge_px=int(de.sum()), precision_0_1_2_4px=[round(p, 3) for p in prec])
            tot += np.array([(dd <= k).sum() for k in (0, 1, 2, 4)]); cnt += len(dd)
        res[name] = dict(src=src, faces=per, depth_edge_px=int(cnt), precision_0_1_2_4px=[round(float(x / max(1, cnt)), 3) for x in tot])
        print(name, json.dumps(res[name]['precision_0_1_2_4px']), res[name]['depth_edge_px'], flush=True)
    json.dump(dict(pano=pano, rule=dict(depth_edge='|Δ log d| > 0.1', photo_edge='Sobel 상위 10 %'), versions=res), open(out, 'w'), ensure_ascii=False, indent=1)

elif mode in ('photo', 'depth'):
    out, pano, face = sys.argv[2], sys.argv[3], sys.argv[4]
    box = tuple(int(x) for x in sys.argv[5].split(',')); S_ = srcs(sys.argv[6:])
    ds = [face_depth(src, pano, face, box, blank_ignore=(mode == 'depth')) for _, src in S_]
    ref = 1.0 / ds[-1][np.isfinite(ds[-1])]
    lo, hi = np.percentile(ref, 2), np.percentile(ref, 98)
    s = box[2]; gap = 8
    if mode == 'photo':
        ph = photo(pano, face, box); pe = None
        tiles1 = [label(Image.fromarray(ph), '원래 사진 (1:1 화소)')] + [label(Image.fromarray(colorize(d, lo, hi)), f'깊이: {n}') for (n, _), d in zip(S_, ds)]
        tiles2 = [label(Image.fromarray(ph), '사진 (1:1 화소)')]
        for (n, _), d in zip(S_, ds):
            de, _ = depth_edges(d)
            ov = (ph.astype(np.float32) * 0.55).astype(np.uint8); ov[de] = (255, 214, 0)
            tiles2.append(label(Image.fromarray(ov), f'깊이 경계 (노랑): {n}'))
        W = len(tiles1) * s + (len(tiles1) - 1) * gap
        canvas = Image.new('RGB', (W, 2 * s + gap), (255, 255, 255))
        for k, t in enumerate(tiles1):
            canvas.paste(t, (k * (s + gap), 0))
        for k, t in enumerate(tiles2):
            canvas.paste(t, (k * (s + gap), s + gap))
        canvas.save(out, quality=92)
    else:
        import figstyle as FS
        import matplotlib.pyplot as plt
        FS.setup()
        fig, axs = plt.subplots(1, len(ds), figsize=(3.3 * len(ds), 3.6))
        for ax, (n, _), d in zip(np.atleast_1d(axs), S_, ds):
            ax.imshow(colorize(d, lo, hi), interpolation='nearest'); ax.set_title(n, fontsize=9); ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
            for sp in ax.spines.values():
                sp.set_visible(False)
        fig.suptitle(f'같은 사진 면 조각 ({FACE_KO[face]} 면, {s}×{s} 화소) 의 깊이: 짙을수록 가깝다 (1/깊이, 파랑 한 색조), 차 · 사람 자리는 비움, 사진은 싣지 않음', fontsize=9.5, color=FS.INK)
        plt.tight_layout(); plt.savefig(out, dpi=150)
    print(json.dumps(dict(out=out, face=face, box=box, inv_depth_range=[float(lo), float(hi)]), ensure_ascii=False))
