"""단지 전체 MVS (COLMAP PatchMatch, CUDA). SfM 조각마다 작업 폴더 → 깊이 지도 → 합친 점 → v5 좌표 npz.
사용: venv-mvs/bin/python -I tools/mvs_full.py <조각 id,…> [--max-size 1600] [--src 10] [--min-shared 8] [--gpu 0] [--no-check]
- 자세: 조각의 SfM 모델 (work/sfm_full/sparse/<id>, 재투영 0.5–1.3 px). 맞춤 변환: eval_<id>.json (중력 + GPS 수평 닮음 + 높이 원점), 점 = M p + T.
- 영상: 조각에 등록된 파노라마의 옆면 4장 (front · right · back · left; top 은 하늘이 많아 뺀다). 2048 px → PatchMatch 1600 px (시험 구역과 같음).
- 시험 구역 (mvs_test.py) 에서 배운 함정을 처음부터 피한다:
  - pycolmap 4.2.1 PatchMatch 가 링크 영상에서 IsGrey 검사로 죽음 → 작업 폴더 영상을 회색조 사본으로, 합치기 전에 컬러 사본으로 바꾼다.
  - undistort_images(image_names=…) 는 짝을 작업 폴더 밖 영상에서 고른다 → patch-match.cfg 를 직접 쓴다.
  - 원본 영상의 1단계 (photometric) 깊이가 없으면 2단계가 죽는다 → 원본은 기준 영상 안에서만 고르고, 바뀌지 않을 때까지 거른다.
- 짝: 같은 조각 SfM 점을 --min-shared 개 (기본 8) 이상 함께 본 영상, 많은 순 최대 --src 장 (기본 10). 2장 미만이면 기준에서 뺀다.
  시험 구역은 15개 · 20장 (중앙 7장) 이었다. 작은 조각은 SfM 점이 적어 15개면 기준이 반 넘게 빠지고, 원본이 많을수록 시간이 늘어 10장에서 자른다.
- 메모리: PatchMatch 캐시 8 GB, 합치기는 LRU 캐시 12 GB (기본값은 모든 지도를 올려 큰 조각은 수십 GB).
- 이어 하기: COLMAP 은 이미 있는 깊이 지도를 건너뛴다. 끝난 조각 (npz 있음) 은 건너뛴다. 조각이 끝나면 1단계 지도를 지운다 (2단계 지도는 남김).
- 조각이 끝날 때마다 (--no-check 가 없으면) facade_check.py · floor_period.py 를 ~/apt-recon/venv 로 돌려 work/mvs_full/check/ 에 둔다.
- 결과: work/mvs_full/m<id>/ (작업 폴더, mvs.json = 영상 · 기준 · 짝 · 시간 · 점 수), m<id>.npz (P v5 좌표 float32, C 색 uint8),
  m<id>_check.npz (P, C = 파노라마 자리, track; facade_check 입력 형식).
- 2026-11-09 더함 (수집 전부 판):
  - 구역: id 를 '<조각>t<k>' (예 0t3) 로 주면 <MVS 폴더>/tiles_<조각>.json (tools/mvs_tiles.py) 의 구역 k 파노라마만 한 작업 폴더로 돌린다.
    한 작업 폴더에 다 넣으면 1단계 지도를 모두 쓴 뒤 2단계를 써서 기준 1장당 약 82 MB 가 쌓인다 (5천 장이면 약 460 GB).
    구역 결과 (m<조각>t<k>.npz) 는 조각의 모든 구역이 끝나면 m<조각>.npz · m<조각>_check.npz · m<조각>/mvs.json 으로 합치고, 점검은 합친 것에만 한다.
  - --min-angle <도> (기본 0 = 옛 판과 같음): 원본 짝을 셀 때 두 카메라에서 본 각이 이 값 이상인 공유 점만 센다.
    같은 자리에서 날짜만 다른 사진은 시차가 없어 깊이를 못 잰다 (강건 손실 SfM 동쪽: 공유 점 수로 고른 원본의 6.3 % 가 1 m 안, 3° 면 3.4 %).
  - PatchMatch 전에 디스크 여유가 기준 수 × 0.09 GB + 30 GB 보다 적으면 멈춘다 (종료 코드 3).
"""
import glob, json, os, shutil, subprocess, sys, time
import numpy as np
from PIL import Image
import pycolmap

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.abspath(os.path.join(HERE, '..', 'work'))
SFM = os.path.abspath(os.environ.get('SV_SFM') or os.path.join(D, 'sfm_full')); OUT = os.path.abspath(os.environ.get('SV_MVS') or os.path.join(D, 'mvs_full')); CHK = os.path.join(OUT, 'check')   # SV_SFM · SV_MVS (2026-11-09): 수집 전부 판은 work/sfm_all · work/mvs_all
V5 = '/home/doohbu/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json'
APY = '/home/doohbu/apt-recon/venv/bin/python'
arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
MIDS = sys.argv[1].split(','); MX = arg('--max-size', 1600); NSRC = arg('--src', 10); MINSH = arg('--min-shared', 8); GPU = arg('--gpu', '0')
MINANG = arg('--min-angle', 0.0)
SIDES = ('front', 'right', 'back', 'left')
os.makedirs(CHK, exist_ok=True)


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def pairs(rec, names, nsrc, minsh, min_angle=0.0):
    """기준 영상과 원본 짝. 원본은 기준 영상 안에서만 고르고, 원본이 2장 미만인 기준을 빼며 바뀌지 않을 때까지 되풀이.
    min_angle > 0 (도) 이면 두 카메라에서 본 각이 min_angle 이상인 공유 점만 센다 (2026-11-09)."""
    name2id = {im.name: iid for iid, im in rec.images.items()}
    ids = [name2id[n] for n in names if n in name2id]
    idset = set(ids); co = {i: {} for i in ids}
    cen = {i: np.asarray(rec.images[i].projection_center()) for i in ids} if min_angle > 0 else None
    cmax = np.cos(np.radians(min_angle))
    for p in rec.points3D.values():
        obs = list({e.image_id for e in p.track.elements if e.image_id in idset})
        if len(obs) < 2:
            continue
        if cen is not None:
            r = np.array([cen[o] for o in obs]) - np.asarray(p.xyz); r /= np.linalg.norm(r, axis=1, keepdims=True); g = r @ r.T
        for ai, a in enumerate(obs):
            for bi, b in enumerate(obs):
                if a != b and (cen is None or g[ai, bi] <= cmax):
                    co[a][b] = co[a].get(b, 0) + 1
    refs = set(ids)
    while True:
        src = {i: [b for b, c in sorted(co[i].items(), key=lambda kv: (-kv[1], kv[0])) if c >= minsh and b in refs][:nsrc] for i in refs}
        keep = {i for i in refs if len(src[i]) >= 2}
        if keep == refs:
            return [i for i in ids if i in refs], src
        refs = keep


def read_ply(path):
    """COLMAP 이 쓴 binary PLY (x y z [nx ny nz] red green blue) → (P float64, C uint8). 2026-11-09 더함: 점이 수천만 개면 points3D 를 하나씩 도는 길이 느려서."""
    T = {'float': '<f4', 'float32': '<f4', 'double': '<f8', 'float64': '<f8', 'uchar': 'u1', 'uint8': 'u1', 'char': 'i1', 'int8': 'i1',
         'int': '<i4', 'int32': '<i4', 'uint': '<u4', 'uint32': '<u4', 'short': '<i2', 'int16': '<i2', 'ushort': '<u2', 'uint16': '<u2'}
    with open(path, 'rb') as f:
        assert f.readline().strip() == b'ply'
        n, props, fmt = 0, [], None
        while True:
            line = f.readline().decode('ascii').strip()
            if line.startswith('format'):
                fmt = line.split()[1]
            elif line.startswith('element vertex'):
                n = int(line.split()[2])
            elif line.startswith('property'):
                _, t, name = line.split(); props.append((name, T[t]))
            elif line == 'end_header':
                break
        assert fmt == 'binary_little_endian', fmt
        a = np.fromfile(f, dtype=np.dtype(props), count=n)
    return (np.stack([a['x'], a['y'], a['z']], 1).astype(np.float64),
            np.stack([a['red'], a['green'], a['blue']], 1).astype(np.uint8))


def set_images(ws, names, mode):
    """작업 폴더 영상을 원본에서 회색조 ('L') 또는 컬러 ('RGB') 사본으로 (이미 그 모드면 둔다)."""
    for n in names:
        p = os.path.join(ws, 'images', n)
        if os.path.exists(p) and not os.path.islink(p):
            with Image.open(p) as im:
                if im.mode == mode:
                    continue
        src = os.path.realpath(os.path.join(SFM, 'images', n))
        if os.path.lexists(p):
            os.unlink(p)
        Image.open(src).convert(mode).save(p, quality=95)


def parent_tile(mid):
    """'0t3' → ('0', 3) = 조각 0 의 구역 3, '5' → ('5', None)."""
    if 't' in mid:
        p, k = mid.split('t'); return p, int(k)
    return mid, None


def run_check(tag, n_points):
    """벽 · 높이 · 층 간격 (CPU, 실패해도 다음으로)."""
    if '--no-check' in sys.argv or n_points <= 1000:
        return
    pre = os.path.join(CHK, f'm{tag}_facade')
    r1 = subprocess.run([APY, '-I', os.path.join(HERE, 'facade_check.py'), os.path.join(OUT, f'm{tag}_check.npz'),
                         os.path.join(D, 'vworld_outlines.json'), V5, pre, '--title', f'MVS fragment {tag}', '--max-points', '8000000'], capture_output=True, text=True)
    r2 = subprocess.run([APY, '-I', os.path.join(HERE, 'floor_period.py'), os.path.join(OUT, f'm{tag}_check.npz'), pre + '.json',
                         os.path.join(CHK, f'm{tag}_floor.json'), '--max-points', '6000000'], capture_output=True, text=True)
    log(f'조각 {tag}: 점검 rc {r1.returncode}/{r2.returncode}')
    for line in (r1.stdout.strip().splitlines()[:1] + r2.stdout.strip().splitlines()):
        log('   ', line[:200])
    if r1.returncode or r2.returncode:
        log('   ', (r1.stderr + r2.stderr)[-600:])


for mid in MIDS:
    ws = os.path.join(OUT, f'm{mid}'); npz = os.path.join(OUT, f'm{mid}.npz'); infop = os.path.join(ws, 'mvs.json')
    if os.path.exists(npz):
        log(f'조각 {mid}: 이미 끝남, 건너뜀'); continue
    par, tk = parent_tile(mid)
    rec = pycolmap.Reconstruction(os.path.join(SFM, 'sparse', par))
    names = sorted(im.name for im in rec.images.values() if im.has_pose and im.name.split('/')[0] in SIDES)
    if tk is not None:
        keep = set(json.load(open(os.path.join(OUT, f'tiles_{par}.json')))['tiles'][tk]['pids'])
        names = [n for n in names if n.split('/')[1][:-4] in keep]
    info = json.load(open(infop)) if os.path.exists(infop) else {'model': mid, 'parent': par, 'tile': tk, 'max_image_size': MX, 'nsrc_max': NSRC,
                                                                  'min_shared': MINSH, 'min_angle': MINANG, 'seconds': {}}
    log(f'조각 {mid}: 옆면 영상 {len(names)}장')
    # 1) 작업 폴더 + 회색조 사본 + 짝
    if not os.path.exists(os.path.join(ws, 'pairs.done')):
        t = time.time()
        if os.path.exists(ws):
            shutil.rmtree(ws)
        pycolmap.undistort_images(ws, os.path.join(SFM, 'sparse', par), os.path.join(SFM, 'images'), image_names=names,
                                  copy_policy=pycolmap.FileCopyType.softlink, num_patch_match_src_images=NSRC)
        set_images(ws, names, 'L')
        wrec = pycolmap.Reconstruction(os.path.join(ws, 'sparse'))
        refs, src = pairs(wrec, names, NSRC, MINSH, MINANG)
        pm, fu = [], []
        for i in refs:
            pm += [wrec.images[i].name, ', '.join(wrec.images[b].name for b in src[i])]; fu.append(wrec.images[i].name)
        open(os.path.join(ws, 'stereo', 'patch-match.cfg'), 'w').write('\n'.join(pm) + '\n')
        open(os.path.join(ws, 'stereo', 'fusion.cfg'), 'w').write('\n'.join(fu) + '\n')
        ns = [len(src[i]) for i in refs]
        info.update(images=len(names), refs=len(refs), src_median=int(np.median(ns)) if ns else 0, src_max=max(ns) if ns else 0,
                    src_total=int(sum(ns)))
        info['seconds']['workspace'] = round(time.time() - t)
        json.dump(info, open(infop, 'w'), indent=1); open(os.path.join(ws, 'pairs.done'), 'w').close()
    log(f"조각 {mid}: 기준 {info['refs']}장 · 원본 짝 중앙 {info['src_median']} (최대 {info['src_max']}, 합 {info['src_total']})")
    if info['refs'] == 0:
        log(f'조각 {mid}: 기준 영상 없음, 건너뜀'); continue
    # 2) PatchMatch (1단계 photometric → 2단계 geometric, 한 번에). 회색조여야 한다.
    if not os.path.exists(os.path.join(ws, 'pm.done')):
        need, free = info['refs'] * 0.09 + 30, shutil.disk_usage(OUT).free / 1e9
        if free < need:
            log(f'조각 {mid}: 디스크 여유 {free:.0f} GB < 필요 {need:.0f} GB, 멈춤'); sys.exit(3)
        set_images(ws, names, 'L')
        t = time.time()
        po = pycolmap.PatchMatchOptions(); po.max_image_size = MX; po.gpu_index = GPU
        po.geom_consistency = True; po.num_iterations = 5; po.filter = True; po.cache_size = 8.0
        pycolmap.patch_match_stereo(ws, options=po)
        ng = len(glob.glob(os.path.join(ws, 'stereo', 'depth_maps', '*', '*.geometric.bin')))
        info['seconds']['patch_match'] = info['seconds'].get('patch_match', 0) + round(time.time() - t); info['geometric_maps'] = ng
        json.dump(info, open(infop, 'w'), indent=1); open(os.path.join(ws, 'pm.done'), 'w').close()
        log(f"조각 {mid}: PatchMatch {info['seconds']['patch_match']}초 (기준 1장당 {info['seconds']['patch_match'] / info['refs']:.1f}초), 2단계 지도 {ng}장")
    # 3) 컬러 사본 → 합치기 → v5 좌표
    t = time.time()
    set_images(ws, names, 'RGB')
    fo = pycolmap.StereoFusionOptions(); fo.max_image_size = MX; fo.min_num_pixels = 3; fo.use_cache = True; fo.cache_size = 12.0
    fused = pycolmap.stereo_fusion(os.path.join(ws, 'fused_color.ply'), ws, options=fo, output_type='PLY')
    try:
        P, C = read_ply(os.path.join(ws, 'fused_color.ply'))
        assert len(P) == fused.num_points3D(), (len(P), fused.num_points3D())
    except Exception as e:
        log(f'조각 {mid}: PLY 읽기 실패 ({e}), points3D 로 읽음')
        pts = fused.points3D
        P = np.array([p.xyz for p in pts.values()], np.float64).reshape(-1, 3); C = np.array([p.color for p in pts.values()], np.uint8).reshape(-1, 3)
        del pts
    del fused
    ev = json.load(open(os.path.join(SFM, f'eval_{par}.json'))); M = np.array(ev['transform']['M']); T = np.array(ev['transform']['T'])
    Pw = (P @ M.T + T).astype(np.float32)
    al = np.load(os.path.join(SFM, f'aligned_{par}.npz'))
    np.savez_compressed(os.path.join(OUT, f'm{mid}_check.npz'), P=Pw, C=al['pano_C'], track=np.full(len(Pw), 3, np.int16))
    np.savez_compressed(npz, P=Pw, C=C)
    info['seconds']['fusion'] = round(time.time() - t); info['points'] = int(len(Pw))
    info['bbox_v5'] = [Pw.min(0).round(1).tolist(), Pw.max(0).round(1).tolist()] if len(Pw) else None
    # 4) 1단계 지도 지우기 (2단계 · 합치기에만 필요했다)
    freed = 0
    for f in glob.glob(os.path.join(ws, 'stereo', '*_maps', '*', '*.photometric.bin')):
        freed += os.path.getsize(f); os.remove(f)
    info['photometric_freed_gb'] = round(freed / 1e9, 1)
    json.dump(info, open(infop, 'w'), indent=1)
    log(f"조각 {mid}: 합치기 {info['seconds']['fusion']}초, 점 {len(Pw):,}, 1단계 지도 {info['photometric_freed_gb']} GB 지움")
    # 5) 벽 · 높이 · 층 간격 (구역은 합친 뒤에 한 번)
    if tk is None:
        run_check(mid, len(Pw))
# 6) 구역 합치기: 조각의 모든 구역이 끝났으면 m<조각>.npz · m<조각>_check.npz · m<조각>/mvs.json 을 만들고 점검한다.
for par in sorted({parent_tile(m)[0] for m in MIDS if parent_tile(m)[1] is not None}):
    nt = len(json.load(open(os.path.join(OUT, f'tiles_{par}.json')))['tiles'])
    parts = [os.path.join(OUT, f'm{par}t{k}.npz') for k in range(nt)]
    if os.path.exists(os.path.join(OUT, f'm{par}.npz')):
        log(f'조각 {par}: 구역 합친 결과가 이미 있음'); continue
    done = [os.path.exists(f) for f in parts]
    if not all(done):
        log(f'조각 {par}: 구역 {sum(done)}/{nt} 끝, 합치기는 미룸'); continue
    P = np.concatenate([np.load(f)['P'] for f in parts]); C = np.concatenate([np.load(f)['C'] for f in parts])
    al = np.load(os.path.join(SFM, f'aligned_{par}.npz'))
    np.savez_compressed(os.path.join(OUT, f'm{par}_check.npz'), P=P, C=al['pano_C'], track=np.full(len(P), 3, np.int16))
    np.savez_compressed(os.path.join(OUT, f'm{par}.npz'), P=P, C=C)
    infos = [json.load(open(os.path.join(OUT, f'm{par}t{k}', 'mvs.json'))) for k in range(nt)]
    sec = {}
    for i in infos:
        for k, v in i['seconds'].items():
            sec[k] = sec.get(k, 0) + v
    os.makedirs(os.path.join(OUT, f'm{par}'), exist_ok=True)
    json.dump({'model': par, 'tiles': nt, 'max_image_size': MX, 'nsrc_max': NSRC, 'min_shared': MINSH, 'min_angle': MINANG,
               'images': sum(i.get('images', 0) for i in infos), 'refs': sum(i.get('refs', 0) for i in infos), 'points': int(len(P)), 'seconds': sec,
               'per_tile': [{k: i.get(k) for k in ('tile', 'images', 'refs', 'src_median', 'points', 'seconds', 'geometric_maps', 'photometric_freed_gb')} for i in infos]},
              open(os.path.join(OUT, f'm{par}', 'mvs.json'), 'w'), indent=1)
    log(f'조각 {par}: 구역 {nt}개 합침, 점 {len(P):,}')
    run_check(par, len(P))
log('모두 끝')
