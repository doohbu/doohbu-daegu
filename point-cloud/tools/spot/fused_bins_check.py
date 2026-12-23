"""6절 점검: within1 (25 m 밖 깊이 경계 가운데 사진 경계 1 화소 안) 을 판 자신의 거리 칸과 공통 거리 칸 (faces_s90 면 깊이) 으로 함께 센다 (내부 전용).
판정에는 쓰지 않는다. s75ref 의 within1 증가가 축척 차 (거리 칸 이동) 에서 오는지 본다.
사용: taskset -c 0-7 ~/apt-recon/venv/bin/python -I -W ignore work/spot_lab/tools/fused_bins_check.py <out.json>
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import multiprocessing as mp
import numpy as np
from PIL import Image
import spotlib

R0 = spotlib.R0; F = os.path.join(R0, 'work', 'spot_lab', 'fused')
MESH6 = ['5_zHRfaM17xovyoDA4qsuw', 'q5rT7C_T0qpY1nyhiWLQpA', 'TtDz9GvalXchPlRtixbaaw', 'gJDgd5gdh-6TMaoqItirVQ', 'ZQIJzN62lVLIyWlRhCUpjw', '8Jv2_DeAbHRybQZS0u7j-g']
SIDES = ['front', 'right', 'back', 'left']; FN = 2048
fj, fi = np.meshgrid(np.arange(FN) + 0.5, np.arange(FN) + 0.5)
NRM = np.sqrt(((fj - FN / 2) / (FN / 2)) ** 2 + ((fi - FN / 2) / (FN / 2)) ** 2 + 1).astype(np.float32)
del fj, fi


def src(v, p):
    return os.path.join(R0, 'work', 'spot_vo', 'faces', p) if v == 'ref_c4' else os.path.join(F, v, p)


def job(a):
    from scipy import ndimage
    v, p = a; o = dict(var=v, pano=p, own_far=0, common_far=0, own_far_edges=0, common_far_edges=0, scale_vs_s90=[])
    for f in SIDES:
        d = np.load(os.path.join(src(v, p), f'depth_{f}.npy')).astype(np.float32)
        m = np.asarray(Image.open(os.path.join(src(v, p), f'mask_{f}.png')))
        d[(m == 1) | (m == 3)] = np.nan
        ld = np.log(d); gx = np.zeros_like(ld); gy = np.zeros_like(ld)
        gx[:, :-1] = np.abs(ld[:, 1:] - ld[:, :-1]); gy[:-1] = np.abs(ld[1:] - ld[:-1])
        g = np.fmax(gx, gy); bad = ndimage.binary_dilation(~np.isfinite(ld), iterations=1)
        de = (g > 0.1) & ~bad & np.isfinite(g)
        im = np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', p, f + '.jpg')).convert('RGB')).astype(np.float32)
        gr = im @ np.array([0.299, 0.587, 0.114], np.float32)
        mag = np.hypot(ndimage.sobel(gr, 1), ndimage.sobel(gr, 0)); pe = mag >= np.percentile(mag, 90)
        w1 = de & (ndimage.distance_transform_edt(~pe) <= 1)
        r = d * NRM; r90 = np.load(os.path.join(F, 'faces_s90', p, f'depth_{f}.npy')).astype(np.float32) * NRM
        o['own_far'] += int((w1 & (r >= 25)).sum()); o['common_far'] += int((w1 & (r90 >= 25)).sum())
        o['own_far_edges'] += int((de & (r >= 25)).sum()); o['common_far_edges'] += int((de & (r90 >= 25)).sum())
        ok = np.isfinite(r) & np.isfinite(r90) & (r > 0) & (r90 > 0)
        o['scale_vs_s90'].append(float(np.median(np.log(r[ok] / r90[ok]))))
    o['scale_vs_s90'] = round(float(np.exp(np.median(o['scale_vs_s90']))), 4)
    return o


if __name__ == '__main__':
    jobs = [(v, p) for v in ('faces_s75', 'faces_s75ref', 'faces_s90', 'ref_c4') for p in MESH6]
    with mp.get_context('fork').Pool(7) as pool:
        recs = pool.map(job, jobs, chunksize=1)
    S = {}
    for v in ('faces_s75', 'faces_s75ref', 'faces_s90', 'ref_c4'):
        rs = [r for r in recs if r['var'] == v]
        S[v] = dict(own_far=sum(r['own_far'] for r in rs), common_far=sum(r['common_far'] for r in rs),
                    own_far_prec=round(sum(r['own_far'] for r in rs) / max(1, sum(r['own_far_edges'] for r in rs)), 4),
                    common_far_prec=round(sum(r['common_far'] for r in rs) / max(1, sum(r['common_far_edges'] for r in rs)), 4),
                    common_far_per_spot={r['pano'][:8]: r['common_far'] for r in rs}, scale_vs_s90={r['pano'][:8]: r['scale_vs_s90'] for r in rs})
        print(v, json.dumps(S[v], ensure_ascii=False))
    a, b = S['faces_s75']['common_far_per_spot'], S['faces_s75ref']['common_far_per_spot']
    print('s75ref 대 s75 (공통 칸): 많은 곳', sum(b[k] > a[k] for k in a), '· 합', round(sum(b.values()) / sum(a.values()) - 1, 4))
    json.dump(dict(summary=S, records=recs), open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
