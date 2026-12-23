"""208동 뒷면만의 자세: N06–N08 · E01 무늬에 사진 한 장씩 맞춤. r1_pose.py <출력 npz>"""
import os; os.environ['K']='208'; os.environ['FC']='N'
from nlib import *; import sba
sg=lambda f: side('208',f)
A={a[0]:a for a in json.load(open('../work/back208/final.json'))}; PX_=20
PL=[]   # (이름, c, t, n, s0, s1, d, z0, z1)
for nm in ('N06','N07','N08'): PL.append((nm,)+sg('N')+(A[nm][1]+.1,A[nm][2]-.1,A[nm][3],38.,51.))
PL.append(('E01',)+sg('E')+(-11.4,-2.7,41.47,28.,51.))
def warp(p,q,pl,mg=0.):
    nm,cc,tt,nn,s0,s1,d,z0,z1=pl; S=np.arange(s0-mg,s1+mg,1/PX_); Z=np.arange(z1+mg,z0-mg,-1/PX_); W=np.zeros((len(Z),len(S),3)); W[...,:2]=cc+tt*S[None,:,None]+nn*d; W[...,2]=Z[:,None]; g=grab(p,q,W).astype(np.float32); return g
def norm(g): g=cv2.GaussianBlur(g,(0,0),1.); g=g-cv2.GaussianBlur(g,(0,0),50); return g/(g.std()+2)
def see(p,q,pl):
    nm,cc,tt,nn,s0,s1,d,*_=pl; x=np.array(q[1:3])-cc; h=x@nn-d; s=x@tt; return h>6 and max(0,s0-s,s-s1)<4.6*h and np.hypot(h,max(0,s0-s,s-s1))<125
def match(ref,g,m,mz):
    r=cv2.matchTemplate(g,ref,cv2.TM_CCOEFF_NORMED); i,j=np.unravel_index(r.argmax(),r.shape); ok=0<i<r.shape[0]-1 and 0<j<r.shape[1]-1; return (j-m)/PX_,-(i-mz)/PX_,float(r[i,j]),ok
def refs():
    O={}
    for pl in PL:
        if pl[0]=='E01': ids=[p for p in P if p[:4] in('oK3P','U0z3','oasR','qJo1')]
        else: ids=[p for sp,dp,p in cams(pl[4],pl[5],pl[6]) if sp>5]
        G=[norm(warp(p,P[p],pl,1.)) for p in ids]; k=int(PX_); ref=np.median([g[k:-k,k:-k] for g in G],0).astype(np.float32); T=[]
        for _ in range(3):
            T=[]; sh=[]
            for p,g in zip(ids,G):
                dx,dz,q,ok=match(ref,g,k,k); sh.append((p[:4],round(dx,2),round(dz,2),round(q,2)))
                if q>.4 and ok: a=int(round(dx*PX_))+k; b=k-int(round(dz*PX_)); T.append((g[b:b+ref.shape[0],a:a+ref.shape[1]],dx,dz))
            if len(T)>2: mx,mz=np.median([x[1] for x in T]),np.median([x[2] for x in T]); ref=np.median([x[0] for x in T],0).astype(np.float32); ref=cv2.warpAffine(ref,np.float32([[1,0,mx*PX_],[0,1,-mz*PX_]]),ref.shape[::-1],borderMode=cv2.BORDER_REPLICATE)
        O[pl[0]]=ref; print('기준',pl[0],len(T),'장',sh,flush=True)
    return O
def fit(a):
    p,REF=a; q=list(P[p]); R0=RW(P[p]).copy(); C0=np.array(P[p][1:4],float); Rc,Cc=R0.copy(),C0.copy(); Q=lambda: (q[0],*Cc,Rc); log=[]; use=[pl for pl in PL if see(p,P[p],pl)]
    if not use: return p,None
    for it in range(7):
        big=it<2; m,mz=(5.,1.3) if it==0 else (2.5,1.) if it==1 else (1.2,.8) if it<4 else (.7,.6); ob=[]
        for pi,pl in enumerate(use):
            ref=REF[pl[0]]; g=norm(warp(p,Q(),pl,max(m,mz))); M=int(max(m,mz)*PX_); H,L=ref.shape; tw,th=(L,H) if big and it==0 else (min(L,int(7*PX_)),int(6.4*PX_)) if big else (min(L,int(4.2*PX_)),int(4.2*PX_))
            nx,nz=max(1,round(L/tw)),max(1,round(H/th))
            for a_ in range(nx):
                for b_ in range(nz):
                    x0=int((L-tw)*a_/max(1,nx-1)) if nx>1 else 0; y0=int((H-th)*b_/max(1,nz-1)) if nz>1 else 0; r=ref[y0:y0+th,x0:x0+tw]; mx,mzz=int(m*PX_),int(mz*PX_); s=g[y0+M-mzz:y0+M+th+mzz,x0+M-mx:x0+M+tw+mx]
                    if r.std()<.15: continue
                    dx,dz,qq,ok=match(r,s,mx,mzz); chk=(a_+b_)%2==1 and not big
                    if ok and qq>(.3 if big else .5): ob.append((pl,pl[4]+(x0+tw/2)/PX_,pl[8]-(y0+th/2)/PX_,dx,dz,qq,chk))
        fo=[o for o in ob if not o[6]]
        if it==6 or len(fo)<(1 if big else 3): break
        X=np.array([np.r_[o[0][1]+o[0][2]*o[1]+o[0][3]*o[0][6],o[2]] for o in fo]); Y=np.array([np.r_[o[0][1]+o[0][2]*(o[1]+o[3])+o[0][3]*o[0][6],o[2]+o[4]] for o in fo]); w0=np.array([o[5] for o in fo])   # 사진에서 벽 점 X 가 보인 방향 = 지금 자세로 Y 를 보는 방향
        b=(Y-Cc)@Rc.T; b/=np.linalg.norm(b,axis=1,keepdims=True); T_=sba.tang(b); sR=math.radians(1.5); sC=np.array([.5,.5,.3])
        for _ in range(25):
            D=(X-Cc)@Rc.T; r_=np.linalg.norm(D,axis=1); y=D/r_[:,None]; e=1024*np.einsum('nij,nj->ni',T_,y); w=w0/(1+(e**2).sum(1)/(30 if big else 8)**2); Pm=1024*np.einsum('nij,njk->nik',T_,(np.eye(3)-y[:,:,None]*y[:,None])/r_[:,None,None]); Jm=np.concatenate([-np.einsum('nij,njk->nik',Pm,sba.skew(D)),-np.einsum('nij,jk->nik',Pm,Rc)],2); lw=1/8.**2
            dR=Rc@R0.T; v=np.array([dR[2,1]-dR[1,2],dR[0,2]-dR[2,0],dR[1,0]-dR[0,1]])/2; H_=lw*np.einsum('n,nji,njk->ik',w,Jm,Jm)+np.diag(np.r_[[1/sR**2]*3,1/sC**2]); g_=-lw*np.einsum('n,nji,nj->i',w,Jm,e)-np.r_[v/sR**2,(Cc-C0)/sC**2]; dd=np.linalg.solve(H_,g_); Rc=sba.rodr(dd[:3])@Rc; Cc=Cc+dd[3:]
    f=np.array([np.hypot(o[3],o[4]) for o in ob if not o[6]]); h=np.array([np.hypot(o[3],o[4]) for o in ob if o[6]]); dR=Rc@R0.T; ang=math.degrees(math.acos(np.clip((np.trace(dR)-1)/2,-1,1))); az=lambda R: math.degrees(math.atan2(R[1,0],R[1,1]))
    return p,dict(R=Rc,C=Cc,nf=len(f),nh=len(h),ef=float(np.median(f)) if len(f) else 9.,eh=float(np.median(h)) if len(h) else 9.,ang=ang,yaw=(az(Rc)-az(R0)+180)%360-180,ds=float((Cc-C0)[:2]@t),dd=float((Cc-C0)[:2]@n),dz=float(Cc[2]-C0[2]),pl=sorted({o[0][0] for o in ob}),shift=None)
if __name__=='__main__':
    REF=refs(); [cv2.imwrite(f'../figs/back2/ref_{k}.png',np.clip(v*50+128,0,255).astype(np.uint8)) for k,v in REF.items()]
    ids=[p for p,(s,x) in CAM.items() if 6<x<62 and -80<s<105]; keep={}; Q=dict(P)
    with ProcessPoolExecutor(NW) as ex: R_=list(ex.map(fit,[(p,REF) for p in sorted(ids,key=lambda p:CAM[p])]))
    for p,r in R_:
        if r is None: print(p[:4],'기준 벽 안 보임'); continue
        ok=r['nh']>=4 and r['nf']>=4 and r['eh']<=.3; X=np.r_[c+t*-30+n*1.41,40.]; f=lambda q,Rr,Cc: None
        # N02 가운데 (s −30) 에서 벽을 따라 옮겨지는 양: 앞 자세로 읽은 자리 − 고친 자세로 읽은 자리
        b=(X-r['C'])@r['R'].T; g=RW(P[p]).T@b; g=g if True else 0; C0=np.array(P[p][1:4]); k_=((np.r_[c+n*1.41,0]-C0)[:2]@n)/(g[:2]@n); mv=float(((C0+g*k_)[:2]-c)@t+30)
        print('%s%s s%.0f d%.0f | %s | 방위 %+.2f° 각 %.2f° 자리 s%+.2f d%+.2f z%+.2f | 맞춤 %d조각 %.2f · 안 쓴 %d조각 %.2f m | N02 에서 밀렸던 양 %+.2f m | %s'%(p[:4],'h' if held(p) else '',*CAM[p],'·'.join(r['pl']),r['yaw'],r['ang'],r['ds'],r['dd'],r['dz'],r['nf'],r['ef'],r['nh'],r['eh'],mv,'씀' if ok else '버림'))
        if ok: keep[p]=r; r['mv']=mv
    kk=list(keep); np.savez(sys.argv[1],ids=np.array(kk),pose=np.array([[math.degrees(math.atan2(keep[p]['R'][1,0],keep[p]['R'][1,1])),*keep[p]['C']] for p in kk]),R=np.stack([keep[p]['R'] for p in kk])); json.dump({p:{a:b for a,b in r.items() if a not in('R','C')} for p,r in R_ if r},open('../work/back2/fit.json','w'),indent=1); print('씀',len(kk),'잰 쪽',sum(not held(p) for p in kk))
