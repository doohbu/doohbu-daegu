"""시범 단지 (또는 다른 단지) 판 품질 도구의 공용. 자세 npz (pids · R 세계→파노라마 · C) · 판 폴더 (heights.npz, mesh_topdown.py 꼴) · 사진 폴더를 인자로 받는다."""
import os, sys, json
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
sys.path.insert(0, os.path.expanduser('~/lightlab/runs/streetview-recon/tools')); import cube
FACES = cube.FACES; FR = np.stack([cube.face_R(f, 0.) for f in FACES])
arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
class Site:
    def __init__(s, pose, plate, panos):
        q = np.load(plate + '/heights.npz'); s.h = {k: q[k] for k in q.files}; s.P = [str(p) for p in s.h['pids']]; z = np.load(pose); ix = {str(p): i for i, p in enumerate(z['pids'])}; k = [ix[p] for p in s.P]; s.R, s.C = z['R'][k].astype(float), z['C'][k].astype(float)
        s.x0, s.y1, s.H = float(s.h['x0']), float(s.h['y1']), float(s.h['res']); s.NY, s.NX = s.h['G'].shape; s.panos = panos; s.plate = plate
    def proj(s, i, X):
        """세계 점 → (면 번호, u, v) 2048 px"""
        u = (X - s.C[i]) @ s.R[i].T; a = np.abs(u); f = np.where((a[:, 1] >= a[:, 0]) & (a[:, 1] >= a[:, 2]), np.where(u[:, 1] > 0, 0, 2), np.where(a[:, 0] >= a[:, 2], np.where(u[:, 0] > 0, 1, 3), np.where(u[:, 2] > 0, 4, 5))); p = np.einsum('nij,nj->ni', FR[f], u); z = np.maximum(p[:, 2], 1e-6); return f, np.clip(((p[:, 0] / z + 1) * 1024), 0, 2047.99), np.clip(((p[:, 1] / z + 1) * 1024), 0, 2047.99)
    def img(s, i, f): return Image.open(f'{s.panos}/{s.P[i]}/{FACES[f]}.jpg').convert('RGB')
