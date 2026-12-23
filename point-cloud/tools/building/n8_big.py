"""색 차가 약한 경계: 사진 한 장씩 크게, 대비 늘림. n8_big.py <출력> s d id머리 …"""
from nlib import *
s0,d=float(sys.argv[2]),float(sys.argv[3]); px=110; S=np.arange(s0-1.6,s0+1.6,1/px); Z=np.arange(24.5,20.2,-1/px); T=[]
for h in sys.argv[4:]:
    p=next(q for q in P if q.startswith(h)); I=rgb((p,P[p],plane(S,Z,d))); L=cv2.cvtColor(I,cv2.COLOR_BGR2LAB); L[...,0]=cv2.createCLAHE(5,(4,4)).apply(L[...,0]); I=cv2.cvtColor(L,cv2.COLOR_LAB2BGR)
    for i in range(33): X=int(i*.1*px); cv2.line(I,(X,0),(X,16 if i%5==1 else 6),(0,0,255),1); i%5==1 and cv2.putText(I,'%.1f'%(s0-1.6+i*.1),(X+2,16),0,.42,(0,0,255),1)
    cv2.putText(I,f'{p[:4]} s{CAM[p][0]:.0f} d{CAM[p][1]-d:.0f}',(4,460),0,.6,(255,0,255),2); T.append(cv2.copyMakeBorder(I,0,4,0,4,0))
T+=[T[0]*0]*(-len(T)%4); cv2.imwrite(sys.argv[1],np.vstack([np.hstack(T[i:i+4]) for i in range(0,len(T),4)]))
