"""네이버 거리뷰 큐브맵 → COLMAP SfM (pycolmap 4.2.1, CPU). 한 파노라마 = rig 한 틀 (면 5장, 중심 같음, 상대 회전 고정).

사용: ~/apt-recon/venv/bin/python -I sfm_rig.py --panos <panos 폴더> --index <index.csv> --out <폴더>
        [--bbox x0,y0,x1,y1] [--ids a,b,...] [--faces front,right,back,left,top] [--pair-radius 40]
        [--max-size 2048] [--features 8192] [--threads 12] [--prior-xy 3] [--prior-z 20] [--mapper incremental|global]
- 면: PINHOLE f = W/2, 주점 = 가운데 (face_check.py 로 90° 확인), 내부값은 고정 (BA 에서 안 고침).
- 자세 사전값: 위경도 → v5 지역 xy, z = 땅 높이 모름 → 0 에 큰 분산 (--prior-z). 네이버 고도 값 (40.0) 은 쓰지 않는다.
- 짝: 파노라마 중심 거리 ≤ --pair-radius 인 두 파노라마의 모든 면 짝 (같은 틀 안 짝은 뺀다).
- 결과: <out>/sparse/<n>/ (COLMAP 모델), <out>/stats.json. 사진은 <out>/images/ 에 원본 심볼릭 링크로만 둔다.
- 2026-11-09 더함 (수집 전부로 다시 돌리기):
  - --gpu: 특징 · 짝 맞추기를 GPU 로 (pycolmap CUDA 판, venv-mvs). 시험 24곳: 특징 0.04초/장, 짝 120개/초, GPU 메모리 최대 5.7 GB.
  - --resume: database 를 지우지 않는다. 특징이 있는 영상과 이미 맞춘 짝은 COLMAP 이 건너뛴다. --no-map: 짝 맞추기까지만.
  - --air-pairs: 항공 · 드론 (종류 AIR · DRONE) 은 서로 모든 면 짝을 짓고, 땅 사진과는 짝을 짓지 않는다 (300 m 높이 · 400 m 밖).
  - --map-only (--resume 과 함께): 특징 · 짝은 database 것을 그대로 쓰고 지도만 만든다.
  - 면이 --max-size 보다 작으면 (항공 1024 px) <out>/resized/ 에 키운 사본을 두고 링크한다. 그래야 한 폴더 한 카메라 (f = W/2) 가 맞는다.
  - --use-prior: 지도 만들기 번들 조정에 GPS 위치 사전값 (database 의 것, xy σ 3 m · z σ 20 m) 을 넣는다.
    사전값 없이 만든 수집 전부 SfM (work/sfm_all) 의 큰 조각은 축척이 4천 배 다른 덩어리가 이어 붙어 GPS 와 맞지 않았다.
  - --prior-loss: 사전값 손실. cauchy (강건, 기본) 는 멀리 벗어난 틀을 이상값으로 보고 끌어오지 않는다.
    work/sfm_allp (cauchy) 에서 서쪽 430곳이 4,500배 크게 지어진 채 남았다. squared 는 COLMAP 기본값이고 모든 틀을 GPS 쪽으로 끈다.
    work/sfm_allq (squared) 는 서쪽은 맞았으나 동쪽이 축척이 제각각인 덩어리로 갈렸다 (12절).
  - --ids · --bbox 를 주면 지도에도 고른 파노라마의 면만 넣는다 (image_names). --map-only 로 큰 database 의 일부만 다시 지을 때 쓴다.
"""
import argparse, csv, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pycolmap
import cube


def rows_from_index(index):
    return [r for r in csv.DictReader(open(index, encoding='utf-8')) if r.get('폴더')]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panos', required=True); ap.add_argument('--index', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--bbox'); ap.add_argument('--ids')
    ap.add_argument('--faces', default='front,right,back,left,top')
    ap.add_argument('--pair-radius', type=float, default=40.0)
    ap.add_argument('--max-size', type=int, default=2048); ap.add_argument('--features', type=int, default=8192)
    ap.add_argument('--threads', type=int, default=12)
    ap.add_argument('--prior-xy', type=float, default=3.0); ap.add_argument('--prior-z', type=float, default=20.0)
    ap.add_argument('--no-prior', action='store_true')
    ap.add_argument('--mapper', default='incremental')
    ap.add_argument('--feature-type', default='SIFT')
    ap.add_argument('--prune-angle', type=float, default=0.0, help='0 = 모든 면 짝. 아니면 옆면 짝은 네이버 방향으로 본 광축 차가 이 각도 이하만, top 은 --top-radius 안만')
    ap.add_argument('--top-radius', type=float, default=20.0)
    ap.add_argument('--gpu', action='store_true'); ap.add_argument('--resume', action='store_true'); ap.add_argument('--no-map', action='store_true')
    ap.add_argument('--air-pairs', action='store_true')
    ap.add_argument('--map-only', action='store_true', help='database 의 특징 · 짝을 그대로 쓰고 지도만 (--resume 과 함께)')
    ap.add_argument('--use-prior', action='store_true', help='지도 만들기 번들 조정에 GPS 위치 사전값을 넣는다')
    ap.add_argument('--prior-loss', choices=('cauchy', 'squared'), default='cauchy', help='사전값 손실 (cauchy = 강건, squared = COLMAP 기본)')
    a = ap.parse_args()
    faces = a.faces.split(',')
    out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    rows = rows_from_index(a.index)
    seen = set(); sel = []
    for r in rows:
        pid = r['pano_id']
        if pid in seen:
            continue
        x, y = cube.local_xy(float(r['경도']), float(r['위도'])); x, y = float(x), float(y)
        if a.ids and pid not in a.ids.split(','):
            continue
        if a.bbox:
            x0, y0, x1, y1 = map(float, a.bbox.split(','))
            if not (x0 <= x <= x1 and y0 <= y <= y1):
                continue
        if not all(os.path.exists(os.path.join(a.panos, pid, f + '.jpg')) for f in faces):
            continue
        seen.add(pid)
        sel.append({'pid': pid, 'x': x, 'y': y, 'heading': float(r['방향_deg']), 'date': r['촬영일시_네이버값'],
                    'type': r['종류'], 'is3d': r['3D'], 'bundle': r.get('묶음', ''), 'branch': r.get('갈래', '')})
    print(f'파노라마 {len(sel)}개, 면 {len(faces)}장씩', flush=True)
    img_dir = os.path.join(out, 'images')
    from PIL import Image
    nres = 0
    for f in faces:
        os.makedirs(os.path.join(img_dir, f), exist_ok=True)
        for s in sel:
            dst = os.path.join(img_dir, f, s['pid'] + '.jpg')
            if not os.path.lexists(dst):
                src = os.path.join(os.path.abspath(a.panos), s['pid'], f + '.jpg')
                with Image.open(src) as im:
                    small = max(im.size) < a.max_size
                    if small:   # 항공 1024 px → 키운 사본 (원본 폴더는 건드리지 않는다)
                        rp = os.path.join(out, 'resized', s['pid'], f + '.jpg'); os.makedirs(os.path.dirname(rp), exist_ok=True)
                        im.convert('RGB').resize((a.max_size, a.max_size), Image.BICUBIC).save(rp, quality=95); src = rp; nres += 1
                os.symlink(src, dst)
    if nres:
        print(f'작은 면 {nres}장을 {a.max_size} px 로 키움 (resized/)', flush=True)
    names = [f'{f}/{s["pid"]}.jpg' for s in sel for f in faces]
    db_path = os.path.join(out, 'database.db'); rig_done = os.path.join(out, 'rig.done')
    if not a.resume:
        for q in (db_path, rig_done):
            if os.path.exists(q):
                os.remove(q)
    t0 = time.time()
    W = a.max_size
    ro = pycolmap.ImageReaderOptions()
    ro.camera_model = 'PINHOLE'
    ro.camera_params = f'{W/2},{W/2},{W/2},{W/2}'
    eo = pycolmap.FeatureExtractionOptions()
    eo.max_image_size = W
    eo.num_threads = a.threads
    eo.use_gpu = a.gpu; eo.gpu_index = '0'
    if a.feature_type == 'SIFT':
        eo.sift.max_num_features = a.features
    else:
        eo.type = getattr(pycolmap.FeatureExtractorType, a.feature_type)
    if not a.map_only:
        pycolmap.extract_features(db_path, img_dir, image_names=names, camera_mode=pycolmap.CameraMode.PER_FOLDER,
                                  reader_options=ro, extraction_options=eo)
    t_ext = time.time() - t0
    print(f'특징 {t_ext:.0f}초', flush=True)
    # rig: front = 기준 센서. cam_from_rig = R_face · R_front^T (회전만)
    Rf = cube.face_R('front', 0.0)
    cams = []
    for f in faces:
        c = pycolmap.RigConfigCamera()
        c.image_prefix = f + '/'
        if f == 'front':
            c.ref_sensor = True
        else:
            R = cube.face_R(f, 0.0) @ Rf.T
            c.cam_from_rig = pycolmap.Rigid3d(pycolmap.Rotation3d(R), np.zeros(3))
        cams.append(c)
    rc = pycolmap.RigConfig(); rc.cameras = cams
    db = pycolmap.Database.open(db_path)
    if not os.path.exists(rig_done):
        pycolmap.apply_rig_config([rc], db)
    # 자세 사전값 (front 사진에 붙인다)
    if not a.no_prior and not os.path.exists(rig_done):
        by_name = {im.name: im for im in db.read_all_images()}
        cov = np.diag([a.prior_xy ** 2, a.prior_xy ** 2, a.prior_z ** 2])
        for s in sel:
            im = by_name[f'front/{s["pid"]}.jpg']
            pp = pycolmap.PosePrior()
            pp.corr_data_id = pycolmap.data_t(pycolmap.sensor_t(pycolmap.SensorType.CAMERA, im.camera_id), im.image_id)
            pp.position = np.array([s['x'], s['y'], 0.0])
            pp.position_covariance = cov
            pp.coordinate_system = pycolmap.PosePriorCoordinateSystem.CARTESIAN
            db.write_pose_prior(pp)
    nfr = db.num_frames(); nrig = db.num_rigs(); npp = db.num_pose_priors()
    db.close()
    open(rig_done, 'w').write(f'rig {nrig} 틀 {nfr} 사전값 {npp}\n')
    print(f'rig {nrig}, 틀 {nfr}, 사전값 {npp}', flush=True)
    # 짝
    pairs = []
    air = [a.air_pairs and s['type'] in ('AIR', 'DRONE') for s in sel]
    for i in range(len(sel)):
        for j in range(i + 1, len(sel)):
            if air[i] or air[j]:
                if air[i] and air[j]:
                    pairs += [(f'{fi}/{sel[i]["pid"]}.jpg', f'{fj}/{sel[j]["pid"]}.jpg') for fi in faces for fj in faces]
                continue
            d = math.hypot(sel[i]['x'] - sel[j]['x'], sel[i]['y'] - sel[j]['y'])
            if d <= a.pair_radius:
                for fi in faces:
                    for fj in faces:
                        if a.prune_angle > 0:
                            if 'top' in (fi, fj):
                                if d > a.top_radius:
                                    continue
                            elif fi != 'bottom' and fj != 'bottom':
                                ai = sel[i]['heading'] + 90 * cube.FACES.index(fi); aj = sel[j]['heading'] + 90 * cube.FACES.index(fj)
                                if abs((ai - aj + 180) % 360 - 180) > a.prune_angle:
                                    continue
                        pairs.append((f'{fi}/{sel[i]["pid"]}.jpg', f'{fj}/{sel[j]["pid"]}.jpg'))
    pf = os.path.join(out, 'pairs.txt')
    open(pf, 'w').write('\n'.join(f'{p} {q}' for p, q in pairs) + '\n')
    mo = pycolmap.FeatureMatchingOptions(); mo.num_threads = a.threads; mo.use_gpu = a.gpu; mo.gpu_index = '0'
    mo.skip_image_pairs_in_same_frame = True
    if a.feature_type != 'SIFT':
        mo.type = pycolmap.FeatureMatcherType.ALIKED_LIGHTGLUE
    po = pycolmap.ImportedPairingOptions(); po.match_list_path = pf
    t1 = time.time()
    if not a.map_only:
        pycolmap.match_image_pairs(db_path, matching_options=mo, pairing_options=po)
    t_match = time.time() - t1
    db = pycolmap.Database.open(db_path)
    n_verified = db.num_verified_image_pairs(); db.close()
    print(f'짝 {len(pairs)}, 검증된 짝 {n_verified}, 맞추기 {t_match:.0f}초', flush=True)
    if a.no_map:
        air_ids = {s['pid'] for s, f in zip(sel, air) if f}
        json.dump({'sel': sel, 'panos': len(sel), 'images': len(names), 'pairs': len(pairs), 'air_pairs': sum(1 for p, q in pairs if p.split('/')[1][:-4] in air_ids),
                   'seconds': {'extract': round(t_ext), 'match': round(t_match)}, 'options': vars(a), 'pycolmap': pycolmap.__version__},
                  open(os.path.join(out, 'stats_match.json'), 'w'), ensure_ascii=False, indent=1)
        return
    sp = os.path.join(out, 'sparse'); os.makedirs(sp, exist_ok=True)
    t2 = time.time()
    if a.mapper == 'global':
        go = pycolmap.GlobalPipelineOptions(); go.num_threads = a.threads
        recs = pycolmap.global_mapping(db_path, img_dir, sp, options=go)
    else:
        io = pycolmap.IncrementalPipelineOptions()
        io.num_threads = a.threads
        io.ba_refine_focal_length = False; io.ba_refine_principal_point = False; io.ba_refine_extra_params = False
        io.ba_refine_sensor_from_rig = False
        io.mapper.abs_pose_refine_focal_length = False; io.mapper.abs_pose_refine_extra_params = False
        io.multiple_models = True; io.min_model_size = 3
        # 위치 사전값을 쓰는 맞춤은 촬영 자리가 거의 한 줄이면 실패한다 (시험 1 에서 'Alignment w.r.t. prior positions failed').
        # 그래서 기본은 사전값 없이 만들고, 맞춤은 eval_sfm.py (중력 + GPS 수평 닮음) 에서 한다. 사전값은 database 에만 남긴다.
        # --use-prior 면 번들 조정에 사전값을 넣는다 (넓게 퍼진 묶음용, 2026-11-09).
        io.use_prior_position = a.use_prior
        if a.use_prior:
            io.use_robust_loss_on_prior_position = a.prior_loss == 'cauchy'
        if a.ids or a.bbox:   # database 에 다른 영상이 있어도 고른 파노라마의 면만 지도에 넣는다 (2026-11-09, --map-only 로 일부만 다시)
            io.image_names = names
        recs = pycolmap.incremental_mapping(db_path, img_dir, sp, options=io)
    t_map = time.time() - t2
    st = {'panos': len(sel), 'faces': faces, 'images': len(names), 'pairs': len(pairs), 'verified_pairs': n_verified,
          'seconds': {'extract': round(t_ext), 'match': round(t_match), 'map': round(t_map)},
          'options': vars(a), 'pycolmap': pycolmap.__version__, 'models': []}
    for k, rec in sorted(recs.items(), key=lambda kv: -kv[1].num_reg_images()):
        st['models'].append({'id': int(k), 'reg_images': rec.num_reg_images(), 'reg_frames': rec.num_reg_frames() if hasattr(rec, 'num_reg_frames') else None,
                             'points3D': rec.num_points3D(), 'mean_reproj_px': round(rec.compute_mean_reprojection_error(), 3),
                             'mean_track_len': round(rec.compute_mean_track_length(), 2)})
    json.dump({'sel': sel, **st}, open(os.path.join(out, 'stats.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(st['models'], ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
