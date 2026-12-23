"""북쪽 사진의 자세가 두 파일에서 같은지"""
from e1_ortho import *; A=load_poses('../work/pose_203.npz'); B_=load_poses('../work/pose_203_t.npz'); c,t,n=side('203','N')
D=[(p[:5],float(np.abs(RW(A[p])-RW(B_[p])).max()),float(np.abs(np.array(A[p][1:4])-B_[p][1:4]).max())) for p in A if 3<(np.array(A[p][1:3])-c)@n<70]; print(len(D),'최대 차',max(d[1] for d in D),max(d[2] for d in D),[d for d in D if d[1]>1e-6])
