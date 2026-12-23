"""203동 앞면 땅 높이에 틀린 서쪽 사진이 준 영향 (h1_ends 와 같은 영역, 읽기만)"""
from flib import *
P=load_poses('../work/pose_203.npz'); c,u,w=frame('203'); r=np.c_[(V['203']-c)@u,(V['203']-c)@w]; BAD=('mWX0','NLrs','w3ws','RoHU','yVnC','abrc','f2Q0','ZLGF'); L=[]
for p,q in P.items():
    f=WK+'cache/'+p+'.npz'
    if not os.path.exists(f): continue
    g=world(np.load(f)['G'].astype(float),q); x=np.c_[(g[:,:2]-c)@u,(g[:,:2]-c)@w]; m=(x[:,0]>r[:,0].min()-9)&(x[:,0]<r[:,0].max()+9)&(x[:,1]>r[:,1].min()-9)&(x[:,1]<r[:,1].min()-1.5)
    if m.sum()>5: L.append((p[:4],p.startswith(BAD),g[m,2]))
a=np.concatenate([x[2] for x in L]); b=np.concatenate([x[2] for x in L if not x[1]]); print('앞면 땅 모두 %.2f (%d장) · 틀린 사진 빼면 %.2f'%(np.median(a),len(L),np.median(b)),[(x[0],round(float(np.median(x[2])),2),len(x[2])) for x in L if x[1]])
