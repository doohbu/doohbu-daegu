"""청림동 거리뷰 복원 3D 뷰어 (viser). 내부 전용 — 사진 색 점은 네이버 거리뷰 (© NAVER Corp., 비공식 경로) 에서 나왔다.
사용: venv/bin/python -I viewer.py [--host 0.0.0.0] [--port 8793]
자료: work/viewer/*.npz (viewer_prep.py). 좌표 = v5 지역 좌표 (x 동 · y 북 · z 위, m).

2026-11-09 가볍게 고침 (옛 판: work/viewer/viewer.py.bak-2026-11-09):
- 조작판과 층은 접속 (화면) 마다 따로 만든다. 켜고 끄기는 그 화면에만 적용된다.
  옛 판은 장면을 모든 화면이 함께 썼다. 한 번이라도 켠 층은 숨겨도 새 접속이 모두 받았다 (314 MB).
- 점 층 · 3DGS · 생성 메시는 켤 때 만들고, 끌 때 그 화면에서 지운다. 다시 켜면 다시 받는다.
- 조작판 · 윤곽 · 번호를 먼저 보낸 뒤 기본 VGGT 점을 보낸다. viser 는 메시지 128개까지 한 프레임에 묶으므로,
  사이에 flush 를 둔다. 그러면 큰 점 구름을 다 받기 전에도 조작판이 보인다.

2026-11-11 'MapAnything 시험' 묶음을 더함 (자료: tools/mapany_viewer_prep.py → work/viewer/mapany_*.npz, 옛 판: work/viewer/viewer.py.bak-2026-11-11):
- 시험 구역 33곳의 다섯 판 (VGGT 12뷰 · MapAnything 네 판) 가운데 둘을 판 A · B 로 골라 겹쳐 보고, 보이기 단추로 번갈아 본다.
  보이기 단추는 지우지 않고 숨기기만 하므로 다시 받지 않는다 (층이 화면마다 따로라 숨긴 노드가 새 접속에 가지 않는다).
- 판 색은 범주 1 · 2 번 (파랑 · 주황) 이다. 다섯 판에 다섯 색을 주면 겹친 점의 모든 쌍 점검에서 분홍 ↔ 주황이 ΔE 12.9 로
  바닥 15 를 못 넘어서, 색은 판이 아니라 A · B 자리에 준다.
- 덩어리 하나를 고르면 그 덩어리의 모든 점을 보낸다. 전체는 판마다 고른 표본이다.

2026-11-11 고침 (sv-large-recon): 'VGGT 색' 고르기의 변수 이름을 dd → dd_v 로 바꿨다.
- MapAnything 묶음의 `for role, dd, cb, L in ma:` 가 setup 안의 dd 를 '판 B' 고르기로 바꿨다.
- VGGT 층은 켤 때 dd.value 를 읽는다. 판 B 의 값 '없음' 은 '사진 색' 이 아니므로, 기본 화면이 '사진 색' 표시와 달리 높이 색 (파랑) 으로 나왔다.
- 'VGGT 색' 을 바꿔도 반응이 없었다. 그 고르기의 갱신 함수가 판 B 에 붙어 있었다. 11-11 00:58 다시 띄운 뒤부터 그랬다.

2026-11-11 오후: 같은 묶음에 DA3 세 판 (Giant · Giant 광선 자세 · Nested) 을 더하고, 묶음 이름을 '모델 비교 시험' 으로 바꿈.
- 자료는 같은 도구로 만든다 (mapany_viewer_prep.py --no-labels). 덩어리 번호 자리는 앞서 만든 파일을 그대로 쓴다.
- VGGT-Ω 판: 가중치는 11-11 14:12 에 받았고, 사슬이 자료 파일 (mapany_vggt_omega.npz) 을 14:19 에 만들었다. 14:35 에 다시 띄운 뒤부터 보인다.
- 같은 날 16시: 소개 글에 VGGT-Ω 한 문장을 더함.

2026-11-11 오후 (sv-large-recon): '사진 입힌 덩어리 (13절 시범)' 층과 시점 단추 셋을 더함.
- 자료: tools/tex_massing.py → work/viewer/texmass_west.glb. 같은 이름 .json 의 변환은 '그대로' (v5 좌표로 쓴 GLB) 다.

2026-11-11 저녁: '고해상도' 묶음에 'VGGT-Ω 점 (전체 실행 …)' 층을 더함 (사용자 "VGGT-omega로 전부 돌려봐").
- 자료: viewer_prep.py --src vggt_omega_full --out-vggt vggt_omega_full.npz --only-vggt --conf-q 0.3.
  처음 (16:56) 에는 VGGT 와 같은 분위 0.7 로 만들었다. 그 규칙에서는 VGGT-Ω 의 윗층 점이 크게 빠져서, 17:18 에 분위 0.3 으로 다시 만들었다.
  분위 0.3 이면 덮는 정도가 기본 VGGT 층과 비슷하다 (work/vggt_omega_full/RESULT.md). 옛 파일은 work/vggt_omega_full/sens/ 에 있다.
- 하늘 점 빼기는 기본 VGGT 층과 같은 규칙이다. 땅 높이 _z0 도 기본 VGGT 층 값을 쓴다.

2026-11-11 저녁 (sv-large-recon): 13절 서쪽 줄 시범 층을 14절 '단지 전체' 두 층으로 바꿈 (사용자 "땅 · 단지 전체").
- 사진 입힌 덩어리 (26개 동): tools/tex_massing.py --bases → work/viewer/texmass_all.glb. 동 바닥은 사진 틀 (12절 SfM) 의 땅 높이다.
  v5 바닥과 −3.4 – +8.6 m 다르므로, 검정 윤곽 상자 (v5 높이) 와 위아래로 어긋난 동이 있다.
- 사진 입힌 땅: tools/tex_ground.py → work/viewer/texground_all.glb. 회색은 못 본 땅이다.
- 시점 단추: 단지 위 · 남서쪽 조감 · 북동쪽 조감 · 서쪽 줄 가까이.

2026-11-11 밤 (sv-large-recon): 'DA3 한 자리 점 (15절 …)' 층과 시점 단추 셋을 더함 (사용자 "SXE-8TBCNqMLn0QonR2xRg … 딱 이 자리에 대해서만",
"DA3로 뽑고 임의로 회전하고 또 DA3로 뽑으면 그대로 정합되는거 아니야?").
- 자료: tools/da3_spot.py (파노라마 한 장 → 회전 뷰 18장 → DA3 Nested) → tools/da3_spot_fuse.py → work/viewer/da3_spot_SXE.npz (v5 좌표, 사진 색).
- 같은 날 밤: 5° 간격 216장 판 (사용자 "5도 간격으로 해봐") 층을 더함. tools/da3_spot.py --step 5 --chunk 24 → tools/da3_spot_rays.py
  (광선마다 중앙값, 뷰끼리 엇갈리는 광선 뺌) → work/viewer/da3_spot_SXE_5deg.npz.
- 같은 날 밤: 1008 px 판 (사용자 "da3가 좀더 high-resolution으로 depth를 뽑을 수 없는 건가?") 층을 더함.
  tools/da3_spot.py --res 1008 --step 5 --chunk 4 → tools/da3_spot_rays.py --grid 4096 → work/viewer/da3_spot_SXE_5deg_1008.npz (290만 점).
- 같은 날 밤: Depth Pro 판 (사용자 "Depth Pro 시험"). tools/depthpro_spot.py --step 5 (1536 px) → tools/da3_spot_rays.py --grid 4096
  → work/viewer/depthpro_spot_SXE_5deg.npz (263만 점).
- 같은 날 밤: 사진 화소 깊이 판 (사용자 "사진과 같은 해상도로 depth를 얻었으면 좋겠어", "그냥 DA3 쓰는 것도 좋은 생각").
  tools/da3_spot.py --res 1008 --fov 52.416 --rings … (초점 1024 px = 사진 면) → tools/depth_to_faces.py --ref (15-6 뷰를 면 화소로 합친 판에 큰 모양 맞춤)
  → tools/faces_points.py --step 2 → work/viewer/da3_face_SXE_native.npz (366만 점).
- 같은 날 밤: 같은 점을 연직을 바로잡은 틀로 (사용자 "네, 만들기" — 위에서 본 뷰, 15-9절). 네이버 파노라마의 위는 길 면의 법선이라 [추정],
  이웃 네이버 메시의 벽으로 잰 연직 (tools/naver_up.py) 으로 카메라 중심 둘레를 돌렸다: tools/spot_topdown.py → tools/faces_points.py --rot
  → work/viewer/da3_face_SXE_level.npz. 다른 15절 층은 한 자리 SfM 이 v5 에 놓은 그대로라 약 8° 기울어 있다.
- 2026-11-12: 여러 자리 정합 점 (사용자 "VGGT-omega로 자세 맞추고 DA3로 복원한 점을 정합해봐", 15-10절). SXE 둘레 15 m 안 19곳의
  DA3 면 깊이 점을 VGGT-Ω 자세 (전체 실행 틀로 옮김) + 땅 맞춤 (길 표시 · 땅 면) 으로 모으고, 이웃 메시 벽 연직으로 돌렸다:
  tools/spot_register.py → multi_topdown.py → ground_align.py → spot_register.py --add-var G → tools/fused_points_level.py --var G
  → work/viewer/da3_vo_fused_SXE.npz (400만 점). 틀이 전체 실행 VGGT-Ω (v5) 라 15-9 층과 SXE 자리가 수평 1.5 m · 높이 2.8 m 어긋나 보인다.
- 2026-11-12 밤: 한 자리 원본 화질 점 (사용자 "한 지점에 대해 DA3 원본 화질로 복원한 것을 뷰어에 열어줘"). 15-9 층과 같은 점 · 같은 틀이고,
  사진 면 (2048×2048) 의 남긴 화소를 모두 쓴다 (2 화소 간격 366만 → 1,463만 점, 카메라 60 m 밖 점은 뺌):
  tools/faces_points.py --step 1 --rot … --max-range 60 --spacing --cap-mrad 3 → work/viewer/da3_face_SXE_full.npz (옛 판: work/viewer/viewer.py.bak-2026-11-12-full).
  점 크기는 점마다 다르다: 이웃 점 간격 S 의 묶음 (2 mm 부터 1.5 배 간격) 마다 따로 보내고, 크기 = 묶음 위 끝 × 배율 막대 [규칙].
  묶음마다 flush 해서 받는 대로 보인다 (모두 약 220 MB). 상한 6 mrad 판은 나뭇잎 · 먼 벽이 큰 네모로 보여 3 mrad 로 낮췄다.
  헤드리스 점검: SwiftShader 로는 이 층을 못 그린다 (5분 넘김). GPU 브라우저 (ComfyUI 큐가 빌 때) 로 켜고 다 보이기까지 약 3분.
"""
import os, sys, threading, time, zipfile
import numpy as np
import viser

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..', 'work', 'viewer')
host = sys.argv[sys.argv.index('--host') + 1] if '--host' in sys.argv else '0.0.0.0'
port = int(sys.argv[sys.argv.index('--port') + 1]) if '--port' in sys.argv else 8793
RAMP = np.array([[0xcd, 0xe2, 0xfb], [0x86, 0xb6, 0xef], [0x39, 0x87, 0xe5], [0x1c, 0x5c, 0xab], [0x0d, 0x36, 0x6b]], np.float32)
MB = 1e6


def height_colors(z, lo=None, hi=None):
    if lo is None:
        lo, hi = np.percentile(z, 2), np.percentile(z, 99)
    t = np.clip((z - lo) / max(hi - lo, 1e-6), 0, 1) * (len(RAMP) - 1)
    i = np.minimum(t.astype(int), len(RAMP) - 2); f = (t - i)[:, None]
    return (RAMP[i] * (1 - f) + RAMP[i + 1] * f).astype(np.uint8)


def npz_rows(fn, key):
    """npz 안 배열의 행 수. 배열 머리만 읽는다."""
    with zipfile.ZipFile(os.path.join(D, fn)) as z, z.open(key + '.npy') as f:
        ver = np.lib.format.read_magic(f)
        read = np.lib.format.read_array_header_1_0 if ver == (1, 0) else np.lib.format.read_array_header_2_0
        return read(f)[0][0]


def size_hint(n, nbytes):
    """받을 양: 점 = float32 xyz 12 B + uint8 색 3 B (한 색이면 12 B), 3DGS = 32 B (viser 1.1.1 묶음)."""
    head = f'{n / 1e4:,.0f}만 개 · ' if n else ''
    return f'{head}켤 때 약 {nbytes / MB:,.0f} MB 를 받는다 · 끄면 이 화면에서 지운다'


vg = np.load(os.path.join(D, 'vggt.npz')); cm = dict(np.load(os.path.join(D, 'colmap.npz'))); me = dict(np.load(os.path.join(D, 'mesh.npz')))
ln = dict(np.load(os.path.join(D, 'lines.npz'))); ca = dict(np.load(os.path.join(D, 'cams.npz')))
vP_all, vC_all = vg['P'], vg['C']
# 하늘 점 [규칙]: 밝고 (최대 성분 > 150) 파란 쪽 (B > R + 15, B ≥ G) 이며 땅 (점 z 5 분위) 에서 20 m 넘게 위인 점 — VGGT 가 하늘 화소에 준 깊이
_z0 = np.percentile(vP_all[:, 2], 5)
_c = vC_all.astype(np.int16)
SKY = (_c.max(1) > 150) & (_c[:, 2] > _c[:, 0] + 15) & (_c[:, 2] >= _c[:, 1]) & (vP_all[:, 2] > _z0 + 20)
vH_all = height_colors(vP_all[:, 2])
# 파노라마 앞 방향 (VGGT 회전) 짧은 선
fw = np.einsum('nji,j->ni', ca['vggt_R'], np.array([0, 1.0, 0]))
FW_SEG = np.stack([ca['vggt_C'], ca['vggt_C'] + 4 * fw], 1).astype(np.float32)
N_VGGT = int((~SKY).sum())

# 배열은 모든 화면이 함께 쓴다 (접속마다 복사하지 않는다). 선택 층은 처음 켤 때 읽어 둔다.
_cache, _cache_lock = {}, threading.Lock()


def vggt_points(sky_out):
    with _cache_lock:
        k = ('P', sky_out)
        if k not in _cache:
            _cache[k] = vP_all[~SKY] if sky_out else vP_all
        return _cache[k]


def vggt_colors(sky_out, photo):
    with _cache_lock:
        k = ('C', sky_out, photo)
        if k not in _cache:
            C = vC_all if photo else vH_all
            _cache[k] = C[~SKY] if sky_out else C
        return _cache[k]


def data(fn):
    with _cache_lock:
        if fn not in _cache:
            p = os.path.join(D, fn)
            if fn.endswith('.glb'):
                import json
                _cache[fn] = (json.load(open(p[:-4] + '.json')), open(p, 'rb').read())
            else:
                _cache[fn] = dict(np.load(p))
        return _cache[fn]


def _pc(fn, name, size):
    def make(sc):
        a = data(fn)
        return sc.add_point_cloud(name, a['P'], a['C'], point_size=size, precision='float32')
    return make


def _pc_sky(fn, name, size):
    """점 층 + 기본 VGGT 층과 같은 하늘 점 빼기 [규칙] (밝은 하늘색 + 기본 VGGT 땅 _z0 에서 20 m 넘게 위)."""
    def make(sc):
        a = data(fn)
        with _cache_lock:
            key = ('sky_out', fn)
            if key not in _cache:
                c = a['C'].astype(np.int16)
                keep = ~((c.max(1) > 150) & (c[:, 2] > c[:, 0] + 15) & (c[:, 2] >= c[:, 1]) & (a['P'][:, 2] > _z0 + 20))
                _cache[key] = (a['P'][keep], a['C'][keep])
            P, C = _cache[key]
        return sc.add_point_cloud(name, P, C, point_size=size, precision='float32')
    return make


SIZE_EDGES = 0.002 * 1.5 ** np.arange(13)   # 점 크기 묶음의 위 끝 (m): 2 mm – 26 cm


class _Group:
    """여러 점 구름을 한 층으로 다룬다. 지우면 부모 틀을 지우고, viser 가 자식 (점 묶음) 도 함께 지운다."""
    def __init__(self, root, kids):
        self.root, self.kids = root, kids   # kids: (점 구름 핸들, 묶음 위 끝 m)

    def remove(self):
        self.root.remove()

    def scale(self, mult):
        for h, s in self.kids:
            h.point_size = s * mult


def _pc_sized(fn, name, chunk=2_500_000):
    """점마다 크기가 다른 점 층 (자료에 이웃 점 간격 S 가 있다, faces_points.py --spacing).
    S 묶음마다 점 구름 하나 (크면 chunk 개씩 나눔), 크기 = 묶음 위 끝 × 배율. 묶음마다 flush 해서 받는 대로 보이게 한다."""
    def make(sc, mult=1.0, flush=None):
        with _cache_lock:
            key = ('sized', fn)
            if key not in _cache:
                a = np.load(os.path.join(D, fn)); P, C = a['P'], a['C']
                cls = np.clip(np.searchsorted(SIZE_EDGES, a['S'].astype(np.float32)), 0, len(SIZE_EDGES) - 1)
                order = np.argsort(cls, kind='stable'); cs = cls[order]; groups = []
                for c in np.unique(cs):
                    lo, hi = np.searchsorted(cs, [c, c + 1]); idx = order[lo:hi]
                    for part in np.array_split(idx, -(-len(idx) // chunk)):
                        groups.append((float(SIZE_EDGES[c]), P[part], C[part]))
                _cache[key] = groups
            groups = _cache[key]
        root = sc.add_frame(name, show_axes=False); kids = []
        for i, (s, P, C) in enumerate(groups):
            kids.append((sc.add_point_cloud(f'{name}/{i:02d}', P, C, point_size=s * mult, precision='float32'), s))
            if flush is not None:
                flush()
        return _Group(root, kids)
    return make


def _mk_gs(sc):
    a = data('gs_test.npz')
    return sc.add_gaussian_splats('/gs', centers=a['centers'], covariances=a['covs'], rgbs=a['rgbs'], opacities=a['opacities'])


def _mk_trellis(sc):
    tf, glb = data('trellis_120.glb')
    return sc.add_glb('/trellis_120', glb, scale=tuple(tf['scale']), wxyz=tuple(tf['wxyz']), position=tuple(tf['position']))


def _glb(fn, name):
    """GLB 층. 같은 이름 .json 의 scale · wxyz · position 을 쓴다 (v5 좌표로 쓴 GLB 는 그대로)."""
    def make(sc):
        tf, glb = data(fn)
        return sc.add_glb(name, glb, scale=tuple(tf['scale']), wxyz=tuple(tf['wxyz']), position=tuple(tf['position']))
    return make


# 선택 층: (키, 파일, 이름표, 만들기, 행 수를 셀 배열, 한 행 바이트)
OPT = [s for s in (
    ('texmass', 'texmass_all.glb', '사진 입힌 덩어리 (14절 단지 전체 26개 동 · 바닥은 사진 틀 높이 · 거리뷰 사진, 내부 전용)',
     _glb('texmass_all.glb', '/texmass_all'), None, None),   # 2026-11-11 저녁 (13절 서쪽 줄 시범 층을 바꿈)
    ('texground', 'texground_all.glb', '사진 입힌 땅 (14절, 촬영 길 둘레 · 회색 = 못 본 땅 · 거리뷰 사진, 내부 전용)',
     _glb('texground_all.glb', '/texground_all'), None, None),   # 2026-11-11 저녁
    ('da3_face_full', 'da3_face_SXE_full.npz', 'DA3 사진 화소 깊이 점, 원본 화질 (15-9 층의 모든 화소: 1,463만 점 · 점마다 이웃 간격만 한 크기 · 사진 색, 내부 전용)',
     _pc_sized('da3_face_SXE_full.npz', '/da3_face_full'), 'P', 15),   # 2026-11-12 밤
    ('da3_vo_fused', 'da3_vo_fused_SXE.npz', 'DA3 여러 자리 정합 점 (15-10절: SXE 둘레 19곳 · 다섯 날짜, VGGT-Ω 자세 + 땅 맞춤, 연직 바로잡음, 400만 점 · 사진 색, 내부 전용)',
     _pc('da3_vo_fused_SXE.npz', '/da3_vo_fused', 0.02), 'P', 15),   # 2026-11-12
    ('da3_face_lv', 'da3_face_SXE_level.npz', 'DA3 사진 화소 깊이 점, 연직 바로잡음 (15-9절: 이웃 네이버 메시 벽으로 잰 연직, 366만 점 · 사진 색, 내부 전용)',
     _pc('da3_face_SXE_level.npz', '/da3_face_lv', 0.02), 'P', 15),   # 2026-11-11 밤
    ('da3_face', 'da3_face_SXE_native.npz', 'DA3 사진 화소 깊이 점 (15-8절: 1008 px · 화각 52.4° 188장 + 큰 모양 맞춤, 사진 면 2 화소 간격, 366만 점 · 사진 색, 내부 전용)',
     _pc('da3_face_SXE_native.npz', '/da3_face', 0.02), 'P', 15),   # 2026-11-11 밤
    ('dp_spot5', 'depthpro_spot_SXE_5deg.npz', 'Depth Pro 한 자리 점, 1536 px · 5° 간격 216장 (15-7절, 263만 점 · 사진 색, 내부 전용)',
     _pc('depthpro_spot_SXE_5deg.npz', '/dp_spot5', 0.03), 'P', 15),   # 2026-11-11 밤
    ('da3_spot5k', 'da3_spot_SXE_5deg_1008.npz', 'DA3 한 자리 점, 1008 px · 5° 간격 216장 (15-6절, 290만 점 · 사진 색, 내부 전용)',
     _pc('da3_spot_SXE_5deg_1008.npz', '/da3_spot5k', 0.03), 'P', 15),   # 2026-11-11 밤
    ('da3_spot5', 'da3_spot_SXE_5deg.npz', 'DA3 한 자리 점, 5° 간격 216장 (15-4절: 광선마다 중앙값 · 엇갈린 광선 뺌 · 사진 색, 내부 전용)',
     _pc('da3_spot_SXE_5deg.npz', '/da3_spot5', 0.05), 'P', 15),   # 2026-11-11 밤
    ('da3_spot', 'da3_spot_SXE.npz', 'DA3 한 자리 점 (15절: 파노라마 SXE-8TB… 한 장 · 회전 뷰 18장 · 사진 색, 내부 전용)',
     _pc('da3_spot_SXE.npz', '/da3_spot', 0.05), 'P', 15),   # 2026-11-11 밤
    ('vggt_omega_full', 'vggt_omega_full.npz', 'VGGT-Ω 점 (전체 실행: VGGT 와 같은 365곳 · 덩어리 144개, 신뢰도 분위 0.3, 하늘 점 뺌)',
     _pc_sky('vggt_omega_full.npz', '/vggt_omega_full', 0.12), 'P', 15),   # 2026-11-11 저녁 더함
    ('mvs_all', 'mvs_all.npz', 'MVS 밀집 점 (12절 수집 전부 1,221곳; 조각마다 GPS 자리)', _pc('mvs_all.npz', '/mvs_all', 0.06), 'P', 15),   # 2026-11-10 더함
    ('mvs_full', 'mvs_full.npz', 'MVS 밀집 점 (11절 첫 수집 309곳; 받아들인 작은 조각은 조각 0 에 맞춤, 나머지는 GPS 자리)', _pc('mvs_full.npz', '/mvs_full', 0.06), 'P', 15),
    ('vggt_fine', 'vggt_fine_test.npz', 'VGGT 모든 화소 (시험 구역 33곳)', _pc('vggt_fine_test.npz', '/vggt_fine', 0.05), 'P', 15),
    ('mvs', 'mvs_test.npz', 'MVS 밀집 점 (시험 구역, COLMAP 자세)', _pc('mvs_test.npz', '/mvs', 0.05), 'P', 15),
    ('gs', 'gs_test.npz', '3DGS (시험 구역, 참고용: 촬영 길 밖에서는 무너짐)', _mk_gs, 'centers', 32),
    ('trellis', 'trellis_120.glb', 'TRELLIS.2 생성 메시 (120동, 모양 참고용: 꺾임 · 안 보인 면 틀림)', _mk_trellis, None, None),
) if os.path.exists(os.path.join(D, s[1]))]
TM = any(s[0] in ('texmass', 'texground') for s in OPT)
SPOT = any(s[0] in ('da3_spot', 'da3_spot5', 'da3_spot5k', 'dp_spot5', 'da3_face', 'da3_face_lv', 'da3_vo_fused', 'da3_face_full') for s in OPT)
SIZED = {'da3_face_full'}   # 점마다 크기 묶음인 층: 배율 막대를 단다
HINTS = {}
for k, fn, _l, _m, key, bpp in OPT:
    if key is None:   # GLB 는 viser 가 메시지 안에서 zstd 로 압축해 보낸다 (120동 37 MB → 27 MB, 2026-11-09 측정)
        HINTS[k] = f'파일 {os.path.getsize(os.path.join(D, fn)) / MB:,.0f} MB (보낼 때 압축해 더 적다) · 켤 때 받고, 끄면 이 화면에서 지운다'
    else:
        n = npz_rows(fn, key); HINTS[k] = size_hint(n, n * bpp)

# 모델 비교 시험 (2026-11-11, MapAnything · DA3 · VGGT-Ω): (판 키, 이름표). 자료 파일이 있는 판만.
MA = [s for s in (
    ('vggt12', 'VGGT 12뷰 (같은 덩어리, 견줄 기준)'),
    ('ma_img', 'MA 사진만'),
    ('ma_intr', 'MA 내부값'),
    ('ma_pose', 'MA 자세 (네이버 방향 + GPS)'),
    ('ma_pose_nm', 'MA 자세 · 축척 끔'),
    ('da3_giant', 'DA3 Giant'),
    ('da3_giant_ray', 'DA3 Giant 광선 자세'),
    ('da3_nested', 'DA3 Nested (미터)'),
    ('vggt_omega', 'VGGT-Ω'),
) if os.path.exists(os.path.join(D, f'mapany_{s[0]}.npz'))]
MA_KEY = {lab: k for k, lab in MA}
MA_ROLE = {'A': np.array([0x2a, 0x78, 0xd6], np.uint8), 'B': np.array([0xeb, 0x68, 0x34], np.uint8)}   # 범주 1 · 2 번 (파랑 · 주황)
MA_COLOR = ['사진 색', '판 색 (A 파랑 · B 주황)', '높이 색']
Z_LO, Z_HI = np.percentile(vP_all[:, 2], 2), np.percentile(vP_all[:, 2], 99)   # 높이 색 범위: 기본 VGGT 층과 같게
_lab_fn = os.path.join(D, 'mapany_labels.npz')
MA_LAB = dict(np.load(_lab_fn)) if MA and os.path.exists(_lab_fn) else None
if MA:
    _nch = np.concatenate([np.diff(np.load(os.path.join(D, f'mapany_{k}.npz'))['off']) for k, _l in MA])
    _nsub = max(npz_rows(f'mapany_{k}.npz', 'sub') for k, _l in MA)
    N_MA_CHUNKS = len(np.load(os.path.join(D, f'mapany_{MA[0][0]}.npz'))['off']) - 1
    MA_HINT = (f'고를 때 받는다 · 전체 = 판마다 {_nsub / 1e4:,.0f}만 개 표본 (약 {_nsub * 15 / MB:,.0f} MB) · 덩어리 하나 = 그 덩어리의 모든 점 '
               f'({_nch.min() / 1e4:,.0f}–{_nch.max() / 1e4:,.0f}만 개, 약 {_nch.min() * 15 / MB:,.0f}–{_nch.max() * 15 / MB:,.0f} MB)')
MA_INTRO = ('**모델 비교 시험 (2026-11-10 · 11)**: 시험 구역 33곳을 VGGT 와 같은 덩어리 14개로 돌린 결과다. '
            '모든 판이 같은 맞춤 (GPS · 중력 · 땅) 을 거친 점이다.\n\n'
            '판 A · B 를 골라 겹쳐 보고, 보이기 단추로 번갈아 본다. 견줄 때는 위 \'보이기\' 의 \'VGGT 점\' 을 끄고, '
            '\'고해상도\' 의 \'MVS 밀집 점 (시험 구역, COLMAP 자세)\' 을 켠다.\n\n'
            '크게 틀린 덩어리: 사진만 · 내부값은 덩어리 1 · 13 (방향 26–70°, 덩어리 1 은 축척 0.4), '
            '자세 두 판은 덩어리 0 · 11 (네이버 방향이 11–15° 틀림). VGGT 12뷰도 덩어리 1 · 10 · 13 은 좋은 덩어리 기준을 넘는다. '
            'DA3 Giant 는 위로 45° 든 뷰를 자주 틀린 방향에 놓는다 (덩어리 7 은 한 뷰가 174° 틀림). 광선 자세 판은 15° 넘게 틀린 뷰가 1개뿐이다. '
            'VGGT-Ω 는 15° 넘게 틀린 뷰가 없고, 14개 덩어리가 모두 좋은 덩어리 기준 안이다.\n\n'
            '판 색은 A 파랑 · B 주황이다. \'파노라마 자리 (VGGT)\' 도 주황이므로 판 색으로 볼 때는 끈다.')


def ma_arrays(k, chunk, mode, role, sky_out):
    """판 k 의 (점, 색). chunk 가 None 이면 전체 표본 (sub), 아니면 그 덩어리의 모든 점.
    하늘 점 빼기는 기본 VGGT 층과 같은 규칙 (사진 색이 밝고 파란 쪽 + 기본 VGGT 땅 _z0 에서 20 m 넘게 위) 이다."""
    a = data(f'mapany_{k}.npz')
    with _cache_lock:
        key = ('ma', k, chunk, sky_out)
        if key not in _cache:
            ix = a['sub'] if chunk is None else slice(int(a['off'][chunk]), int(a['off'][chunk + 1]))
            P, C = a['P'][ix], a['C'][ix]
            if sky_out:
                c = C.astype(np.int16)
                keep = ~((c.max(1) > 150) & (c[:, 2] > c[:, 0] + 15) & (c[:, 2] >= c[:, 1]) & (P[:, 2] > _z0 + 20))
                P, C = P[keep], C[keep]
            _cache[key] = (P, C)
        P, C = _cache[key]
    if mode == MA_COLOR[1]:
        C = np.ascontiguousarray(np.broadcast_to(MA_ROLE[role], P.shape))
    elif mode == MA_COLOR[2]:
        C = height_colors(P[:, 2], Z_LO, Z_HI)
    return P, C

INTRO = ('**청림동 현대아파트 둘레 — 네이버 거리뷰 복원 (내부 전용)**\n\n'
         'VGGT-1B 피드포워드 (파노라마 306곳, 점 4,476만 개 중 300만 개) · COLMAP SfM (309곳) · 네이버 3D 메시.\n\n'
         '좌표: v5 지역 좌표 (m). 검정 선 = V-World 동 윤곽을 v5 바닥 · v5 꼭대기 높이로 세운 상자.\n\n'
         '점 층은 켤 때 받고, 끄면 이 화면에서 지운다 (다시 켜면 다시 받는다). 켜고 끄기는 이 화면에만 적용된다.\n\n'
         '사진 색은 네이버 지도 거리뷰 (© NAVER Corp.) 에서 왔다. 외부에 올리지 않는다.')
VIEWS = {'top': ((0.0, -40.0, 330.0), (0.0, -20.0, 0.0)), 'obl': ((-170.0, -250.0, 150.0), (0.0, -10.0, 0.0)),
         'eye': ((95.0, -45.0, 4.0), (60.0, 0.0, 15.0)), 'test': ((40.0, -95.0, 45.0), (85.0, -35.0, 10.0)),
         # MapAnything 시험 길 (덩어리 중심 x 24–132 · y −72 – −20 m)
         'ma_top': ((78.0, -75.0, 180.0), (78.0, -45.0, 0.0)), 'ma_obl': ((-10.0, -170.0, 110.0), (75.0, -45.0, 0.0)),
         # 사진 입힌 땅 · 덩어리 (14절 단지 전체, 가운데 약 (−30, −30)) · 서쪽 줄 가까이 (13절 시범 자리)
         'tm_top': ((-30.0, -40.0, 430.0), (-30.0, -30.0, 0.0)), 'tm_sw': ((-330.0, -330.0, 260.0), (-40.0, -40.0, 0.0)),
         'tm_ne': ((260.0, 270.0, 240.0), (-20.0, -30.0, 0.0)), 'tm_w': ((-300.0, -175.0, 95.0), (-212.0, -85.0, 15.0)),
         # DA3 한 자리 (15절, 파노라마 SXE-8TB… 중심 (32.41, −1.71, 0.85))
         'spot_eye': ((32.41, -1.71, 0.85), (37.4, 6.95, 0.35)), 'spot_top': ((32.41, -1.70, 70.0), (32.41, -1.71, -1.5)),
         'spot_obl': ((10.0, -24.0, 22.0), (32.4, -1.7, 0.0))}


class Layer:
    """한 화면의 큰 층: 켜면 만들고, 끄면 지운다."""

    def __init__(self, make):
        self.make, self.h, self.lock = make, None, threading.Lock()

    def set(self, on):
        with self.lock:
            if on and self.h is None:
                self.h = self.make()
            elif not on and self.h is not None:
                self.h.remove()
                self.h = None

    def rebuild(self):
        """같은 이름으로 다시 만든다 (viser 가 옛 노드를 갈아 끼운다)."""
        with self.lock:
            if self.h is not None:
                self.h = self.make()

    def apply(self, fn):
        with self.lock:
            if self.h is not None:
                fn(self.h)


def goto(client, k):
    pos, look = VIEWS[k]
    client.camera.position = pos; client.camera.look_at = look; client.camera.up_direction = (0.0, 0.0, 1.0)


def setup(client):
    sc, gui = client.scene, client.gui
    # 1) 작은 층 (윤곽 · 번호 · 파노라마 자리)
    h_tw = sc.add_line_segments('/outline_v5box', ln['towers'], (20, 20, 20), thickness=2.0, thickness_units='screen')
    h_ctx = sc.add_line_segments('/outline_context', ln['context'], (160, 160, 155), thickness=1.0, thickness_units='screen', visible=False)
    labels = [sc.add_label(f'/label/{k}', f'{k}동', position=tuple(float(v) for v in p), font_screen_scale=0.9) for k, p in zip(ln['labels'], ln['label_pos'])]
    h_cv = sc.add_point_cloud('/cams_vggt', ca['vggt_C'], (235, 104, 52), point_size=0.5, point_shape='circle', precision='float32')
    h_cc = sc.add_point_cloud('/cams_colmap', ca['colmap_C'], (27, 175, 122), point_size=0.5, point_shape='circle', precision='float32', visible=False)
    h_fw = sc.add_line_segments('/cams_vggt_front', FW_SEG, (235, 104, 52), thickness=1.5, thickness_units='screen')

    # 2) 조작판
    gui.add_markdown(INTRO)
    with gui.add_folder('보이기'):
        cb_v = gui.add_checkbox('VGGT 점', True, hint=size_hint(N_VGGT, N_VGGT * 15))
        dd_v = gui.add_dropdown('VGGT 색', ['사진 색', '높이 색'], initial_value='사진 색')   # dd 로 두지 않는다: 아래 MapAnything for 문이 dd 를 판 B 로 바꾼다
        cb_sky = gui.add_checkbox('하늘 점 빼기', True, hint=f'밝은 하늘색 + 땅 20 m 위 [규칙], {int(SKY.sum()):,}개')
        cb_c = gui.add_checkbox('COLMAP 점 (사진 색)', False, hint=size_hint(len(cm['P']), len(cm['P']) * 15))
        cb_m = gui.add_checkbox('네이버 메시 점 (주황)', False, hint=size_hint(len(me['P']), len(me['P']) * 12))
        cb_o = gui.add_checkbox('동 윤곽 · v5 높이 상자', True); cb_l = gui.add_checkbox('동 번호', True); cb_x = gui.add_checkbox('주변 건물 윤곽 (땅 높이 0)', False)
        cb_cv = gui.add_checkbox('파노라마 자리 (VGGT, 주황 + 앞 방향)', True); cb_cc = gui.add_checkbox('파노라마 자리 (COLMAP, 청록)', False)
    opt_layers = []
    if OPT:
        with gui.add_folder('고해상도 (MVS · 시험 구역 · 생성)'):
            sized = {}   # 키 → 배율 막대
            for k, _fn, label, make, _key, _bpp in OPT:
                if k in SIZED:
                    L = Layer(lambda make=make, k=k: make(sc, sized[k].value, client.flush))
                else:
                    L = Layer(lambda make=make: make(sc))
                opt_layers.append((gui.add_checkbox(label, False, hint=HINTS[k]), L))
                if k in SIZED:
                    sized[k] = gui.add_slider('└ 원본 화질 점 크기 배율', 0.5, 4.0, 0.25, 1.0,
                                              hint='점 크기 = 이웃 점 간격 묶음의 위 끝 × 배율. 위에서 볼 때 땅에 틈이 보이면 키운다')
                    sized[k].on_update(lambda _, k=k, L=L: L.apply(lambda g: g.scale(sized[k].value)))
            b_test = gui.add_button('시험 구역으로 가기')
            if TM:
                b_tm_top = gui.add_button('사진 땅 · 덩어리: 단지 위에서'); b_tm_sw = gui.add_button('사진 땅 · 덩어리: 남서쪽 조감')
                b_tm_ne = gui.add_button('사진 땅 · 덩어리: 북동쪽 조감'); b_tm_w = gui.add_button('사진 땅 · 덩어리: 서쪽 줄 가까이')
            if SPOT:
                b_sp_eye = gui.add_button('한 자리 (SXE-8TB): 파노라마 눈높이'); b_sp_top = gui.add_button('한 자리 (SXE-8TB): 위에서')
                b_sp_obl = gui.add_button('한 자리 (SXE-8TB): 남서쪽 조감')
    ma_labels = []
    if MA:
        with gui.add_folder('모델 비교 시험 (시험 구역 33곳)'):
            gui.add_markdown(MA_INTRO)
            ma_names = ['없음'] + [lab for _k, lab in MA]
            dd_a = gui.add_dropdown('판 A', ma_names, initial_value='없음', hint=MA_HINT)
            dd_b = gui.add_dropdown('판 B', ma_names, initial_value='없음', hint=MA_HINT)
            cb_a = gui.add_checkbox('판 A 보이기', True, hint='숨기기만 한다 · 다시 켜도 다시 받지 않는다 (번갈아 보기)')
            cb_b = gui.add_checkbox('판 B 보이기', True, hint='숨기기만 한다 · 다시 켜도 다시 받지 않는다 (번갈아 보기)')
            dd_mc = gui.add_dropdown('색', MA_COLOR, initial_value=MA_COLOR[0],
                                     hint='판 색은 겹쳐 볼 때 쓴다 · 높이 색 범위는 기본 VGGT 층과 같다 · 사진 색은 CPU 로 다시 그린 뷰에서 붙였다')
            cb_ma_sky = gui.add_checkbox('하늘 점 빼기', True, hint='기본 VGGT 층과 같은 규칙: 밝은 하늘색 + 땅 20 m 위 [규칙]')
            dd_ch = gui.add_dropdown('덩어리', ['전체'] + [f'덩어리 {i}' for i in range(N_MA_CHUNKS)], initial_value='전체',
                                     hint='덩어리 하나를 고르면 그 덩어리의 모든 점을 보낸다')
            cb_lab = gui.add_checkbox('덩어리 번호', False, hint='덩어리 파노라마 GPS 의 평균 자리, 카메라보다 8 m 위')
            sl_ma = gui.add_slider('점 크기', 0.02, 0.6, 0.02, 0.08)
            b_ma_top = gui.add_button('시험 길 위에서'); b_ma_obl = gui.add_button('시험 길 비스듬히 (남서쪽에서)')
        if MA_LAB is not None:
            ma_labels = [sc.add_label(f'/mapany_label/{i}', str(n), position=tuple(float(v) for v in p), font_screen_scale=0.8, visible=False)
                         for i, (n, p) in enumerate(zip(MA_LAB['name'], MA_LAB['pos']))]
    with gui.add_folder('점 크기'):
        sl_v = gui.add_slider('VGGT', 0.02, 0.6, 0.02, 0.12); sl_c = gui.add_slider('COLMAP', 0.05, 1.0, 0.05, 0.18)
        sl_m = gui.add_slider('메시', 0.02, 0.6, 0.02, 0.1)
    with gui.add_folder('시점'):
        b_top = gui.add_button('위에서 (전체)'); b_obl = gui.add_button('비스듬히 (남서쪽에서)'); b_eye = gui.add_button('눈높이 (120 · 123동 사이 길, 북서쪽)')

    # 3) 큰 층 (켤 때 만든다)
    L_v = Layer(lambda: sc.add_point_cloud('/vggt', vggt_points(cb_sky.value), vggt_colors(cb_sky.value, dd_v.value == '사진 색'),
                                           point_size=sl_v.value, precision='float32', point_shape='square'))
    L_c = Layer(lambda: sc.add_point_cloud('/colmap', cm['P'], cm['C'], point_size=sl_c.value, precision='float32'))
    L_m = Layer(lambda: sc.add_point_cloud('/mesh', me['P'], (235, 104, 52), point_size=sl_m.value, precision='float32'))

    # MapAnything 시험: 판 A · B. 판 · 덩어리를 바꾸면 다시 만들고, 색은 색만 보내고, 보이기는 숨기기만 한다.
    if MA:
        def ma_chunk():
            return None if dd_ch.value == '전체' else int(dd_ch.value.split()[-1])

        def ma_make(role, dd, cb):
            def make():
                P, C = ma_arrays(MA_KEY[dd.value], ma_chunk(), dd_mc.value, role, cb_ma_sky.value)
                return sc.add_point_cloud(f'/mapany_{role}', P, C, point_size=sl_ma.value, precision='float32', point_shape='square', visible=cb.value)
            return make

        ma = [(role, dd, cb, Layer(ma_make(role, dd, cb))) for role, dd, cb in (('A', dd_a, cb_a), ('B', dd_b, cb_b))]

        def ma_refresh(dd, L):
            L.set(False)
            L.set(dd.value != '없음')

        def ma_recolor(role, dd, L):
            L.apply(lambda h: setattr(h, 'colors', ma_arrays(MA_KEY[dd.value], ma_chunk(), dd_mc.value, role, cb_ma_sky.value)[1]))

        for role, dd, cb, L in ma:
            dd.on_update(lambda _, dd=dd, L=L: ma_refresh(dd, L))
            cb.on_update(lambda _, cb=cb, L=L: L.apply(lambda h: setattr(h, 'visible', cb.value)))
        for w in (dd_ch, cb_ma_sky):   # 점 수가 바뀌므로 다시 만든다
            w.on_update(lambda _: [ma_refresh(dd, L) for _r, dd, _cb, L in ma])
        dd_mc.on_update(lambda _: [ma_recolor(role, dd, L) for role, dd, _cb, L in ma])
        sl_ma.on_update(lambda _: [L.apply(lambda h: setattr(h, 'point_size', sl_ma.value)) for _r, _dd, _cb, L in ma])

        @cb_lab.on_update
        def _(_):
            for l in ma_labels:
                l.visible = cb_lab.value

        b_ma_top.on_click(lambda _: goto(client, 'ma_top')); b_ma_obl.on_click(lambda _: goto(client, 'ma_obl'))

    for cb, L in [(cb_v, L_v), (cb_c, L_c), (cb_m, L_m)] + opt_layers:
        cb.on_update(lambda _, cb=cb, L=L: L.set(cb.value))
    for cb, h in ((cb_o, h_tw), (cb_x, h_ctx), (cb_cc, h_cc)):
        cb.on_update(lambda _, cb=cb, h=h: setattr(h, 'visible', cb.value))

    @cb_cv.on_update
    def _(_):
        h_cv.visible = cb_cv.value; h_fw.visible = cb_cv.value

    @cb_l.on_update
    def _(_):
        for l in labels:
            l.visible = cb_l.value

    # 색만 바뀌면 색만 보낸다. 하늘 점 빼기는 점 수가 바뀌므로 다시 만든다.
    dd_v.on_update(lambda _: L_v.apply(lambda h: setattr(h, 'colors', vggt_colors(cb_sky.value, dd_v.value == '사진 색'))))
    cb_sky.on_update(lambda _: L_v.rebuild())
    for sl, L in ((sl_v, L_v), (sl_c, L_c), (sl_m, L_m)):
        sl.on_update(lambda _, sl=sl, L=L: L.apply(lambda h: setattr(h, 'point_size', sl.value)))
    for b, k in [(b_top, 'top'), (b_obl, 'obl'), (b_eye, 'eye')] + ([(b_test, 'test')] if OPT else []) + ([(b_tm_top, 'tm_top'), (b_tm_sw, 'tm_sw'), (b_tm_ne, 'tm_ne'), (b_tm_w, 'tm_w')] if TM else []) + ([(b_sp_eye, 'spot_eye'), (b_sp_top, 'spot_top'), (b_sp_obl, 'spot_obl')] if SPOT else []):
        b.on_click(lambda _, k=k: goto(client, k))

    goto(client, 'obl')
    client.flush(); time.sleep(0.3)   # 조작판 · 작은 층을 먼저 한 프레임으로 내보낸다
    L_v.set(cb_v.value)


server = viser.ViserServer(host=host, port=port, label='청림동 거리뷰 복원 (내부 전용)')
server.scene.set_up_direction('+z')
server.gui.configure_theme(dark_mode=False, show_logo=False, show_share_button=False)   # 공유 단추 끔: 외부 중계 공개 주소를 만들 수 있어서 (내부 전용)


@server.on_client_connect
def _(client):
    setup(client)


print(f'뷰어 준비: http://{host}:{port}  (VGGT {N_VGGT:,} (하늘 점 {int(SKY.sum()):,} 뺌) · COLMAP {len(cm["P"]):,} · 메시 {len(me["P"]):,} 점, '
      f'선택 층 {[s[0] for s in OPT]}, MapAnything 판 {[s[0] for s in MA]}; 층 · 조작판은 화면마다 따로, 끈 층은 지움)', flush=True)
while True:
    time.sleep(3600)
