"""15-5절 보이기용: 실제 사진 한 장을 반으로 나눠 왼쪽은 원래 사진, 오른쪽은 한 파노라마 RGB-D 를 그 사진 자리로 다시 그린 것 (내부 전용).
사용: ~/apt-recon/venv/bin/python -I -W ignore tools/da3_spot_split.py <rgbd.npz> <한 자리 colmap 텍스트 모델> <대상 '면/pano.jpg'> <out.jpg>
      [--res 768] [--mask-root work/spot_SXE] [--side]
- --side: 반씩 붙이지 않고 같은 뷰를 통째로 나란히 둔다 (왼쪽 사진 | 오른쪽 복원). 사용자 "완전히 같은 뷰여야 비교가 되지 않을까".
- 대상은 다른 파노라마의 면이나 원본 파노라마 자신의 면 (원본 자리: 색이 그 사진에서 왔으니 깊이 없는 곳 밖은 같아야 한다).
- 그리기: 거리가 있는 광선을 점으로 투영하고, 점마다 원본 광선 간격이 대상 화면에서 차지하는 크기만큼 네모로 찍는다 (가까운 점이 이긴다).
- 하늘: 원본에서 하늘로 가린 광선 방향은 무한히 멀다고 보고 회전만으로 채운다 (하늘은 자리를 옮겨도 같은 방향에 보인다).
- 그 밖에 점이 없는 곳 (차 자리 · 걸러진 먼 곳 · 원본에서 안 보인 곳) 은 검정으로 둔다.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
rp, model, target, outp = sys.argv[1:5]
RES = arg('--res', 768); MROOT = arg('--mask-root', 'work/spot_SXE')
HERE = os.path.dirname(os.path.abspath(__file__)); R0 = os.path.join(HERE, '..')
z = np.load(rp); dep, col, Rp, Cp = z['depth'], z['color'], z['Rp'], z['Cp']
GH, GW = dep.shape
SRC = json.load(open(os.path.join(os.path.dirname(rp), 'da3_info.json')))['pano']
yaw = (np.arange(GW) + 0.5) / GW * 360.0 - 180.0; pit = 90.0 - (np.arange(GH) + 0.5) / GH * 180.0
YY, PP = np.meshgrid(np.radians(yaw), np.radians(pit))
DIR = np.stack([np.sin(YY) * np.cos(PP), np.cos(YY) * np.cos(PP), np.sin(PP)], -1)
ok = np.isfinite(dep)
Pw = (DIR[ok] * dep[ok][:, None]) @ Rp.T + Cp; Cw = col[ok]; dsrc = dep[ok]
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
Rw, t = ims[target]
f = RES / 2
x = Pw @ Rw.T + t; zc = x[:, 2]; m = zc > 0.3
u = f * x[m, 0] / zc[m] + RES / 2; v = f * x[m, 1] / zc[m] + RES / 2
inn = (u >= -3) & (u < RES + 3) & (v >= -3) & (v < RES + 3)
u, v, zz, cc, ds = u[inn], v[inn], zc[m][inn], Cw[m][inn], dsrc[m][inn]
# 원본 광선 간격 (rad) × 원본 거리 = 점 사이 거리 → 대상 화면 화소 수
foot = (2 * math.pi / GW) * ds / zz * f
rad = np.clip(np.ceil(foot / 2 - 0.5), 0, 3).astype(int)
o = np.argsort(-zz)
img = np.zeros((RES, RES, 3), np.uint8); zb = np.full((RES, RES), np.inf)
has = np.zeros((RES, RES), bool)
ui, vi = np.floor(u).astype(int), np.floor(v).astype(int)
for r in range(0, 4):
    sel = o[rad[o] == r]          # 먼 것부터 (가까운 것이 나중에 덮는다)
    if not len(sel):
        continue
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            yy, xx = vi[sel] + dy, ui[sel] + dx
            k = (yy >= 0) & (yy < RES) & (xx >= 0) & (xx < RES)
            yy, xx, zs, cs = yy[k], xx[k], zz[sel][k], cc[sel][k]
            near = zs < zb[yy, xx] + 1e-6
            # 같은 화소에 여러 점이 오면 마지막 (가까운) 점이 남도록 먼 순서를 지킨 채로 쓴다
            yy, xx, zs, cs = yy[near], xx[near], zs[near], cs[near]
            ordr = np.argsort(-zs)
            img[yy[ordr], xx[ordr]] = cs[ordr]; zb[yy[ordr], xx[ordr]] = np.minimum(zb[yy[ordr], xx[ordr]], zs[ordr]); has[yy[ordr], xx[ordr]] = True
# 하늘: 회전만으로 채운다
jj, ii = np.meshgrid(np.arange(RES) + 0.5, np.arange(RES) + 0.5)
ray = np.stack([(jj - RES / 2) / f, (ii - RES / 2) / f, np.ones_like(jj)], -1).reshape(-1, 3)
dsrc_dir = (ray @ Rw) @ Rp; dsrc_dir /= np.linalg.norm(dsrc_dir, axis=1, keepdims=True)
FR = {fc: cube.face_R(fc, 0.0) for fc in cube.FACES}
sky = np.zeros(len(dsrc_dir), bool); done = np.zeros(len(dsrc_dir), bool)
for fc in cube.FACES:
    mk = np.asarray(Image.open(os.path.join(MROOT, 'cube_mask_sky', fc, SRC + '.png'))) > 0
    d = dsrc_dir @ FR[fc].T
    okf = ~done & (d[:, 2] > 1e-6) & (np.abs(d[:, 0]) <= d[:, 2]) & (np.abs(d[:, 1]) <= d[:, 2])
    Hh, Ww = mk.shape
    uu = np.clip(((Ww / 2) * d[okf, 0] / d[okf, 2] + Ww / 2).astype(int), 0, Ww - 1); vv = np.clip(((Hh / 2) * d[okf, 1] / d[okf, 2] + Hh / 2).astype(int), 0, Hh - 1)
    sky[okf] = mk[vv, uu]; done |= okf
yy_ = np.degrees(np.arctan2(dsrc_dir[:, 0], dsrc_dir[:, 1])); pp_ = np.degrees(np.arcsin(np.clip(dsrc_dir[:, 2], -1, 1)))
gx = np.clip(((yy_ + 180) / 360 * GW).astype(int), 0, GW - 1); gy = np.clip(((90 - pp_) / 180 * GH).astype(int), 0, GH - 1)
fill = (~has.reshape(-1)) & sky
img.reshape(-1, 3)[fill] = col[gy[fill], gx[fill]]
face, pf = target.split('/')
photo = np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', pf[:-4], face + '.jpg')).convert('RGB').resize((RES, RES), Image.LANCZOS))
half = RES // 2
if '--side' in sys.argv:
    comp = np.concatenate([photo, np.full((RES, 6, 3), 255, np.uint8), img], 1); half = RES + 6
else:
    comp = np.concatenate([photo[:, :half], img[:, half:]], 1)
    comp[:, half - 1:half + 1] = 255
im = Image.fromarray(comp); dr = ImageDraw.Draw(im)
try:
    font = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', max(14, RES // 40))
except Exception:
    font = ImageFont.load_default()
for xy, txt in (((12, 10), '원래 사진'), ((half + 12, 10), '복원 (DA3 RGB-D)')):
    bb = dr.textbbox(xy, txt, font=font); dr.rectangle((bb[0] - 6, bb[1] - 4, bb[2] + 6, bb[3] + 4), fill=(0, 0, 0))
    dr.text(xy, txt, fill=(255, 255, 255), font=font)
im.save(outp, quality=92)
dist = float(np.linalg.norm(-Rw.T @ t - Cp))
print(json.dumps(dict(target=target, source=SRC, dist_m=round(dist, 2), res=RES, render_filled=round(float(has.mean()), 3),
                      sky_filled=round(float(fill.mean()), 3), black=round(float(1 - has.mean() - fill.mean()), 3)), ensure_ascii=False))
