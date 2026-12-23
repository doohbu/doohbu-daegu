"""여러 사진을 한 평면에 펴서 줄지어 봄. n17_look.py <출력> s0 s1 d z0 z1 px 최대장수 [fit|all]"""
from nlib import *
o,s0,s1,d,z0,z1,px,mx=sys.argv[1],*map(float,sys.argv[2:9]); C=[]
for w in ('fit','held'): C+=[x+(w,) for x in cams(s0,s1,d,w,lim=2.)]
sm=(s0+s1)/2; C=sorted(sorted(C,key=lambda x:abs(x[0]-sm)/x[1]+(.3 if x[3]=='held' else 0))[:int(mx)]); S=np.arange(s0,s1,1/px); Z=np.arange(z1,z0,-1/px); T=[]
with ProcessPoolExecutor(NW) as ex: R_=list(ex.map(rgb,[(p,P[p],plane(S,Z,d)) for _,_,p,_ in C]))
for (sp,dp,p,w),I in zip(C,R_):
    I=mark(I,S,Z,int(px),1 if px>=25 else 5); cv2.putText(I,f'{p[:4]}{"h" if w=="held" else ""} s{sp:.0f} d{dp:.0f}',(5,len(Z)-6),0,.55,(255,0,255),2); T.append(I)
cv2.imwrite(o,np.vstack(T)); print(o,len(T))
