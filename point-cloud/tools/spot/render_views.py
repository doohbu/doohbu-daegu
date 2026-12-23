"""한 지점 DA3 실험 (spot_lab): DA3 에 넣은 회전 뷰를 보기용 그림으로 만들고, Mac 로컬 뷰어용 정적 페이지 자료를 만든다 (내부 전용, 사진 포함).
사용: taskset -c 16-23 ~/apt-recon/venv/bin/python -I work/spot_lab/tools/render_views.py <out 폴더> [--workers 6] [--check-only]
- 판 셋 (모두 파노라마 SXE-8TBCNqMLn0QonR2xRg):
  v18   15-2: 504 px · 화각 90° · 18장. da3.npz 에 DA3 입력 화소 (views) 가 그대로 있어 그것을 쓴다.
  v216  15-6: 1008 px · 화각 90° · 5° 간격 216장. 입력 화소가 저장되지 않아 같은 계산으로 다시 그린다.
  v188  15-8: 1008 px · 화각 52.416° · 고리 9개 188장. 위와 같이 다시 그린다.
- 다시 그리기는 tools/da3_spot.py 의 view_R · sample · render 와 같은 계산이다. 그 파일은 고치지 않고 함수를 옮겨 썼다.
  점검: 같은 계산으로 v18 (504 px) 과 1008 px 시험판 (work/spot_SXE/da3_1008_test, DA3 입력 화소 8장 저장) 을 다시 그려 저장된 입력 화소와 견준다.
- 깊이 그림: 각 판 da3.npz 의 DA3 깊이를 DA3 가 낸 그대로 쓴다 (묶음 축척 · 절대 축척을 고치기 전).
  로그 거리 1.5–60 m 를 파랑 한 색조에 놓는다 (짙을수록 가깝다). DA3 가 하늘로 본 화소는 흰색이다.
- 나오는 것: <out>/<판>/img/<이름>.jpg (보기용 JPEG q90) · thumb/<이름>.jpg (가로 160 px) · depth/<이름>.jpg, <out>/views.js (판 · 뷰 목록 · 초점 거리).
  index.html 은 따로 둔다 (손으로 쓴 정적 페이지, 상대 경로만).
"""
import json, math, os, sys, time
from multiprocessing import Pool
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
R0 = os.path.abspath(os.path.join(HERE, '..', '..', '..'))          # runs/streetview-recon
sys.path.insert(0, os.path.join(R0, 'tools'))
import cube

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
OUT = sys.argv[1]; WORKERS = arg('--workers', 6); CHECK_ONLY = '--check-only' in sys.argv
PID = 'SXE-8TBCNqMLn0QonR2xRg'
FR = {f: cube.face_R(f, 0.0) for f in cube.FACES}
SETS = [
    dict(key='v18', src='work/spot_SXE/da3', res=504, fov=90.0, title='15-2 · 504 px · 화각 90° · 18장'),
    dict(key='v216', src='work/spot_SXE/da3_5deg_1008', res=1008, fov=90.0, title='15-6 · 1008 px · 화각 90° · 216장 (기본 판)'),
    dict(key='v188', src='work/spot_SXE/da3_native', res=1008, fov=52.416, title='15-8 · 1008 px · 화각 52.4° · 188장 (사진 화소 판)'),
]


def view_R(yaw, pitch):
    """tools/da3_spot.py 와 같다: 틀 → 카메라 회전 (행 = 카메라 x · y · z 축). 방위는 앞에서 시계 방향, pitch 는 위가 +."""
    a, p = math.radians(yaw), math.radians(pitch)
    z = np.array([math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), math.sin(p)])
    up = np.array([0, 0, 1.0])
    y = -(up - (up @ z) * z); y /= np.linalg.norm(y)
    return np.stack([np.cross(y, z), y, z])


def sample(faces, dirs):
    """tools/da3_spot.py 와 같다: 틀 방향 (N,3) → 큐브맵 색 (N,3), 쌍선형."""
    col = np.zeros((len(dirs), 3), np.float32); done = np.zeros(len(dirs), bool)
    for f in cube.FACES:
        d = dirs @ FR[f].T
        ok = ~done & (d[:, 2] > 1e-6)
        ok &= (np.abs(d[:, 0]) <= d[:, 2] * 1.0001) & (np.abs(d[:, 1]) <= d[:, 2] * 1.0001)
        if not ok.any():
            continue
        img = faces[f]; Hh, Ww = img.shape[:2]; fx = Ww / 2
        u = fx * d[ok, 0] / d[ok, 2] + Ww / 2 - 0.5; v = fx * d[ok, 1] / d[ok, 2] + Hh / 2 - 0.5
        x0 = np.clip(np.floor(u).astype(int), 0, Ww - 2); y0 = np.clip(np.floor(v).astype(int), 0, Hh - 2)
        ax = np.clip(u - x0, 0, 1)[:, None]; ay = np.clip(v - y0, 0, 1)[:, None]
        col[ok] = img[y0, x0] * (1 - ax) * (1 - ay) + img[y0, x0 + 1] * ax * (1 - ay) + img[y0 + 1, x0] * (1 - ax) * ay + img[y0 + 1, x0 + 1] * ax * ay
        done |= ok
    return col, done


FACES = None


def init_worker():
    global FACES
    FACES = {f: np.asarray(Image.open(os.path.join(R0, 'work', 'panos_all', PID, f + '.jpg')).convert('RGB'), np.float32) for f in cube.FACES}


def render_one(job):
    """(yaw, pitch, res, fov) → uint8 영상 (da3_spot.py render 와 같은 계산)."""
    yaw, pitch, res, fov = job
    fpx = (res / 2) / math.tan(math.radians(fov / 2))
    jj, ii = np.meshgrid(np.arange(res) + 0.5, np.arange(res) + 0.5)
    rays = np.stack([(jj - res / 2) / fpx, (ii - res / 2) / fpx, np.ones_like(jj)], -1).reshape(-1, 3)
    col, ok = sample(FACES, rays @ view_R(yaw, pitch))
    assert ok.all()
    return np.clip(col + 0.5, 0, 255).astype(np.uint8).reshape(res, res, 3)


def save_jpgs(img, path_img, path_thumb):
    im = Image.fromarray(img); im.save(path_img, quality=90)
    t = im.resize((160, 160), Image.LANCZOS); t.save(path_thumb, quality=85)
    return os.path.getsize(path_img)


def render_save(job):
    """다시 그려 바로 저장한다 (큰 영상을 프로세스 사이로 옮기지 않게)."""
    yaw, pitch, res, fov, path_img, path_thumb = job
    return save_jpgs(render_one((yaw, pitch, res, fov)), path_img, path_thumb)


LIGHT = np.array([0xE6, 0xF1, 0xFB], np.float32); DARK = np.array([0x04, 0x2C, 0x53], np.float32)


def depth_rgb(d, sky):
    t = (math.log(60.0) - np.log(np.clip(d, 1e-3, None))) / (math.log(60.0) - math.log(1.5))
    t = np.clip(t, 0, 1)[..., None]
    rgb = LIGHT * (1 - t) + DARK * t
    rgb[sky | ~np.isfinite(d) | (d <= 0)] = 255
    return np.clip(rgb + 0.5, 0, 255).astype(np.uint8)


def main():
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    check = {}
    with Pool(WORKERS, initializer=init_worker) as pool:
        # 점검 1: v18 을 다시 그려 DA3 입력 화소 (da3.npz views) 와 견준다
        a = np.load(os.path.join(R0, 'work/spot_SXE/da3/da3.npz'))
        jobs = [(float(y), float(p), 504, 90.0) for y, p in zip(a['yaw'], a['pitch'])]
        re = pool.map(render_one, jobs)
        diff = np.abs(np.stack(re).astype(int) - a['views'].astype(int))
        check['v18_vs_da3_input'] = dict(views=len(re), max_abs=int(diff.max()), mean_abs=round(float(diff.mean()), 4), share_nonzero=round(float((diff > 0).mean()), 6))
        # 점검 2: 1008 px 시험판 (화각 90°, 입력 화소 8장 저장) 을 다시 그려 견준다
        b = np.load(os.path.join(R0, 'work/spot_SXE/da3_1008_test/da3.npz'))
        jobs = [(float(y), float(p), 1008, 90.0) for y, p in zip(b['yaw'], b['pitch'])]
        re = pool.map(render_one, jobs)
        diff = np.abs(np.stack(re).astype(int) - b['views'].astype(int))
        check['v1008test_vs_da3_input'] = dict(views=len(re), max_abs=int(diff.max()), mean_abs=round(float(diff.mean()), 4), share_nonzero=round(float((diff > 0).mean()), 6))
        print('점검:', json.dumps(check, ensure_ascii=False), f'{time.time() - t0:.0f}초', flush=True)
        if CHECK_ONLY:
            return
        meta = dict(pano=PID, shot='2025-09-11 13:27', sets=[], check=check)
        for S in SETS:
            z = np.load(os.path.join(R0, S['src'], 'da3.npz'))
            names = [str(n) for n in z['names']]; yaws = z['yaw'].astype(float); pits = z['pitch'].astype(float)
            K = z['K']; fpx = float(K[0, 0]); Kp = z['pred_intrinsic']
            res = S['res']; assert z['depth'].shape[1] == res
            for sub in ('img', 'thumb', 'depth'):
                os.makedirs(os.path.join(OUT, S['key'], sub), exist_ok=True)
            paths = [(os.path.join(OUT, S['key'], 'img', n + '.jpg'), os.path.join(OUT, S['key'], 'thumb', n + '.jpg')) for n in names]
            if S['key'] == 'v18':                                         # DA3 입력 화소 그대로
                sizes = [save_jpgs(im, pi, pt) for im, (pi, pt) in zip(z['views'], paths)]
            else:
                sizes = pool.map(render_save, [(y, p, res, S['fov'], pi, pt) for y, p, (pi, pt) in zip(yaws, pits, paths)], chunksize=4)
            D = z['depth']; SKY = z['sky']
            for k, n in enumerate(names):
                Image.fromarray(depth_rgb(D[k], SKY[k])).save(os.path.join(OUT, S['key'], 'depth', n + '.jpg'), quality=88)
            del D, SKY
            views = [dict(name=n, yaw=round(float(y), 3), pitch=round(float(p), 3), f_pred=round(float(Kp[k, 0, 0]), 1)) for k, (n, y, p) in enumerate(zip(names, yaws, pits))]
            meta['sets'].append(dict(key=S['key'], title=S['title'], res=res, fov=S['fov'], f_px=round(fpx, 1), n=len(views), views=views,
                                     img_mb=round(sum(sizes) / 2 ** 20, 1)))
            print(f"{S['key']}: {len(views)}장 · 보기용 JPEG {sum(sizes) / 2 ** 20:.1f} MB · {time.time() - t0:.0f}초", flush=True)
    with open(os.path.join(OUT, 'views.js'), 'w') as fh:
        fh.write('window.SPOT_VIEWS = ' + json.dumps(meta, ensure_ascii=False) + ';\n')
    json.dump(check, open(os.path.join(OUT, 'check.json'), 'w'), ensure_ascii=False, indent=1)
    print(f'끝: {OUT} · {time.time() - t0:.0f}초', flush=True)


if __name__ == '__main__':
    main()
