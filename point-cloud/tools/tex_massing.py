"""사진 입힌 덩어리 (13절 시범): 동 덩어리의 벽에 거리뷰 사진을 투영해 입힌다 → 텍스처 GLB. 내부 전용 (사진에서 나온 텍스처다).
사용: ~/apt-recon/venv/bin/python -I tools/tex_massing.py <cams npz,…> <동,…> <out 폴더> [--texel 0.1] [--range 120] [--k 6] [--block 2.0] [--inlier 30] [--no-fill] [--tops <json>] [--bases <json>] [--mask-dir <dir>]

입력
- cams npz: tools/tex_cams.py 가 만든 카메라 (v5 좌표 중심, 조각 좌표 회전 · 이동, MVS 작업 폴더).
- 동 윤곽: work/vworld_outlines.json (V-World, v5 지역 좌표 m). 바닥 높이 · 높이: v5 scene.json info.towers (base_z, height_m).
  - --bases 를 주면 그 json 의 {동: 바닥 z} 를 쓴다 (기본은 v5 base_z). 사진 틀 (12절 SfM) 의 높이가 v5 땅과 다를 때 쓴다 (14절).
  - --tops 를 주면 그 json 의 {동: 꼭대기 z} 를 쓴다 (기본은 바닥 + v5 height_m).

방법 [규칙]
- 벽 = 윤곽 고리의 변을 바닥에서 꼭대기까지 세운 직사각형이다.
  - 0.5 m 보다 짧은 변과 3° 안으로 곧게 이어지는 꼭짓점은 합친다. 바깥 법선은 고리 방향 (바깥 고리 반시계) 으로 정한다.
- 화소 = 벽 위 --texel m 간격 격자의 중심이다.
- 사진 한 장이 화소를 '본다' 는 조건:
  - 카메라가 벽 앞쪽 (법선 쪽) 에 있고, 벽까지 --range m 안이다.
  - 화소가 사진 안 (가장자리 8 px 안쪽) 에 투영된다.
  - 그 자리의 MVS 2단계 깊이가 있고, 화소 깊이와의 차가 1.5 m + 깊이의 3 % 안이다.
    - 깊이가 더 가까우면 가림 (나무 · 차 · 다른 동) 이다. 뺀다.
    - 깊이가 비었으면 (매끈한 벽 · 하늘 · 촬영 차) 2층 조건을 본다: 그 자리 8×8 칸 (깊이 지도 화소) 의 유효 깊이가 25 % 이상이고,
      그 중앙값이 화소 깊이와 위 허용 안이며, 색이 밝은 하늘색 (B > R + 10 이고 B > 150) 이나 거의 흰색 (모든 채널 > 235) 이 아니면 받는다.
      2층 후보의 점수는 반으로 깎는다. --no-fill 이면 2층을 쓰지 않는다.
- 점수 = cos²(벽 법선과 시선 사이 각) / 거리 다. 비스듬히 본 사진일수록 크게 깎는다.
- --mask-dir 를 주면 그 폴더의 <면>/<pano>.png (tools/sam3_cars.py, SAM 3 '차' · '탈것') 의 흰 화소에 드는 벽 화소는 그 사진에서 받지 않는다 (14절).
- 화소마다 점수가 높은 사진 --k 장 (기본 6, 색 · 점수 · 사진 번호) 을 남긴다.
- 가린 물체 빼기: 후보가 3장 이상이면 후보 색의 가운데값 (채널별 중앙) 을 구한다.
  - 가운데값과의 차 (세 채널 평균) 가 --inlier (기본 30) 안인 후보만 남긴다. 가로등 · 가지처럼 사진마다 다른 자리에 찍히는 것을 뺀다.
  - 남은 후보 가운데 점수가 가장 높은 사진을 그 화소의 사진으로 고른다.
- 이음매 줄이기: --block m 칸마다 고른 사진 가운데 가장 많이 나온 사진을 정한다.
  - 그 사진이 남은 후보에 든 화소는 그 사진 색을 쓴다. 나머지는 화소별로 고른 색을 쓴다.
- 아무 사진도 못 본 화소는 회색 (200) 으로 둔다. 지붕은 거리뷰로 볼 수 없어 한 색 (118, 150, 125) 으로 둔다 [규칙: v6 렌더의 초록 지붕에 가깝게].

나오는 것 (<out>/)
- mass.glb: 벽 (사진 텍스처, JPEG 그대로) + 지붕 (한 색). v5 좌표 그대로 (x 동 · y 북 · z 위).
- tex/<동>_w<번호>.jpg: 벽 텍스처 (0행 = 벽 위). cover/<동>_w<번호>.png: 덮임 (흰 = 사진, 검정 = 회색 채움).
- stats.json: 벽 · 동마다 덮임, 두 사진 이상 본 비율, 1 · 2등 사진의 색 차 중앙값, 높이별 덮임, 시점별 사진 면 비율.
"""
import json, math, os, sys, time
import numpy as np
from PIL import Image
import trimesh
import trimesh.exchange.gltf as tgl

HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.abspath(os.path.join(HERE, '..', 'work'))
V5 = '/home/doohbu/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json'
arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
camp, towers, out = sys.argv[1], sys.argv[2].split(','), sys.argv[3]
TEX = arg('--texel', 0.1); RNG = arg('--range', 120.0); KTOP = arg('--k', 6); BLK = arg('--block', 2.0); INL = arg('--inlier', 30.0)
FILL2 = '--no-fill' not in sys.argv
MASKD = sys.argv[sys.argv.index('--mask-dir') + 1] if '--mask-dir' in sys.argv else ''
nmasked, nmiss = 0, 0
TOPS = json.load(open(sys.argv[sys.argv.index('--tops') + 1])) if '--tops' in sys.argv else {}
BASES = json.load(open(sys.argv[sys.argv.index('--bases') + 1])) if '--bases' in sys.argv else {}
EDGE_MIN, STRAIGHT_DEG, MARGIN, FILL, ROOF_RGB = 0.5, 3.0, 8, 200, (118, 150, 125)
os.makedirs(os.path.join(out, 'tex'), exist_ok=True); os.makedirs(os.path.join(out, 'cover'), exist_ok=True)


def signed_area(r):
    x, y = r[:, 0], r[:, 1]
    return 0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def clean_ring(ring):
    r = np.asarray(ring, float)[:, :2]
    if np.allclose(r[0], r[-1]):
        r = r[:-1]
    changed = True
    while changed and len(r) > 3:
        changed = False
        for i in range(len(r)):
            a, b, c = r[i - 1], r[i], r[(i + 1) % len(r)]
            e1, e2 = b - a, c - b
            l1, l2 = np.linalg.norm(e1), np.linalg.norm(e2)
            if l1 < EDGE_MIN or l2 < EDGE_MIN or np.dot(e1, e2) / (l1 * l2) > math.cos(math.radians(STRAIGHT_DEG)):
                r = np.delete(r, i, 0); changed = True
                break
    return r


def earclip(poly):
    """단순 다각형 (반시계) → 삼각형 번호."""
    def a2(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    idx, tris = list(range(len(poly))), []
    while len(idx) > 3:
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if a2(a, b, c) <= 1e-9:
                continue
            if any(a2(a, b, poly[j]) >= 0 and a2(b, c, poly[j]) >= 0 and a2(c, a, poly[j]) >= 0 for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2)); idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        tris.append(tuple(idx))
    return np.array(tris, np.int64)


def read_depth(p):
    with open(p, 'rb') as f:
        hdr, n = b'', 0
        while n < 3:
            ch = f.read(1); hdr += ch; n += ch == b'&'
        wd, ht, nc = (int(x) for x in hdr.decode().strip('&').split('&'))
        D = np.fromfile(f, np.float32)
    return D.reshape(nc, ht, wd)[0]


def bilinear(img, x, y):
    x0 = np.clip(np.floor(x).astype(np.int32), 0, img.shape[1] - 2); y0 = np.clip(np.floor(y).astype(np.int32), 0, img.shape[0] - 2)
    fx = np.clip(x - x0, 0, 1)[:, None]; fy = np.clip(y - y0, 0, 1)[:, None]
    a = img[y0, x0].astype(np.float32); b = img[y0, x0 + 1]; c = img[y0 + 1, x0]; d = img[y0 + 1, x0 + 1]
    return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy


# 1) 덩어리 벽
OL = json.load(open(os.path.join(WORK, 'vworld_outlines.json')))['towers']
info = {t['name']: t for t in json.load(open(V5))['info']['towers']}
walls, roofs = [], []
for k in towers:
    z0 = float(BASES.get(k, info[k]['base_z'])); z1 = float(TOPS.get(k, z0 + info[k]['height_m']))
    for ri, ring in enumerate(OL[k]['rings']):
        r = clean_ring(ring)
        A = signed_area(r)
        if (ri == 0) != (A > 0):
            r = r[::-1]
        if ri == 0:
            roofs.append((k, r, z1))
        for i in range(len(r)):
            a, b = r[i], r[(i + 1) % len(r)]
            L = float(np.linalg.norm(b - a)); u = (b - a) / L; n = np.array([u[1], -u[0]])
            nu, nv = max(1, int(round(L / TEX))), max(1, int(round((z1 - z0) / TEX)))
            s = (np.arange(nu) + 0.5) / nu * L; h = z1 - (np.arange(nv) + 0.5) / nv * (z1 - z0)
            X = np.empty((nv, nu, 3), np.float32)
            X[..., 0] = (a[0] + s * u[0])[None]; X[..., 1] = (a[1] + s * u[1])[None]; X[..., 2] = h[:, None]
            walls.append(dict(tower=k, idx=sum(w['tower'] == k for w in walls), a=a, b=b, L=L, n=n, z0=z0, z1=z1, nu=nu, nv=nv, X=X,
                              ctr=np.array([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (z0 + z1) / 2]), rad=0.5 * math.hypot(L, z1 - z0),
                              S=np.full((nv, nu, KTOP), -1.0, np.float32), CI=np.full((nv, nu, KTOP), -1, np.int32),
                              COL=np.zeros((nv, nu, KTOP, 3), np.uint8)))
ntex = sum(w['nu'] * w['nv'] for w in walls)
print(f'동 {len(towers)}개 · 벽 {len(walls)}개 · 화소 {ntex:,} ({TEX} m)', flush=True)

# 2) 사진마다 투영 (사진 · 깊이 지도는 한 번만 읽는다). cams npz 는 쉼표로 여럿 줄 수 있다 (조각마다 변환이 다르다).
def coarse_depth(D, b=8):
    """깊이 구멍 메우기용: b×b 칸마다 (유효 깊이 중앙값, 유효 비율)."""
    h, w = D.shape[0] // b, D.shape[1] // b
    blk = D[:h * b, :w * b].reshape(h, b, w, b).transpose(0, 2, 1, 3).reshape(h, w, b * b)
    ok = blk > 0
    return np.nanmedian(np.where(ok, blk, np.nan), axis=2), ok.mean(2)


sets = [np.load(p_) for p_ in camp.split(',')]
CAMS = [(si, ci) for si, cs in enumerate(sets) for ci in range(len(cs['name']))]
for w in walls:
    w['SEEN'] = np.zeros((w['nv'], w['nu']), bool); w['DEP'] = np.zeros((w['nv'], w['nu']), bool)
t0, used, hits, hits2 = time.time(), 0, 0, 0
for g, (si, ci) in enumerate(CAMS):
    cs = sets[si]
    C = cs['C'][ci]; fx, fy, cx, cy, Wd, Ht = cs['K'][ci]; R, t = cs['R'][ci], cs['t'][ci]; Minv, Tt = cs['Minv'], cs['T']
    sM = abs(np.linalg.det(np.linalg.inv(Minv))) ** (1 / 3)
    img = D = Dc = MK = None
    for w in walls:
        if np.dot(C[:2] - w['a'], w['n']) < 0.5 or np.linalg.norm(C - w['ctr']) - w['rad'] > RNG:
            continue
        # 벽 네 모서리가 모두 사진의 같은 바깥쪽이면 건너뛴다
        cor = np.array([[*w['a'], w['z0']], [*w['b'], w['z0']], [*w['b'], w['z1']], [*w['a'], w['z1']]])
        xc = ((cor - Tt) @ Minv.T) @ R.T + t
        if (xc[:, 2] <= 0.5).all():
            continue
        if (xc[:, 2] > 0.5).all():
            uu = fx * xc[:, 0] / xc[:, 2] + cx; vv = fy * xc[:, 1] / xc[:, 2] + cy
            if (uu < 0).all() or (uu > Wd).all() or (vv < 0).all() or (vv > Ht).all():
                continue
        X = w['X'].reshape(-1, 3).astype(np.float64)
        xc = ((X - Tt) @ Minv.T) @ R.T + t
        z = xc[:, 2]; ok = z > 0.5
        zs = np.where(ok, z, 1.0)
        u = fx * xc[:, 0] / zs + cx; v = fy * xc[:, 1] / zs + cy
        ok &= (u >= MARGIN) & (u <= Wd - MARGIN) & (v >= MARGIN) & (v <= Ht - MARGIN)
        idx = np.nonzero(ok)[0]
        if not len(idx):
            continue
        if D is None:
            ws = str(cs['ws_dirs'][cs['ws'][ci]]); nm_ = str(cs['name'][ci])
            D = read_depth(os.path.join(ws, 'stereo', 'depth_maps', nm_ + '.geometric.bin'))
            img = np.asarray(Image.open(os.path.join(ws, 'images', nm_)).convert('RGB'))
            sd = D.shape[1] / Wd
            used += 1
            if MASKD:
                mp_ = os.path.join(MASKD, nm_[:-4] + '.png')
                if os.path.exists(mp_):
                    MK = np.asarray(Image.open(mp_)) > 0; sMK = MK.shape[1] / Wd
                else:
                    nmiss += 1
        w['SEEN'].reshape(-1)[idx] = True
        if MK is not None:
            bad = MK[np.clip((v[idx] * sMK).astype(np.int32), 0, MK.shape[0] - 1), np.clip((u[idx] * sMK).astype(np.int32), 0, MK.shape[1] - 1)]
            if bad.any():
                nmasked += int(bad.sum()); idx = idx[~bad]
                if not len(idx):
                    continue
        ri = np.clip((v[idx] * sd).astype(np.int32), 0, D.shape[0] - 1); qi = np.clip((u[idx] * sd).astype(np.int32), 0, D.shape[1] - 1)
        d = D[ri, qi]; zz = z[idx]
        tol = (1.5 + 0.03 * zz * sM) / sM
        w['DEP'].reshape(-1)[idx[d > 0]] = True
        good = (d > 0) & (np.abs(d - zz) < tol)
        tier = np.zeros(len(idx), np.int8); tier[good] = 1
        if FILL2:
            # 2층: 깊이가 비었으면 8×8 칸 중앙 깊이 (유효 25 % 이상) 로 본다. 밝은 하늘색은 뺀다.
            hole = d <= 0
            if hole.any():
                if Dc is None:
                    Dc = coarse_depth(D)
                bi = np.clip(ri // 8, 0, Dc[0].shape[0] - 1); bq = np.clip(qi // 8, 0, Dc[0].shape[1] - 1)
                dc, fr = Dc[0][bi, bq], Dc[1][bi, bq]
                cand2 = hole & (fr >= 0.25) & np.isfinite(dc) & (np.abs(np.nan_to_num(dc) - zz) < tol)
                tier[cand2] = 2
        sel = tier > 0
        idx, tier = idx[sel], tier[sel]
        if not len(idx):
            continue
        col = np.clip(bilinear(img, u[idx] - 0.5, v[idx] - 0.5) + 0.5, 0, 255).astype(np.uint8)
        c16 = col.astype(np.int16)
        sky = (tier == 2) & (((c16[:, 2] > c16[:, 0] + 10) & (c16[:, 2] > 150)) | (c16.min(1) > 235))
        keep = ~sky
        idx, tier, col = idx[keep], tier[keep], col[keep]
        if not len(idx):
            continue
        dv = X[idx] - C; dist = np.linalg.norm(dv, axis=1)
        cosv = -(dv[:, :2] @ w['n']) / dist
        sc = (cosv * cosv / dist * np.where(tier == 1, 1.0, 0.5)).astype(np.float32)
        S = w['S'].reshape(-1, KTOP); CI = w['CI'].reshape(-1, KTOP); COL = w['COL'].reshape(-1, KTOP, 3)
        jmin = np.argmin(S[idx], axis=1); upd = sc > S[idx, jmin]
        ii, jj = idx[upd], jmin[upd]
        S[ii, jj] = sc[upd]; CI[ii, jj] = g; COL[ii, jj] = col[upd]
        hits += int((upd & (tier == 1)).sum()); hits2 += int((upd & (tier == 2)).sum())
    if g % 500 == 499:
        print(f'  사진 {g + 1}/{len(CAMS)} · 읽은 사진 {used} · {time.time() - t0:.0f}초', flush=True)
print(f'투영 끝: 사진 {used}장을 읽음, 후보 넣기 1층 {hits:,} · 2층 {hits2:,}, {time.time() - t0:.0f}초'
      + (f', 가림판이 뺀 화소 {nmasked:,} (가림판 없는 사진 {nmiss}장)' if MASKD else ''), flush=True)

# 3) 벽마다 텍스처 · 덮임 · 통계
bs = max(1, int(round(BLK / TEX)))
scene, stats = trimesh.Scene(), {'texel_m': TEX, 'range_m': RNG, 'k': KTOP, 'block_m': BLK, 'inlier': INL, 'cameras': len(CAMS), 'cameras_used': used, 'fill2': FILL2,
                                 'mask_dir': MASKD or None, 'masked_records': nmasked, 'mask_missing': nmiss,
                                 'bases': {k: float(BASES.get(k, info[k]['base_z'])) for k in towers},
                                 'tops': {k: float(TOPS.get(k, float(BASES.get(k, info[k]['base_z'])) + info[k]['height_m'])) for k in towers}, 'walls': []}
for w in walls:
    S, CI, COL = w['S'], w['CI'], w['COL']
    valid = S > 0
    nval = valid.sum(2)
    cov = nval > 0
    # 가린 물체 빼기: 후보 3장 이상이면 가운데값에서 --inlier 안인 후보만 남긴다
    colf = COL.astype(np.float32)
    med = np.nanmedian(np.where(valid[..., None], colf, np.nan), axis=2) if cov.any() else np.zeros(COL.shape[:2] + (3,), np.float32)
    dev = np.abs(colf - np.nan_to_num(med)[:, :, None, :]).mean(3)
    inl = valid & ((nval[..., None] < 3) | (dev < INL))
    inl[cov & ~inl.any(2)] = valid[cov & ~inl.any(2)]   # 모두 벗어나면 (드묾) 후보 전부
    Sr = np.where(inl, S, -1.0)
    j1 = np.argmax(Sr, axis=2)
    c1 = np.take_along_axis(COL, j1[..., None, None], 2)[:, :, 0]
    cam1 = np.take_along_axis(CI, j1[..., None], 2)[..., 0]
    tex = c1.copy()
    for r0 in range(0, w['nv'], bs):
        for q0 in range(0, w['nu'], bs):
            sl = (slice(r0, r0 + bs), slice(q0, q0 + bs))
            cb = cam1[sl][cov[sl]]
            if not len(cb):
                continue
            vals, cnt = np.unique(cb, return_counts=True)
            hit = (CI[sl] == vals[np.argmax(cnt)]) & inl[sl]
            has = hit.any(2)
            cm = np.take_along_axis(COL[sl], np.argmax(hit, 2)[..., None, None], 2)[:, :, 0]
            o = tex[sl]; o[has] = cm[has]
    tex[~cov] = FILL
    # 두 사진 색 차: 남은 후보 중 1 · 2등 (어긋남 · 노출 차의 지표)
    order = np.argsort(-Sr, axis=2)
    s2 = np.take_along_axis(Sr, order[..., 1:2], 2)[..., 0]
    c2 = np.take_along_axis(COL, order[..., 1:2, None], 2)[:, :, 0]
    two = cov & (s2 > 0)
    diff = np.abs(c1.astype(np.int16) - c2.astype(np.int16)).mean(2)[two]
    nm = f"{w['tower']}_w{w['idx']:02d}"
    Image.fromarray(tex).save(os.path.join(out, 'tex', nm + '.jpg'), quality=90)
    im = Image.open(os.path.join(out, 'tex', nm + '.jpg')); im.load()   # GLB 에 JPEG 바이트를 그대로 넣는다 (아래 _append_jpeg_bytes)
    Image.fromarray((cov * 255).astype(np.uint8)).save(os.path.join(out, 'cover', nm + '.png'))
    a, b, z0, z1 = w['a'], w['b'], w['z0'], w['z1']
    V = np.array([[a[0], a[1], z0], [b[0], b[1], z0], [b[0], b[1], z1], [a[0], a[1], z1]])
    mat = trimesh.visual.material.PBRMaterial(baseColorTexture=im, metallicFactor=0.0, roughnessFactor=1.0, doubleSided=True)
    vis = trimesh.visual.TextureVisuals(uv=np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float), material=mat)
    scene.add_geometry(trimesh.Trimesh(V, np.array([[0, 1, 2], [0, 2, 3]]), visual=vis, process=False), node_name=nm, geom_name=nm)
    prof = cov.mean(1)   # 0행 = 위
    stats['walls'].append(dict(name=nm, tower=w['tower'], length_m=round(w['L'], 2), height_m=round(z1 - z0, 2), normal=[round(float(x), 4) for x in w['n']],
                               azimuth_deg=round(math.degrees(math.atan2(w['n'][0], w['n'][1])) % 360, 1), covered=round(float(cov.mean()), 4),
                               seen=round(float(w['SEEN'].mean()), 4), depth_present=round(float(w['DEP'].mean()), 4),
                               two_views=round(float(two.mean()), 4), diff_median=round(float(np.median(diff)), 1) if len(diff) else None,
                               cams=int(len(np.unique(cam1[cov]))), cover_by_height=[round(float(prof[j:j + 10].mean()), 3) for j in range(0, len(prof), 10)]))
for k, r, z1 in roofs:
    F = earclip(r)
    V = np.c_[r, np.full(len(r), z1)]
    m = trimesh.Trimesh(V, F, process=False)
    m.visual = trimesh.visual.ColorVisuals(m, face_colors=np.tile([*ROOF_RGB, 255], (len(F), 1)).astype(np.uint8))
    scene.add_geometry(m, node_name=f'{k}_roof', geom_name=f'{k}_roof')
_orig_append = tgl._append_image


def _append_jpeg_bytes(img, tree, buffer_items, extension_webp):
    fn = getattr(img, 'filename', '')
    if getattr(img, 'format', None) == 'JPEG' and fn and os.path.exists(fn):
        index = tgl._buffer_append(buffer_items, open(fn, 'rb').read())
        tree['images'].append({'bufferView': index, 'mimeType': 'image/jpeg'})
        return len(tree['images']) - 1
    return _orig_append(img, tree, buffer_items, extension_webp)


tgl._append_image = _append_jpeg_bytes
glb = scene.export(file_type='glb')
tgl._append_image = _orig_append
open(os.path.join(out, 'mass.glb'), 'wb').write(glb)

# 4) 동별 · 전체 덮임, 시점별 사진 면 비율 (가림 무시, 보이는 넓이 = 넓이 × cos)
def views_share(view_dirs):
    res = {}
    for nm, d in view_dirs.items():
        d = np.asarray(d, float); d /= np.linalg.norm(d)
        wall_w = sum(s_['length_m'] * s_['height_m'] * max(0.0, -(d[0] * s_['normal'][0] + d[1] * s_['normal'][1])) for s_ in stats['walls'])
        wall_c = sum(s_['length_m'] * s_['height_m'] * max(0.0, -(d[0] * s_['normal'][0] + d[1] * s_['normal'][1])) * s_['covered'] for s_ in stats['walls'])
        roof_w = sum(abs(signed_area(r)) for _k, r, _z in roofs) * max(0.0, -d[2])
        tot = wall_w + roof_w
        res[nm] = dict(direction=[round(float(x), 3) for x in d], wall_share=round(wall_w / tot, 3), photo_share=round(wall_c / tot, 3), roof_share=round(roof_w / tot, 3))
    return res


per = {}
for k in towers:
    ws_ = [s_ for s_ in stats['walls'] if s_['tower'] == k]
    A = sum(s_['length_m'] * s_['height_m'] for s_ in ws_)
    per[k] = dict(walls=len(ws_), wall_area_m2=round(A), covered=round(sum(s_['length_m'] * s_['height_m'] * s_['covered'] for s_ in ws_) / A, 3),
                  two_views=round(sum(s_['length_m'] * s_['height_m'] * s_['two_views'] for s_ in ws_) / A, 3),
                  seen=round(sum(s_['length_m'] * s_['height_m'] * s_['seen'] for s_ in ws_) / A, 3),
                  depth_present=round(sum(s_['length_m'] * s_['height_m'] * s_['depth_present'] for s_ in ws_) / A, 3))
stats['towers'] = per
A = sum(s_['length_m'] * s_['height_m'] for s_ in stats['walls'])
stats['all'] = dict(wall_area_m2=round(A), covered=round(sum(s_['length_m'] * s_['height_m'] * s_['covered'] for s_ in stats['walls']) / A, 3),
                    diff_median_of_walls=float(np.median([s_['diff_median'] for s_ in stats['walls'] if s_['diff_median'] is not None])))
stats['views'] = views_share({'top (수직)': (0, 0, -1), 'aerial_45 (남서쪽에서 45°)': (1, 1, -1.414), 'aerial_45 (남동쪽에서 45°)': (-1, 1, -1.414),
                              'aerial_45 (북동쪽에서 45°)': (-1, -1, -1.414), 'aerial_45 (북서쪽에서 45°)': (1, -1, -1.414)})
json.dump(stats, open(os.path.join(out, 'stats.json'), 'w'), ensure_ascii=False, indent=1)
print(f'GLB {len(glb) / 1e6:.1f} MB → {out}/mass.glb')
print('동별 덮임:', {k: v['covered'] for k, v in per.items()}, '· 전체', stats['all'])
print('동별 사진에 들어온 비율:', {k: v['seen'] for k, v in per.items()}, '· 깊이가 있던 비율:', {k: v['depth_present'] for k, v in per.items()})
for nm, v in stats['views'].items():
    print(f'  {nm}: 벽 {v["wall_share"]:.2f} · 사진 {v["photo_share"]:.2f} · 지붕 {v["roof_share"]:.2f}')
