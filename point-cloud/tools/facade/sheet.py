"""여러 벽을 나란히. 사용: python -I sheet.py <동> <번호,…> <그림> [배율 0.5]"""
import cv2, numpy as np, sys
o=[]; k=float(sys.argv[4]) if len(sys.argv)>4 else .5
for j in sys.argv[2].split(','):
    a=cv2.imread(f'{sys.argv[1]}/{sys.argv[1]}_{j}.png',-1); b=a[...,:3].copy(); b[a[...,3]==0]=(255,0,255); o.append(cv2.copyMakeBorder(cv2.resize(b,None,fx=k,fy=k,interpolation=cv2.INTER_AREA),0,0,0,14,cv2.BORDER_CONSTANT))
H=max(b.shape[0] for b in o); cv2.imwrite(sys.argv[3],np.concatenate([cv2.copyMakeBorder(b,H-b.shape[0],0,0,0,cv2.BORDER_CONSTANT) for b in o],1),[1,91])
