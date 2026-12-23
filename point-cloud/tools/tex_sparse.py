"""사진 입힌 땅 (14절) 준비: MVS 작업 폴더의 희소 SfM 점을 v5 좌표로 내보낸다 (땅 높이 재기용).
사용: venv-mvs/bin/python -I tools/tex_sparse.py <eval json> <작업 폴더,…> <out npz>
- 조각 좌표 p 를 v5 좌표로 바꾸는 식은 P = M p + T 다 (tools/tex_cams.py 와 같다).
- 나오는 배열: P (v5 좌표), err (재투영 오차 px), tlen (트랙 길이). 같은 점이 두 구역 모델에 함께 있으면 두 번 들어간다.
"""
import json, sys
import numpy as np
import pycolmap

evp, wss, outp = sys.argv[1], sys.argv[2].split(','), sys.argv[3]
ev = json.load(open(evp)); M = np.array(ev['transform']['M'], float); T = np.array(ev['transform']['T'], float)
P, E, L = [], [], []
for ws in wss:
    rec = pycolmap.Reconstruction(ws + '/sparse')
    pts = list(rec.points3D.values())
    P.append(np.array([p.xyz for p in pts]) @ M.T + T); E.append(np.array([p.error for p in pts])); L.append(np.array([p.track.length() for p in pts]))
np.savez(outp, P=np.concatenate(P).astype(np.float32), err=np.concatenate(E).astype(np.float32), tlen=np.concatenate(L).astype(np.int32))
print(f'희소 점 {sum(len(p) for p in P):,}개, 작업 폴더 {len(wss)}개 → {outp}')
