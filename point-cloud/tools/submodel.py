"""COLMAP 모델에서 영상 목록만 남긴 부분 모델 (텍스트, rig 없는 옛 형식). 사용: venv-mvs/bin/python -I submodel.py <모델> <영상 폴더> <out 폴더>
영상 폴더 아래 '<면>/<id>.jpg' 로 있는 영상만 남긴다. 점은 남은 영상 관측이 2 개 이상인 것만."""
import os, sys
import numpy as np
import pycolmap
src, imgdir, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
keep = set(f'{f}/{g}' for f in os.listdir(imgdir) for g in os.listdir(os.path.join(imgdir, f)))
rec = pycolmap.Reconstruction(src)
ims = {iid: im for iid, im in rec.images.items() if im.has_pose and im.name in keep}
pts = {}
for pid, p in rec.points3D.items():
    obs = [(e.image_id, e.point2D_idx) for e in p.track.elements if e.image_id in ims]
    if len(obs) >= 2:
        pts[pid] = (p, obs)
cams = sorted(set(im.camera_id for im in ims.values()))
with open(os.path.join(out, 'cameras.txt'), 'w') as f:
    for cid in cams:
        c = rec.cameras[cid]
        f.write(f"{cid} {c.model.name} {c.width} {c.height} {' '.join(f'{float(x):.17g}' for x in c.params)}\n")
obs_of = {}
for pid, (p, obs) in pts.items():
    for iid, k in obs:
        obs_of[(iid, k)] = pid
with open(os.path.join(out, 'images.txt'), 'w') as f:
    for iid, im in sorted(ims.items()):
        cw = im.cam_from_world()
        x, y, z, w = cw.rotation.quat          # pycolmap = xyzw
        t = np.asarray(cw.translation)
        f.write(f"{iid} {float(w):.17g} {float(x):.17g} {float(y):.17g} {float(z):.17g} {float(t[0]):.17g} {float(t[1]):.17g} {float(t[2]):.17g} {im.camera_id} {im.name}\n")
        row = []
        for k, p2 in enumerate(im.points2D):
            pid = obs_of.get((iid, k), -1)
            row.append(f"{float(p2.xy[0]):.6f} {float(p2.xy[1]):.6f} {pid}")
        f.write(' '.join(row) + '\n')
with open(os.path.join(out, 'points3D.txt'), 'w') as f:
    for pid, (p, obs) in pts.items():
        xyz = p.xyz; col = p.color
        f.write(f"{pid} {float(xyz[0]):.17g} {float(xyz[1]):.17g} {float(xyz[2]):.17g} {int(col[0])} {int(col[1])} {int(col[2])} {float(p.error):.6g} " + ' '.join(f'{i} {k}' for i, k in obs) + '\n')
r2 = pycolmap.Reconstruction(out)
print('영상', len(ims), '→ 다시 읽음', r2.num_reg_images(), '점', len(pts), '→', r2.num_points3D())
