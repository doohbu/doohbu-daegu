"""15-5절: 한 파노라마의 RGB-D (da3_spot_rays.py 의 rgbd.npz) 를 둘레 실제 사진 자리로 투영해 그 사진과 견준다 (내부 전용).
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/da3_spot_compare.py <rgbd.npz> <한 자리 colmap 텍스트 모델> <out 폴더>
      [--res 256] [--max-dist 15] [--exclude a,b,…] [--mask-root work/spot_SXE]
- 대상: 한 자리 SfM 에서 자세가 있는 다른 파노라마의 옆면 넷 (위 · 아래 면 뺌), 카메라 중심이 --max-dist m 안.
- 그리기: RGB-D 의 깊이가 있는 모든 광선을 점으로 (v5 좌표) 대상 카메라에 투영하고, 가까운 점이 이기게 한다 (--res px, 화각 90°).
- 기준 (깊이 없음): 대상 화소의 광선 방향을 그대로 원본 파노라마에서 읽는다 (회전만, 무한히 먼 깊이). 깊이가 맞으면 DA3 그림이 이보다 낫다.
- 견주는 화소: DA3 그림에 점이 있고, 대상 사진의 SAM 3 무시 (car · vehicle · person) · 하늘 가림판 밖인 화소. 2,000 화소 미만 대상은 뺀다.
- 수치: PSNR (그대로), PSNR (그림 색을 사진 색에 3×4 affine 으로 맞춘 뒤: 날짜 · 노출 차 빼기), 밝기 NCC, 밝기 기울기 크기 NCC (구조가 맞는지).
- 나오는 것: <out>/compare.json (대상별 · 묶음별), <out>/side/<이름>.jpg (사진 | DA3 그림 | 회전만 그림, 사진이 들어 있으니 내부 전용).
"""
import json, math, os, sys, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
rp, model, out = sys.argv[1], sys.argv[2], sys.argv[3]
RES = arg('--res', 256); MAXD = arg('--max-dist', 15.0); MROOT = arg('--mask-root', 'work/spot_SXE')
EXC = set(arg('--exclude', 'Tg4l5MTlhzV60Ll3FraEGg,cMykNYp7pB9Uc2sof22xwA,fV1ff_zC7uBRJZ_omdwGJA').split(','))
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
os.makedirs(os.path.join(out, 'side'), exist_ok=True)
z = np.load(rp)
dep, col, Rp, Cp = z['depth'], z['color'], z['Rp'], z['Cp']
GH, GW = dep.shape
idx = {r['pano_id']: r for r in csv.DictReader(open('/home/doohbu/lightlab/runs/streetview/all-index.csv'))}
yaw = (np.arange(GW) + 0.5) / GW * 360.0 - 180.0; pit = 90.0 - (np.arange(GH) + 0.5) / GH * 180.0
YY, PP = np.meshgrid(np.radians(yaw), np.radians(pit))
DIR = np.stack([np.sin(YY) * np.cos(PP), np.cos(YY) * np.cos(PP), np.sin(PP)], -1)
ok = np.isfinite(dep)
Pw = (DIR[ok] * dep[ok][:, None]) @ Rp.T + Cp
Cw = col[ok].astype(np.float32)
print(f'RGB-D 점 {len(Pw):,}개 (광선의 {ok.mean() * 100:.1f} %)', flush=True)

ims = {}
with open(os.path.join(model, 'images.txt')) as f:
    L = [l for l in f if not l.startswith('#')]
for k in range(0, len(L), 2):
    t = L[k].split()
    if len(t) < 10:
        continue
    qw, qx, qy, qz, tx, ty, tz = map(float, t[1:8])
    Rw = np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                   [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                   [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
    ims[t[9]] = (Rw, np.array([tx, ty, tz]))
SRC = json.load(open(os.path.join(os.path.dirname(rp), 'da3_info.json')))['pano']
K = np.array([[RES / 2, 0, RES / 2], [0, RES / 2, RES / 2], [0, 0, 1.0]])
jj, ii = np.meshgrid(np.arange(RES) + 0.5, np.arange(RES) + 0.5)
RAYT = np.stack([(jj - RES / 2) / (RES / 2), (ii - RES / 2) / (RES / 2), np.ones_like(jj)], -1).reshape(-1, 3)


def gray(a):
    return a @ np.array([0.299, 0.587, 0.114], np.float32)


def gradmag(g):
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1] = g[2:] - g[:-2]
    return np.hypot(gx, gy)


def ncc(a, b):
    a = a - a.mean(); b = b - b.mean()
    return float((a * b).sum() / max(1e-9, math.sqrt((a * a).sum() * (b * b).sum())))


def metrics(r, p, m):
    rv, pv = r[m], p[m]
    mse = float(((rv - pv) ** 2).mean()); psnr = 10 * math.log10(255 ** 2 / max(mse, 1e-9))
    X = np.c_[rv, np.ones(len(rv))]; A = np.linalg.lstsq(X, pv, rcond=None)[0]
    mse2 = float(((np.clip(X @ A, 0, 255) - pv) ** 2).mean()); psnr_cc = 10 * math.log10(255 ** 2 / max(mse2, 1e-9))
    gr, gp = gray(r), gray(p)
    # 기울기는 가림 경계에서 생기지 않게 가림판 안쪽만 (한 화소 줄인 가림판)
    m2 = m.copy(); m2[1:-1, 1:-1] &= m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]; m2[[0, -1]] = False; m2[:, [0, -1]] = False
    return dict(psnr=round(psnr, 2), psnr_cc=round(psnr_cc, 2), ncc=round(ncc(gr[m], gp[m]), 3), grad_ncc=round(ncc(gradmag(gr)[m2], gradmag(gp)[m2]), 3))


rows = []
for name, (Rw, t) in sorted(ims.items()):
    face, pf = name.split('/'); pid = pf[:-4]
    if pid == SRC or pid in EXC or face == 'top':
        continue
    C = -Rw.T @ t
    dist = float(np.linalg.norm(C - Cp))
    if dist > MAXD:
        continue
    # DA3 RGB-D 그림 (가까운 점이 이긴다)
    x = Pw @ Rw.T + t; zc = x[:, 2]; okp = zc > 0.3
    u = K[0, 0] * x[okp, 0] / zc[okp] + K[0, 2]; v = K[1, 1] * x[okp, 1] / zc[okp] + K[1, 2]
    inn = (u >= 0) & (u < RES) & (v >= 0) & (v < RES)
    ui, vi, zz, cc = u[inn].astype(int), v[inn].astype(int), zc[okp][inn], Cw[okp][inn]
    o = np.argsort(-zz)
    img = np.zeros((RES, RES, 3), np.float32); has = np.zeros((RES, RES), bool)
    img[vi[o], ui[o]] = cc[o]; has[vi[o], ui[o]] = True
    # 기준: 회전만 (대상 광선 방향으로 원본 파노라마 색)
    dw = RAYT @ Rw                                  # 카메라 광선 → 세계 방향 (Rᵀ d)
    ds = dw @ Rp; ds /= np.linalg.norm(ds, axis=1, keepdims=True)
    yy = np.degrees(np.arctan2(ds[:, 0], ds[:, 1])); pp = np.degrees(np.arcsin(np.clip(ds[:, 2], -1, 1)))
    gx = np.clip(((yy + 180) / 360 * GW).astype(int), 0, GW - 1); gy = np.clip(((90 - pp) / 180 * GH).astype(int), 0, GH - 1)
    base = col[gy, gx].astype(np.float32).reshape(RES, RES, 3)
    # 실제 사진 · 가림판
    photo = np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pid, face + '.jpg')).convert('RGB').resize((RES, RES), Image.BILINEAR), np.float32)
    bad = np.zeros((RES, RES), bool)
    for kind in ('mask_ignore', 'mask_sky'):
        mp = os.path.join(MROOT, kind, face, pid + '.png')
        if os.path.exists(mp):
            bad |= np.asarray(Image.open(mp).resize((RES, RES), Image.NEAREST)) > 0
    m = has & ~bad
    if m.sum() < 2000:
        continue
    d_ = idx.get(pid, {}).get('촬영일시_네이버값', '')[:10]
    rec = dict(name=name, date=d_, same_day=d_ == idx[SRC]['촬영일시_네이버값'][:10], dist_m=round(dist, 2), pixels=int(m.sum()),
               coverage=round(float(has.mean()), 3), da3=metrics(img, photo, m), rotation_only=metrics(base, photo, m))
    rows.append(rec)
    side = np.concatenate([photo, np.full((RES, 4, 3), 255.0), np.where(has[..., None], img, 0), np.full((RES, 4, 3), 255.0), base], 1)
    Image.fromarray(side.astype(np.uint8)).save(os.path.join(out, 'side', f"{rec['dist_m']:05.1f}m_{face}_{pid[:8]}.jpg"), quality=85)


def summ(sel):
    if not sel:
        return None
    s = {'n': len(sel), 'pixels_median': int(np.median([r['pixels'] for r in sel]))}
    for k in ('psnr', 'psnr_cc', 'ncc', 'grad_ncc'):
        a = np.array([r['da3'][k] for r in sel]); b = np.array([r['rotation_only'][k] for r in sel])
        s[k] = dict(da3=round(float(np.median(a)), 3), rotation_only=round(float(np.median(b)), 3), da3_better_share=round(float((a > b).mean()), 3))
    return s


groups = {'모두': rows, '같은 날 (2025-09-11)': [r for r in rows if r['same_day']], '다른 날': [r for r in rows if not r['same_day']],
          '5 m 안': [r for r in rows if r['dist_m'] <= 5], '5–10 m': [r for r in rows if 5 < r['dist_m'] <= 10], '10–15 m': [r for r in rows if 10 < r['dist_m'] <= 15]}
res = {k: summ(v) for k, v in groups.items()}
json.dump(dict(source=SRC, res=RES, max_dist=MAXD, targets=rows, summary=res), open(os.path.join(out, 'compare.json'), 'w'), ensure_ascii=False, indent=1)
for k, v in res.items():
    if v:
        print(k, json.dumps(v, ensure_ascii=False))
