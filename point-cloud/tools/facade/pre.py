"""다듬기 전 확대 그림: 아래 14 m 와 난간 둘레. 사용: pre.py <이름> <난간 높이 (땅 위)> <줄 수> <out 접두> [면 S]"""
import cv2,sys,json,numpy as np
f=sys.argv[5] if len(sys.argv)>5 else 'S';n,ht,k,o=sys.argv[1],float(sys.argv[2]),int(sys.argv[3]),sys.argv[4];r=.02;A=cv2.imread(f'{n}/{n}_{f}.png',-1);A[A[...,3]==0]=(255,0,255,255);A=np.ascontiguousarray(A[...,:3]);T=json.load(open(f'{n}/{n}_{f}.json'))['top_m']
def lab(B,h1):
    B=np.ascontiguousarray(B).copy()
    for m in range(0,int(B.shape[1]*r)+1,5):cv2.putText(B,str(m),(int(m/r),30),0,1,(0,0,255),3);cv2.line(B,(int(m/r),0),(int(m/r),12),(0,0,255),3)
    for m in range(int(h1-B.shape[0]*r)+1,int(h1)+1):
        for x in range(0,B.shape[1],B.shape[1]//k):cv2.putText(B,str(m),(x,int((h1-m)/r)),0,.7,(0,0,255),2)
    return B
a=lab(A[int((T-14)/r):],14);b=lab(A[max(0,int((T-ht-.6)/r)):int((T-ht+1.4)/r)],min(T,ht+.6));w=A.shape[1]//k
for q,s in((a,'low'),(b,'top')):cv2.imwrite(f'{o}_{s}.jpg',np.concatenate([q[:,i*w:(i+1)*w] for i in range(k)],0),[1,90])
