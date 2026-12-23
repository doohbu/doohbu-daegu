"""구운 벽 그림에서 갈색 · 분홍 띠의 윗선 높이 z 를 판마다 낸다 (붉은 정도가 아래로 갈수록 뛰는 곳, z 5–13 m). 사용: band.py <면 json> <면> <이름>"""
import sys,json,cv2,numpy as np
F=json.load(open(sys.argv[1]))[sys.argv[2]];n=sys.argv[3];f=sys.argv[2];J=json.load(open(f'{n}/{n}_{f}.json'));A=cv2.imread(f'{n}/{n}_{f}.png',-1).astype(np.float32);r=.02;z=J['top_m']-(np.arange(len(A))+.5)*r+F['gz'];O=[]
for x in np.arange(0,A.shape[1]-15,15):
    s=(z>5)&(z<13)&(A[:,x:x+15,3].mean(1)>250)
    if s.sum()<380:continue
    p=(A[:,x:x+15,2]-A[:,x:x+15,0]).mean(1)-.35*A[:,x:x+15,:3].mean((1,2));c=np.cumsum(np.r_[0,p]);k=np.flatnonzero((z>5.8)&(z<12.2));w=35;d=(c[k+w]-c[k])/w-(c[k]-c[k-w])/w;j=np.argmax(d)
    if d[j]>14:O.append((x*r,z[k[j]],d[j]))
O=np.array(O);print(n,'기둥 수',len(O),'띠 윗선 z 중앙 %.2f 사분위 %s'%(np.median(O[:,1]),np.percentile(O[:,1],[25,75]).round(2)))
