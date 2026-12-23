"""경계 확대: 사진마다 z 10–36 의 세로 가운데값 띠 (층마다 바뀌는 것이 지워짐) + z 19–21 조각. 120 px/m, 눈금 0.1 m. n6_strip.py <출력> s d"""
from nlib import *
out,s0,d=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]); px=120; S=np.arange(s0-1.5,s0+1.5,1/px); T=[]
for sp,dp,p in cams(s0,s0,d):
    M=np.median(rgb((p,P[p],plane(S,np.arange(36,10,-.05),d))),0).astype(np.uint8); I=np.vstack([np.repeat(M[None],34,0),rgb((p,P[p],plane(S,np.arange(20.6,20,-1/px),d)))]).copy()
    for i in range(31): X=int(i*.1*px); cv2.line(I,(X,0),(X,14 if i%5==0 else 5),(0,0,255),1); i%5==0 and cv2.putText(I,'%.1f'%(s0-1.5+i*.1),(X+2,14),0,.38,(0,0,255),1)
    cv2.putText(I,f'{p[:4]} s{sp:.0f} d{dp:.0f}',(3,100),0,.45,(255,0,255),1); T.append(cv2.copyMakeBorder(I,0,3,0,0,0))
cv2.imwrite(out,np.vstack(T)); print(out,len(T))
