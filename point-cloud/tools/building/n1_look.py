"""좁은 판 확인 그림: 한 평면(d)에 편 사진 한 장씩, z 18–23. n1_look.py <출력> s0 s1 d"""
from e1_ortho import *; out=sys.argv[1]; s0,s1,d=map(float,sys.argv[2:5]); px=int(sys.argv[5]) if len(sys.argv)>5 else 60; P=load_poses('../work/pose_203_t.npz'); c,t,n=side('203','N'); sm=(s0+s1)/2
C=sorted([x for x in choose('203',P,'N',d,'all',s0,s1) if abs(x[0]-sm)<2.0*x[1]],key=lambda x:abs(x[0]-sm)/x[1])[:9]; C.sort(); S=np.arange(s0,s1,1/px); Z=np.arange(22.5,18.5,-1/px); W=np.zeros((len(Z),len(S),3)); W[...,:2]=c+t*S[None,:,None]+n*d; W[...,2]=Z[:,None]; T=[]
for sp,dp,p in C:
    I=mark(rgb((p,P[p],W)),S,Z,px,1); cv2.putText(I,f'{p[:5]}{"h" if held(p) else ""} s{sp:.0f} d{dp:.0f}',(5,len(Z)-6),0,.6,(255,0,255),2); T.append(I)
cv2.imwrite(out,np.vstack(T)); print(out,T[0].shape,len(T))
