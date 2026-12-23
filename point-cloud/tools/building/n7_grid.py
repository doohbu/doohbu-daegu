"""n6 띠를 경계마다 한 열로. 띠의 대비를 늘림. n7_grid.py <출력> 이름:s:d …"""
from nlib import *
px=100; COL=[]
for a in sys.argv[2:]:
    nm,s0,d=a.split(':'); s0,d=float(s0),float(d); S=s0-1+np.arange(2*px)/px; T=[]
    for sp,dp,p in cams(s0,s0,d):
        V=rgb((p,P[p],plane(S,np.arange(36,10,-.05),d))); M=np.median(V,0); g=M.mean(1); lo,hi=np.percentile(g,[2,98]); M=np.clip((M-M.mean(0))/(hi-lo+6)*200+128,0,255).astype(np.uint8); Q=rgb((p,P[p],plane(S,np.arange(20.5,20,-1/px),d))); I=np.vstack([np.repeat(M[None],44,0),Q]).copy()
        for i in range(21): X=int(i*.1*px); cv2.line(I,(X,0),(X,12 if i%5==0 else 5),(0,0,255),1); i%5==0 and cv2.putText(I,'%.1f'%(s0-1+i*.1),(X+2,12),0,.36,(0,0,255),1)
        cv2.putText(I,f'{p[:4]} s{sp:.0f} d{dp:.0f}',(3,88),0,.4,(255,0,255),1); T.append(cv2.copyMakeBorder(I,0,3,0,6,0))
    COL.append((nm,T))
m=max(len(T) for _,T in COL); h=T[0].shape
cv2.imwrite(sys.argv[1],np.hstack([np.vstack([cv2.putText(np.zeros((20,h[1],3),np.uint8),nm,(3,15),0,.5,(0,255,255),1)]+T+[np.zeros(h,np.uint8)]*(m-len(T))) for nm,T in COL]))
