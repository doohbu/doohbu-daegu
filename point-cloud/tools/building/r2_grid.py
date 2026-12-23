"""넓은 경계 그림 (±2 m). 위 띠 = z 구간의 세로 가운데값 (대비 늘림), 아래 = 그 구간 사진. r2_grid.py <출력> z0 z1 이름:s:d …"""
from nlib import *
px=90; z0,z1=float(sys.argv[2]),float(sys.argv[3]); COL=[]
for a in sys.argv[4:]:
    nm,s0,d=a.split(':'); s0,d=float(s0),float(d); S=s0-2+np.arange(4*px)/px; T=[]
    for sp,dp,p in cams(s0,s0,d,'fit',2.05,8,62):
        V_=rgb((p,P[p],plane(S,np.arange(z1,z0,-.05),d))); M=np.median(V_,0); g=M.mean(1); lo,hi=np.percentile(g,[2,98]); M=np.clip((M-M.mean(0))/(hi-lo+6)*200+128,0,255).astype(np.uint8); Q=rgb((p,P[p],plane(S,np.arange(z1-1,z1-2.6,-1/px),d))); I=np.vstack([np.repeat(M[None],36,0),Q]).copy()
        for i in range(41): X=int(i*.1*px); cv2.line(I,(X,0),(X,14 if i%5==0 else 5),(0,0,255),1); i%5==0 and cv2.putText(I,'%.1f'%(s0-2+i*.1),(X+2,13),0,.38,(0,0,255),1)
        cv2.putText(I,f'{p[:4]} s{sp:.0f} d{dp:.0f} k{(s0-sp)/dp:+.1f}',(3,175),0,.5,(255,0,255),1); T.append(cv2.copyMakeBorder(I,0,3,0,6,0))
    COL.append((nm,T))
m=max(len(T) for _,T in COL); h=COL[0][1][0].shape; cv2.imwrite(sys.argv[1],np.hstack([np.vstack([cv2.putText(np.zeros((20,h[1],3),np.uint8),nm,(3,15),0,.5,(0,255,255),1)]+T+[np.zeros(h,np.uint8)]*(m-len(T))) for nm,T in COL]))
