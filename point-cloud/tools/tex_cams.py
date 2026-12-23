"""사진 입힌 덩어리 (13절) 1단계: MVS 작업 폴더의 카메라를 v5 좌표로 내보낸다.
사용: venv-mvs/bin/python -I tools/tex_cams.py <eval json> <작업 폴더,…> <out npz>
- 작업 폴더 = work/mvs_all/m<조각>t<구역> 이다. pycolmap 4.2.1 rig 모델이고, 영상 이름은 '<면>/<pano>.jpg', 카메라는 PINHOLE 이다.
- 조각 좌표 p 를 v5 좌표로 바꾸는 식은 P = M p + T 다 (eval_<조각>.json, MVS 점과 같은 변환).
  - 그래서 v5 점 X 를 사진에 투영할 때는 p = Minv (X − T), x = R p + t 다.
- 2단계 깊이 지도가 있는 영상만 내보낸다: <작업 폴더>/stereo/depth_maps/<면>/<pano>.jpg.geometric.bin.
  - 깊이 지도는 조각 좌표 단위의 카메라 z 이고, 크기는 max_image_size (1600) 로 줄인 것이다.
- 나오는 배열: name, ws (작업 폴더 번호), ws_dirs, K (fx fy cx cy W H), R, t, C (v5 좌표 카메라 중심), M, Minv, T.
"""
import json, os, sys
import numpy as np
import pycolmap

evp, wss, outp = sys.argv[1], sys.argv[2].split(','), sys.argv[3]
ev = json.load(open(evp)); M = np.array(ev['transform']['M'], float); T = np.array(ev['transform']['T'], float)
Minv = np.linalg.inv(M)
names, wsi, K, R, t, C = [], [], [], [], [], []
skip = 0
for i, ws in enumerate(wss):
    rec = pycolmap.Reconstruction(os.path.join(ws, 'sparse'))
    for im in rec.images.values():
        if not im.has_pose:
            continue
        if not os.path.exists(os.path.join(ws, 'stereo', 'depth_maps', im.name + '.geometric.bin')):
            skip += 1
            continue
        cam = rec.cameras[im.camera_id]
        p = np.asarray(cam.params, float)
        fx, fy, cx, cy = (p[0], p[1], p[2], p[3]) if len(p) >= 4 else (p[0], p[0], p[1], p[2])
        cfw = im.cam_from_world() if callable(im.cam_from_world) else im.cam_from_world
        Rm = np.asarray(cfw.rotation.matrix(), float); tv = np.asarray(cfw.translation, float)
        names.append(im.name); wsi.append(i); K.append([fx, fy, cx, cy, cam.width, cam.height])
        R.append(Rm); t.append(tv); C.append(M @ (-Rm.T @ tv) + T)
np.savez(outp, name=np.array(names), ws=np.array(wsi, np.int16), ws_dirs=np.array([os.path.abspath(w) for w in wss]),
         K=np.array(K), R=np.array(R), t=np.array(t), C=np.array(C), M=M, Minv=Minv, T=T)
print(f'카메라 {len(names)}개 (깊이 지도 없는 {skip}개 뺌), 작업 폴더 {len(wss)}개 → {outp}')
