"""한 면만의 따로 된 자세: 기준 사진을 벽에 편 그림에 다른 사진들을 SIFT 로 맞추고, 사진마다 회전만 고친다 (자리는 그대로). 다른 면의 자세는 바꾸지 않는다.
사용: rot_align.py <면 json> <면> <꼭대기> <자세> <기준 사진 앞 글자 | img:구운 이름> <고칠 사진,…> <out 자세> [--move: 자리도 함께]"""
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from fc import *
fj,f,T,ps,ref,ot,op=sys.argv[1:8];F=json.load(open(fj))[f];K=Cams(ps);W=Wall(F['a'],F['b'],F['n'],0.,F['gz'],0.,float(T));W.tab=np.array(F['tab'],float);X,x,h=W.grid(.03);ix=lambda q:[k for k,p in enumerate(K.P) if p.startswith(q)][0]
cl=cv2.createCLAHE(4,(8,16));g=lambda i,R=None:cl.apply(cv2.cvtColor(K.warp(i,X,R=R)[0],cv2.COLOR_BGR2GRAY));S=cv2.SIFT_create(8000,contrastThreshold=.01);
if ref.startswith('img:'): n_=ref[4:];B_=cv2.imread(f'{n_}/{n_}_{f}.png',-1);J_=json.load(open(f'{n_}/{n_}_{f}.json'));assert abs(J_['top_m']-float(T))<.01;B_=cv2.resize(B_,(len(x),len(h)),interpolation=cv2.INTER_AREA);k0,d0=S.detectAndCompute(cl.apply(cv2.cvtColor(B_[...,:3],cv2.COLOR_BGR2GRAY)),cv2.erode((B_[...,3]>250).astype(np.uint8),np.ones((9,9)))*255)
else: k0,d0=S.detectAndCompute(g(ix(ref)),None);R=K.R.copy()
R=K.R.copy();CC=K.C.copy()
for q in ot.split(','):
    i=ix(q);Ri=K.R[i]
    for it in range(4):
        k1,d1=S.detectAndCompute(g(i,Ri),None);m=[a for a,b in cv2.BFMatcher().knnMatch(d1,d0,k=2) if a.distance<.8*b.distance];p=np.array([k1[a.queryIdx].pt for a in m]);r=np.array([k0[a.trainIdx].pt for a in m]);lim=(100,40,20,12)[it];s=(np.abs(p-r)<[lim*.6,lim]).all(1);p,r=p[s],r[s]
        if len(p)<8: print(q,'짝 부족',len(p));break
        H,ok=cv2.findHomography(p.astype(np.float32),r.astype(np.float32),cv2.RANSAC,4.);ok=ok.ravel()>0
        if ok.sum()<8: print(q,'짝 부족 (RANSAC)',ok.sum());break
        P=lambda c:X[np.clip(c[:,1].astype(int),0,len(h)-1),np.clip(c[:,0].astype(int),0,len(x)-1)]-K.C[i]
        A,B=P(p[ok]),P(r[ok]);A/=np.linalg.norm(A,axis=1)[:,None];B/=np.linalg.norm(B,axis=1)[:,None]
        U,_,V=np.linalg.svd((A.T@B));Q=V.T@np.diag([1,1,np.sign(np.linalg.det(V.T@U.T))])@U.T   # Q A = B: 벽 점 A 에 있던 그림이 B 로 가야 한다
        Ri=Ri@Q.T;e=np.hypot(*(p[ok]-r[ok]).T)*.03
        print(q,it,'짝',ok.sum(),'어긋남 중앙 %.2f m → 회전 %.2f°'%(np.median(e),np.degrees(np.arccos(np.clip((np.trace(Ri@K.R[i].T)-1)/2,-1,1)))))
    R[ix(q)]=Ri
    if '--move' in sys.argv:     # 이어서 회전 · 자리 (벌 0.5 · 0.5 · 1.5 m) 를 함께 푼다. 짝은 해가 바뀔 때마다 다시 찾는다
        from scipy.optimize import least_squares
        Ci=K.C[i].copy()
        for it in range(4):
            c_=K.C[i].copy();K.C[i]=Ci;k1,d1=S.detectAndCompute(g(i,Ri),None);K.C[i]=c_;m=[a for a,b in cv2.BFMatcher().knnMatch(d1,d0,k=2) if a.distance<.8*b.distance];p=np.array([k1[a.queryIdx].pt for a in m]);r=np.array([k0[a.trainIdx].pt for a in m]);s=(np.abs(p-r)<(25,20,15,12)[it]).all(1);p,r=p[s],r[s]
            if len(p)<15: print(q,'자리: 짝 부족',len(p));break
            G=lambda c:X[np.clip(c[:,1].astype(int),0,len(h)-1),np.clip(c[:,0].astype(int),0,len(x)-1)]
            d=G(p)-Ci;n_=np.linalg.norm(d,axis=1);d/=n_[:,None];Y=G(r)
            def res(v,w=1): M=cv2.Rodrigues(v[:3])[0];e=Y-Ci-v[3:];e/=np.linalg.norm(e,axis=1)[:,None];return np.r_[((e@M.T-d)*n_[:,None]).ravel()/.05,w*(Ci+v[3:]-K.C[i])/np.array([.5,.5,1.5])*np.sqrt(len(p))*.3]
            v=least_squares(res,np.zeros(6),loss='soft_l1').x;e=np.linalg.norm(res(v,0)[:-3].reshape(-1,3),axis=1)*.05;Ri=Ri@cv2.Rodrigues(v[:3])[0];Ci=Ci+v[3:]
        else: print(q,'자리 고침',(Ci-K.C[i]).round(2),'짝',len(p),'남은 차 중앙 %.2f 90 %% %.2f m'%(np.median(e),np.percentile(e,90)));R[i]=Ri;CC[i]=Ci
np.savez(op,pids=np.array(K.P),R=R,C=CC)
