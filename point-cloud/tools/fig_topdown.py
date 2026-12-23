"""15-9절: spot_topdown.py 결과 그림 · 14절 땅 텍스처와 대조. 사용: ~/apt-recon/venv/bin/python -I -W ignore tools/fig_topdown.py <mode> …
- compare <topdown 폴더> <14절 땅 폴더 (예: work/texground/nocar)> <out.json> <out.jpg> [--search 3]
    14절 땅 텍스처 (0.1 m, 여러 파노라마 · MVS 카메라 · SfM 땅 높이로 만든 것) 를 같은 상자로 잘라 이 자리 땅 판 (0.1 m 로 평균) 과 견준다.
    견주는 칸: 두 쪽 모두 사진이 있는 칸 (14절 cover.png 흰 칸, 이 판은 5×5 칸 중 13 칸 이상 찬 칸).
    수치: 밝기 NCC · 밝기 기울기 크기 NCC (날짜 · 노출 차에 덜 민감, 길 표시 자리가 맞는지). ±--search m 를 0.1 m 씩 밀어 기울기 NCC 가 가장 큰 밀림도 낸다.
    길 칠 겹침 [규칙]: 흰 칠 (가장 밝은 채널 > 170 · 채도 < 0.18) 또는 노란 칠 (R > 150 · G > 120 · B < 110 · R − B > 70) 칸끼리 겹친 수 / √(두 칠 칸 수),
    카메라 15 m 안 · 두 쪽 모두 값이 있는 칸. ±--search m 밀림 가운데 가장 큰 값과 그 밀림도 낸다.
    그림 (사진 색, 내부 전용): 14절 땅 | 이 판 땅 (0.1 m) | 겹친 칸의 기울기 (빨강 = 14절, 초록 = 이 판, 노랑 = 둘 다).
- sat <topdown 폴더> <14절 땅 폴더> <위성 jpg> <위성 json> <out.json> <out.jpg> [--radius 15] [--search 5]
    V-World 위성 (웹 메르카토르 줌 18 캐시, 새로 받지 않음) 을 상자에 0.1 m 로 다시 뽑아, 두 땅 판을 σ 0.4 m 로 흐린 밝기 NCC 로 대어 본다 (밀림 · 회전 찾기).
- photo <topdown 폴더> <out.jpg> [--scale 0.4] : 내부용. 위에서 본 판 | 땅 판, V-World 윤곽 (빨강 = 단지 동, 주황 = 둘레 건물) · 카메라 · 5 m 고리.
    multi_topdown.py (15-10) 결과면 다른 파노라마 카메라도 작은 원으로 찍는다 (shape 도 같다).
- shape <topdown 폴더> <out.png> [--title …] : 보고서용. 땅 위 높이 (파랑 한 색조) 와 땅 판 높이 기울기만 (사진 색 없음), 윤곽 · 카메라 · 축척.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont

Image.MAX_IMAGE_PIXELS = None
arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
mode = sys.argv[1]
R0 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def font(sz):
    try:
        return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', sz)
    except Exception:
        return ImageFont.load_default()


def label(im, txt, sz=20):
    dr = ImageDraw.Draw(im); f = font(sz); bb = dr.textbbox((10, 8), txt, font=f)
    dr.rectangle((bb[0] - 6, bb[1] - 4, bb[2] + 6, bb[3] + 4), fill=(0, 0, 0)); dr.text((10, 8), txt, fill=(255, 255, 255), font=f)
    return im


def gray(a):
    return a.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)


def gradmag(g):
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1] = g[2:] - g[:-2]
    return np.hypot(gx, gy)


def ncc(a, b):
    a = a - a.mean(); b = b - b.mean()
    return float((a * b).sum() / max(1e-9, math.sqrt((a * a).sum() * (b * b).sum())))


meta_of = lambda d: json.load(open(os.path.join(d, 'meta.json')))

if mode == 'compare':
    td, gd, outj, outi = sys.argv[2:6]; SR = arg('--search', 3.0)
    m = meta_of(td); NG, RES, x0, y1 = m['grid'], m['res_m'], m['x0'], m['y1']
    st = json.load(open(os.path.join(gd, 'stats.json'))); TEX = st['texel_m']
    B = int(round(TEX / RES)); N = NG // B                             # 0.1 m 칸 수
    gr = np.asarray(Image.open(os.path.join(td, 'ground_rgb.png')))
    a = gr[:N * B, :N * B].reshape(N, B, N, B, 4).transpose(0, 2, 1, 3, 4).reshape(N, N, B * B, 4)
    valid = a[..., 3] > 0; cnt = valid.sum(2)
    ours = (a[..., :3].astype(np.float32) * valid[..., None]).sum(2) / np.maximum(cnt, 1)[..., None]
    ours_ok = cnt >= (B * B) // 2 + 1
    # 14절 땅: 칸 중심 (x, y) → 타일 화소
    xc = x0 + (np.arange(N) + 0.5) * TEX; yc = y1 - (np.arange(N) + 0.5) * TEX
    XX, YY = np.meshgrid(xc, yc)
    ref = np.zeros((N, N, 3), np.float32); ref_has = np.zeros((N, N), bool)
    for t in st['tiles']:
        (tx0, tx1), (ty0, ty1), (pw, ph) = t['x'], t['y'], t['px']
        k = (XX >= tx0) & (XX < tx1) & (YY > ty0) & (YY <= ty1)
        if not k.any():
            continue
        im = np.asarray(Image.open(os.path.join(gd, 'tex', t['name'] + '.jpg')).convert('RGB'))
        cc = np.clip(((XX[k] - tx0) / TEX).astype(int), 0, pw - 1); rr = np.clip(((ty1 - YY[k]) / TEX).astype(int), 0, ph - 1)
        ref[k] = im[rr, cc]; ref_has[k] = True
    reg = st['region']; cov = np.asarray(Image.open(os.path.join(gd, 'cover.png')).convert('L'))
    CH, CW = cov.shape; GX0, GY1 = reg['x'][0], reg['y'][1]
    sx = CW / reg['px'][0]; sy = CH / reg['px'][1]                     # cover.png 가 줄인 크기일 수 있다
    cr = np.clip(((GY1 - YY) / TEX * sy).astype(int), 0, CH - 1); ccv = np.clip(((XX - GX0) / TEX * sx).astype(int), 0, CW - 1)
    ref_ok = ref_has & (cov[cr, ccv] > 200)
    g1, g2 = gray(ref), gray(ours)
    G1, G2 = gradmag(g1), gradmag(g2)
    inner = lambda k: k & np.roll(k, 1, 0) & np.roll(k, -1, 0) & np.roll(k, 1, 1) & np.roll(k, -1, 1)
    both = ref_ok & ours_ok
    res = dict(topdown=os.path.abspath(td), ground=os.path.abspath(gd), texel_m=TEX, cells_ours=int(ours_ok.sum()), cells_ref=int(ref_ok.sum()), cells_both=int(both.sum()),
               shift0=dict(ncc=round(ncc(g1[both], g2[both]), 3), grad_ncc=round(ncc(G1[inner(both)], G2[inner(both)]), 3)))
    S = int(round(SR / TEX)); best = (-2, 0, 0); grid = {}
    for dy in range(-S, S + 1):
        for dx in range(-S, S + 1):
            o2 = np.roll(np.roll(ours_ok, dy, 0), dx, 1); G2s = np.roll(np.roll(G2, dy, 0), dx, 1)
            k = inner(ref_ok & o2)
            k[:S + 1] = False; k[-S - 1:] = False; k[:, :S + 1] = False; k[:, -S - 1:] = False
            if k.sum() < 2000:
                continue
            v = ncc(G1[k], G2s[k]); grid[(dy, dx)] = v
            if v > best[0]:
                best = (v, dy, dx)
    # 밀림: 이 판을 (dx, dy) 칸 옮기면 (오른쪽 +x, 아래 −y) 14절과 가장 잘 맞는다
    res['best_shift'] = dict(grad_ncc=round(best[0], 3), dx_east_m=round(best[2] * TEX, 2), dy_north_m=round(-best[1] * TEX, 2),
                             shift_m=round(math.hypot(best[1], best[2]) * TEX, 2))
    # 길 칠 (흰색 · 노란색) 겹침: 칠 칸끼리 겹친 수 / √(두 칠 칸 수), 카메라 15 m 안 · 두 쪽 모두 값이 있는 칸
    def paint(img):
        mx_, mn_ = img.max(-1), img.min(-1); sat_ = (mx_ - mn_) / np.maximum(mx_, 1)
        white = (mx_ > 170) & (sat_ < 0.18)
        yellow = (img[..., 0] > 150) & (img[..., 1] > 120) & (img[..., 2] < 110) & (img[..., 0] - img[..., 2] > 70)
        return white | yellow
    near15 = np.hypot(XX - m['cam'][0], YY - m['cam'][1]) < 15
    P1, P2 = paint(ref) & ref_ok & near15, paint(ours) & ours_ok & near15
    Sp = int(round(SR / TEX)); pbest = (-1, 0, 0); p0 = None
    for dy in range(-Sp, Sp + 1):
        for dx in range(-Sp, Sp + 1):
            P2s = np.roll(np.roll(P2, dy, 0), dx, 1); both_s = ref_ok & np.roll(np.roll(ours_ok, dy, 0), dx, 1)
            a1, a2 = (P1 & both_s).sum(), (P2s & both_s).sum()
            if a1 < 200 or a2 < 200:
                continue
            v = float((P1 & P2s).sum() / math.sqrt(a1 * a2))
            if dx == 0 and dy == 0:
                p0 = v
            if v > pbest[0]:
                pbest = (v, dy, dx)
    res['paint_overlap'] = dict(cells_paint_ref=int(P1.sum()), cells_paint_ours=int(P2.sum()), shift0=round(p0, 3) if p0 is not None else None,
                                best=round(pbest[0], 3), dx_east_m=round(pbest[2] * TEX, 2), dy_north_m=round(-pbest[1] * TEX, 2), shift_m=round(math.hypot(pbest[1], pbest[2]) * TEX, 2))
    json.dump(res, open(outj, 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False))
    # 그림
    cam = ((m['cam'][0] - x0) / TEX, (y1 - m['cam'][1]) / TEX)
    t1 = Image.fromarray(np.where(ref_ok[..., None], ref, 40).astype(np.uint8)); t2 = Image.fromarray(np.where(ours_ok[..., None], ours, 40).astype(np.uint8))
    e1 = (G1 > np.percentile(G1[ref_ok], 85)) & ref_ok & both; e2 = (G2 > np.percentile(G2[ours_ok], 85)) & ours_ok & both
    ov = np.full((N, N, 3), 30, np.uint8); ov[e1] = (230, 60, 60); ov[e2] = (60, 210, 60); ov[e1 & e2] = (250, 220, 40)
    t3 = Image.fromarray(ov)
    tiles = []
    for t, txt in ((t1, '14절 땅 텍스처 (여러 파노라마, 0.1 m)'), (t2, '이 자리 땅 판 (사진 화소 깊이, 0.1 m 로 평균)'), (t3, '기울기: 빨강 14절 · 초록 이 판 · 노랑 둘 다')):
        t = t.resize((N * 2, N * 2), Image.NEAREST); d = ImageDraw.Draw(t)
        d.ellipse((cam[0] * 2 - 7, cam[1] * 2 - 7, cam[0] * 2 + 7, cam[1] * 2 + 7), outline=(0, 255, 255), width=3)
        tiles.append(label(t, txt))
    W = sum(t.size[0] for t in tiles) + 16
    canvas = Image.new('RGB', (W, tiles[0].size[1]), (255, 255, 255)); x = 0
    for t in tiles:
        canvas.paste(t, (x, 0)); x += t.size[0] + 8
    canvas.save(outi, quality=90)

elif mode == 'sat':
    # sat <topdown 폴더> <14절 땅 폴더> <위성 jpg> <위성 json> <out.json> <out.jpg> [--radius 15] [--search 5]
    #   V-World 위성 (웹 메르카토르 줌 18 캐시, 화소 약 0.47 m) 을 상자에 0.1 m 로 다시 뽑고, 이 판 땅 · 14절 땅을 각각 대어 본다.
    #   둘 다 가우스 σ 0.4 m 로 흐린 밝기의 NCC. 카메라 --radius m 안 · 두 쪽 모두 값이 있는 칸만. 밀림 ±--search m (0.5 m → 0.1 m), 이 판은 카메라 둘레 회전 ±3° (0.5°) 도 찾는다.
    from scipy import ndimage
    import cube
    td, gd, sj, sm, outj, outi = sys.argv[2:8]; RAD = arg('--radius', 15.0); SR = arg('--search', 5.0)
    m = meta_of(td); NG, RES, x0, y1 = m['grid'], m['res_m'], m['x0'], m['y1']
    st = json.load(open(os.path.join(gd, 'stats.json'))); TEX = st['texel_m']; B = int(round(TEX / RES)); N = NG // B
    xc = x0 + (np.arange(N) + 0.5) * TEX; yc = y1 - (np.arange(N) + 0.5) * TEX; XX, YY = np.meshgrid(xc, yc)
    # 위성 → 상자
    smeta = json.load(open(sm)); sat = np.asarray(Image.open(sj).convert('RGB')).astype(np.float32); z = smeta['z']
    mx = lambda lon: (np.asarray(lon) + 180.0) / 360.0 * (2 ** z) * 256
    my = lambda lat: (1 - np.log(np.tan(np.radians(lat)) + 1 / np.cos(np.radians(lat))) / math.pi) / 2 * (2 ** z) * 256
    lon, lat = cube.lonlat_from_xy(XX, YY)
    px = mx(lon) - mx(smeta['west']) - 0.5; py = my(lat) - my(smeta['north']) - 0.5
    S_ = np.stack([ndimage.map_coordinates(sat[..., c], [py.ravel(), px.ravel()], order=1, mode='nearest').reshape(N, N) for c in range(3)], -1)
    sat_ok = (px >= 0) & (px < sat.shape[1] - 1) & (py >= 0) & (py < sat.shape[0] - 1)
    # 이 판 땅 (0.1 m 평균) · 14절 땅
    gr = np.asarray(Image.open(os.path.join(td, 'ground_rgb.png')))
    a = gr[:N * B, :N * B].reshape(N, B, N, B, 4).transpose(0, 2, 1, 3, 4).reshape(N, N, B * B, 4)
    valid = a[..., 3] > 0; cnt = valid.sum(2)
    ours = (a[..., :3].astype(np.float32) * valid[..., None]).sum(2) / np.maximum(cnt, 1)[..., None]; ours_ok = cnt >= (B * B) // 2 + 1
    ref = np.zeros((N, N, 3), np.float32); ref_has = np.zeros((N, N), bool)
    for t in st['tiles']:
        (tx0, tx1), (ty0, ty1), (pw, ph) = t['x'], t['y'], t['px']
        k = (XX >= tx0) & (XX < tx1) & (YY > ty0) & (YY <= ty1)
        if k.any():
            im = np.asarray(Image.open(os.path.join(gd, 'tex', t['name'] + '.jpg')).convert('RGB'))
            ref[k] = im[np.clip(((ty1 - YY[k]) / TEX).astype(int), 0, ph - 1), np.clip(((XX[k] - tx0) / TEX).astype(int), 0, pw - 1)]; ref_has[k] = True
    reg = st['region']; cov = np.asarray(Image.open(os.path.join(gd, 'cover.png')).convert('L')); CH, CW = cov.shape
    ref_ok = ref_has & (cov[np.clip(((reg['y'][1] - YY) / TEX * CH / reg['px'][1]).astype(int), 0, CH - 1), np.clip(((XX - reg['x'][0]) / TEX * CW / reg['px'][0]).astype(int), 0, CW - 1)] > 200)
    camx, camy = m['cam'][0], m['cam'][1]
    near = np.hypot(XX - camx, YY - camy) < RAD
    sig = 0.4 / TEX
    def blur(img, ok):
        g = gray(img) * ok; w = ndimage.gaussian_filter(ok.astype(np.float32), sig)
        return ndimage.gaussian_filter(g, sig) / np.maximum(w, 1e-6), w > 0.5
    Sg, Sok = blur(S_, sat_ok)

    def warp(img, ok, ang, dx, dy):
        # 카메라 둘레로 ang° 돌리고 (dx, dy) m 옮긴 판을 같은 칸에 다시 뽑는다 (가장 가까운 칸)
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        X0_, Y0_ = XX - dx - camx, YY - dy - camy
        xs, ys = c * X0_ + s * Y0_ + camx, -s * X0_ + c * Y0_ + camy
        cc = np.round((xs - x0) / TEX - 0.5).astype(int); rr = np.round((y1 - ys) / TEX - 0.5).astype(int)
        inb = (cc >= 0) & (cc < N) & (rr >= 0) & (rr < N)
        o = np.zeros_like(img); k2 = np.zeros_like(ok)
        o[inb] = img[rr[inb], cc[inb]]; k2[inb] = ok[rr[inb], cc[inb]]
        return o, k2

    def search(img, ok, angs):
        res = []
        for ang in angs:
            for step, span, cen in ((0.5, SR, (0.0, 0.0)), (0.1, 0.5, None)):
                if cen is None:
                    cen = best_c
                best = (-2, 0, 0)
                for dx in np.arange(cen[0] - span, cen[0] + span + 1e-6, step):
                    for dy in np.arange(cen[1] - span, cen[1] + span + 1e-6, step):
                        w_, k_ = warp(img, ok, ang, dx, dy)
                        k3 = k_ & Sok & near
                        if k3.sum() < 3000:
                            continue
                        v = ncc(w_[k3], Sg[k3])
                        if v > best[0]:
                            best = (v, dx, dy)
                best_c = (best[1], best[2])
            res.append((best[0], ang, best[1], best[2]))
        return max(res), res

    out = {}
    for name, img, ok, angs in (('ours', ours, ours_ok, np.arange(-3, 3.01, 0.5)), ('section14', ref, ref_ok, [0.0])):
        g, gok = blur(img, ok)
        k0 = gok & Sok & near
        v0 = ncc(g[k0], Sg[k0]) if k0.sum() > 3000 else None
        (bv, ba, bx, by), allr = search(g, gok, angs)
        out[name] = dict(cells=int(k0.sum()), ncc_shift0=round(v0, 3) if v0 is not None else None, best=dict(ncc=round(bv, 3), rot_deg=ba, dx_east_m=round(bx, 2), dy_north_m=round(by, 2),
                         shift_m=round(math.hypot(bx, by), 2)), by_rotation={f'{a_:+.1f}': round(v_, 3) for v_, a_, _, _ in allr} if len(allr) > 1 else None)
        print(name, json.dumps(out[name], ensure_ascii=False), flush=True)
    json.dump(dict(topdown=os.path.abspath(td), ground=os.path.abspath(gd), satellite=smeta.get('source'), radius_m=RAD, blur_sigma_m=0.4, **out), open(outj, 'w'), ensure_ascii=False, indent=1)
    cam = ((camx - x0) / TEX, (y1 - camy) / TEX)
    tiles = []
    for img, ok, txt in ((S_, sat_ok, 'V-World 위성 (줌 18, 화소 약 0.47 m)'), (ours, ours_ok, '이 자리 땅 판 (사진 화소 깊이)'), (ref, ref_ok, '14절 땅 텍스처')):
        t = Image.fromarray(np.where(ok[..., None], img, 40).astype(np.uint8)).resize((N * 2, N * 2), Image.NEAREST); d = ImageDraw.Draw(t)
        d.ellipse((cam[0] * 2 - 7, cam[1] * 2 - 7, cam[0] * 2 + 7, cam[1] * 2 + 7), outline=(0, 255, 255), width=3)
        q = RAD / TEX * 2; d.ellipse((cam[0] * 2 - q, cam[1] * 2 - q, cam[0] * 2 + q, cam[1] * 2 + q), outline=(255, 255, 255), width=1)
        tiles.append(label(t, txt))
    canvas = Image.new('RGB', (sum(t.size[0] for t in tiles) + 16, tiles[0].size[1]), (255, 255, 255)); x = 0
    for t in tiles:
        canvas.paste(t, (x, 0)); x += t.size[0] + 8
    canvas.save(outi, quality=90)

elif mode == 'photo':
    td, outp = sys.argv[2], sys.argv[3]; SC = arg('--scale', 0.4)
    m = meta_of(td); NG, RES, x0, y1 = m['grid'], m['res_m'], m['x0'], m['y1']
    vw = json.load(open(os.path.join(R0, 'work', 'vworld_outlines.json')))
    tiles = []
    for fn, txt in (('top_rgb.png', '위에서 본 판 (가장 높은 점)'), ('ground_rgb.png', '땅 판 (가장 낮은 점)')):
        im = Image.open(os.path.join(td, fn)).convert('RGBA'); bg = Image.new('RGBA', im.size, (40, 40, 40, 255)); bg.alpha_composite(im)
        W = int(NG * SC); bg = bg.resize((W, W), Image.LANCZOS).convert('RGB'); dr = ImageDraw.Draw(bg)
        tf = lambda p: ((p[0] - x0) / RES * SC, (y1 - p[1]) / RES * SC)
        for k, v in vw['towers'].items():
            for r in v['rings']:
                dr.line([tf(p) for p in r], fill=(255, 60, 60), width=3)
        for c in vw['context']:
            dr.line([tf(p) for p in c['xy']], fill=(255, 170, 0), width=2)
        cx, cy = tf(m['cam'])
        for dd in (5, 10, 15, 20):
            q = dd / RES * SC; dr.ellipse((cx - q, cy - q, cx + q, cy + q), outline=(200, 200, 200), width=1)
        dr.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), outline=(0, 255, 255), width=3)
        for c_ in (m.get('cams_level') or {}).values():                   # multi_topdown.py (15-10): 다른 파노라마 카메라
            ex, ey = tf(c_); dr.ellipse((ex - 4, ey - 4, ex + 4, ey + 4), outline=(0, 255, 255), width=2)
        tiles.append(label(bg, txt))
    canvas = Image.new('RGB', (tiles[0].size[0] * 2 + 8, tiles[0].size[1]), (255, 255, 255))
    canvas.paste(tiles[0], (0, 0)); canvas.paste(tiles[1], (tiles[0].size[0] + 8, 0)); canvas.save(outp, quality=90)
    print(outp)

elif mode == 'shape':
    td, outp = sys.argv[2], sys.argv[3]; TITLE = arg('--title', '')
    import figstyle as FS
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    FS.setup()
    m = meta_of(td); NG, RES, x0, y1 = m['grid'], m['res_m'], m['x0'], m['y1']
    hag = np.load(os.path.join(td, 'top_hag.npy')); gz = np.load(os.path.join(td, 'ground_z.npy'))
    ext = (x0, x0 + NG * RES, y1 - NG * RES, y1)
    vw = json.load(open(os.path.join(R0, 'work', 'vworld_outlines.json')))
    fig, axs = plt.subplots(1, 2, figsize=(12.5, 6.7))
    cm = FS.SEQ.copy(); cm.set_bad(FS.SURFACE)
    im0 = axs[0].imshow(np.clip(hag, 0, 12), extent=ext, cmap=cm, vmin=0, vmax=12, interpolation='nearest')
    Bk = max(1, int(round(0.1 / RES))); Nk = NG // Bk                    # 0.1 m 칸 중앙값으로 편 뒤 기울기 (2 cm 그대로는 잡음이 크다)
    with np.errstate(all='ignore'):
        g = np.nanmedian(gz[:Nk * Bk, :Nk * Bk].reshape(Nk, Bk, Nk, Bk).transpose(0, 2, 1, 3).reshape(Nk, Nk, Bk * Bk), axis=2)
    gy, gx = np.gradient(g); sl = np.hypot(gx, gy) / (Bk * RES)
    cm2 = LinearSegmentedColormap.from_list('g', ['#f0efec', '#52514e']); cm2.set_bad(FS.SURFACE)
    axs[1].imshow(np.clip(sl, 0, 0.6), extent=(x0, x0 + Nk * Bk * RES, y1 - Nk * Bk * RES, y1), cmap=cm2, vmin=0, vmax=0.6, interpolation='nearest')
    for ax in axs:
        for k, v in vw['towers'].items():
            for r in v['rings']:
                r = np.asarray(r); ax.plot(r[:, 0], r[:, 1], color=FS.INK, lw=1.0)
        for c in vw['context']:
            r = np.asarray(c['xy']); ax.plot(r[:, 0], r[:, 1], color=FS.NEUTRAL, lw=0.7)
        ax.plot(m['cam'][0], m['cam'][1], 'o', ms=6, mfc='none', mec=FS.CAT[1], mew=1.6)
        if m.get('cams_level'):                                         # multi_topdown.py (15-10): 다른 파노라마 카메라
            cl = np.array(list(m['cams_level'].values())); ax.plot(cl[:, 0], cl[:, 1], 'o', ms=3, mfc='none', mec=FS.CAT[1], mew=1.0)
        ax.set_xlim(ext[0], ext[1]); ax.set_ylim(ext[2], ext[3]); ax.set_aspect('equal'); ax.grid(False)
        ax.set_xlabel('v5 x (m, 동쪽)'); ax.set_ylabel('v5 y (m, 북쪽)')
    axs[0].set_title('위에서 본 판: 땅 위 높이 (m, 0–12 클립)'); axs[1].set_title('땅 판: 높이 기울기 (0.1 m 칸, 길 경계 · 턱이 짙다)')
    fig.colorbar(im0, ax=axs[0], fraction=0.046, pad=0.02)
    fig.suptitle(TITLE or '한 자리 (파노라마 SXE-8TB…) 위에서 본 형상 (2 cm 칸, 사진 색 없음). 검정 선 = 단지 동 윤곽 · 회색 선 = 둘레 건물 · 주황 원 = 카메라', fontsize=9.5, color=FS.INK, y=0.995)
    plt.tight_layout(rect=(0, 0, 1, 0.96)); plt.savefig(outp, dpi=130, bbox_inches='tight', pad_inches=0.15)
    print(outp)
