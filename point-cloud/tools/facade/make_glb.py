"""형상 GLB 에 통과한 판 사진을 붙여 GLB 하나로 묶는다. 빈 곳 · 통과하지 못한 벽 · 지붕은 옅은 회색 (205). 형상은 바꾸지 않는다.
사용: make_glb.py <형상.glb> <판 폴더> <쓸 판 앞글자,… 예: 203_S,203_N> <out.glb> [줄임 배수 1] [jpg 품질, 0 = PNG 원본] [등급 글: GLB 안 asset.extras.grade 에 적는다]"""
import io, os, re, sys, cv2, trimesh, numpy as np
from PIL import Image
g, P, pre, out = sys.argv[1:5]; k = int(sys.argv[5]) if len(sys.argv) > 5 else 1; q = int(sys.argv[6]) if len(sys.argv) > 6 else 0; S = trimesh.load(g); G = 205; M = trimesh.visual.material.PBRMaterial; plain = M(name='gray', baseColorFactor=[G, G, G, 255], metallicFactor=0., roughnessFactor=1.); n = px = 0
if q:                       # trimesh 는 JPEG 를 기본 품질 (75) 로 다시 저장한다. 정한 품질로 바꾼다
    sv = Image.Image.save; Image.Image.save = lambda s_, fp, format=None, **w: sv(s_, fp, format, **({**w, 'quality': q, 'subsampling': 0} if (format or s_.format) == 'JPEG' else w))
for nm, m in S.geometry.items():
    f = f'{P}/{nm}.png'
    if any(re.fullmatch(re.escape(p_) + r'\d+[A-Z]?', nm) for p_ in pre.split(',')) and os.path.exists(f):
        a = cv2.imread(f, -1); a[a[..., 3] == 0] = (G, G, G, 255); a = a[..., :3]; a = cv2.resize(a, (max(1, a.shape[1] // k), max(1, a.shape[0] // k)), interpolation=cv2.INTER_AREA) if k > 1 else a; b = io.BytesIO(); Image.fromarray(a[..., ::-1]).save(b, 'JPEG', quality=q, subsampling=0) if q else Image.fromarray(a[..., ::-1]).save(b, 'PNG', optimize=True); b.seek(0); im = Image.open(b); im.load(); uv = m.visual.uv; assert uv is not None and uv.min() == 0 and uv.max() == 1, nm
        m.visual = trimesh.visual.TextureVisuals(uv=uv, material=M(name=nm, baseColorTexture=im, metallicFactor=0., roughnessFactor=1.)); n += 1; px += a.shape[0] * a.shape[1]
    else: m.visual = trimesh.visual.TextureVisuals(uv=None, material=plain)
S.export(out)
if len(sys.argv) > 7:
    import json, struct
    b = open(out, 'rb').read(); n_ = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n_]); j['asset'].setdefault('extras', {})['grade'] = sys.argv[7]; q_ = json.dumps(j, ensure_ascii=False).encode(); q_ += b' ' * (-len(q_) % 4); rest = b[20 + n_:]; open(out, 'wb').write(struct.pack('<III', 0x46546C67, 2, 20 + len(q_) + len(rest)) + struct.pack('<II', len(q_), 0x4E4F534A) + q_ + rest)
print(out, '사진 판', n, '회색 면', len(S.geometry) - n, f'{px / 1e6:.1f} Mpx {os.path.getsize(out) / 1e6:.1f} MB')
