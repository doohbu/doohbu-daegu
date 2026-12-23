"""판마다: 잰 쪽 사진 가운데값 ↔ 안 쓴 사진 한 장씩의 어긋남. n12_h3.py <판 json> <출력 json>"""
from nlib import *; from j1_h3 import off
def one(a):
    i,A=a; nm,s0,s1,d=A[i]; L=(s0,A[i-1][3]) if i else None; R_=(s1,A[i+1][3]) if i<len(A)-1 else None; S=np.arange(s0-.05,s1+.05,1/PX); Z=np.arange(40,8,-1/PX); m=24; out=[]
    g=lambda p,SS: cv2.cvtColor(rgb((p,P[p],plane(SS,Z,d))),cv2.COLOR_BGR2GRAY).astype(np.float32)
    F=cams(s0,s1,d); F=sorted(F,key=lambda x:abs(x[0]-(s0+s1)/2)/x[1])[:7]; G=np.array([np.where(vis(S,d,p,L,R_)[None],g(p,S),np.nan) for *_,p in F]); 
    with np.errstate(all='ignore'): ref=np.nanmedian(G,0); nv=np.isfinite(G).sum(0).min(0)
    for sp,dp,p in cams(s0,s1,d,'held'):
        E=np.arange(s0-.05-1.2,s1+.05+1.2,1/PX); H=g(p,E); vh=vis(S,d,p,L,R_)&(nv>=3); k=np.flatnonzero(vh)
        if len(k)<16: continue
        a0,a1=k[0],k[-1]+1
        for x0 in range(a0,max(a0+1,a1-47),48):
            x1=min(x0+48,a1)
            for zc in (12+3,21,27,33):
                y=int((Z[0]-zc)*PX); hh=60; q=ref[y-hh:y+hh,x0:x1]
                if y-hh-m<0 or y+hh+m>len(Z) or not np.isfinite(q).all(): continue
                b=H[y-hh-m:y+hh+m,x0:x1+2*m] if x1+2*m<=H.shape[1] else None
                if b is None: continue
                b,q=[cv2.GaussianBlur(v.astype(np.float32),(0,0),1.) for v in (b,q)]; r=cv2.matchTemplate(b,q,cv2.TM_CCOEFF_NORMED); u,v=np.unravel_index(r.argmax(),r.shape)
                out.append((p[:5],(v-m)/PX,-(u-m)/PX,float(r[u,v]),bool(0<u<2*m and 0<v<2*m)))
    return nm,len(F),out
if __name__=='__main__':
    A=json.load(open(sys.argv[1])); res={}; allv=[]
    with ProcessPoolExecutor(NW) as ex:
        R_=list(ex.map(one,[(i,A) for i in range(len(A))]))
    for nm,nf,o in R_:
        v=[x for x in o if x[4] and x[3]>.45]; h=np.array([np.hypot(x[1],x[2]) for x in v]); ph=sorted({x[0] for x in v}); allv+=[(nm,*x) for x in v]; res[nm]=dict(win=[(x[0],x[1],x[2]) for x in v],n=len(v),tot=len(o),photos=ph,med=float(np.median(h)) if len(h) else None); print(nm,'창 %d/%d 사진 %d'%(len(v),len(o),len(ph)),'중앙 %s'%(round(float(np.median(h)),3) if len(h) else None),{p:tuple(np.round(np.median([x[1:3] for x in v if x[0]==p],0),2).tolist()) for p in ph})
    
    # 참고: 사진마다 다른 판들 (가운데가 12 m 안) 에서의 공통 밀림을 빼고 다시. 그 판 자신은 쓰지 않는다
    mid={a[0]:(a[1]+a[2])/2 for a in A}
    for nm in res:
        w=[]
        for p in res[nm]['photos']:
            o=[x[1:] for k in res if k!=nm and abs(mid[k]-mid[nm])<12 for x in res[k]['win'] if x[0]==p]
            if len(o)>=4: b=np.median(np.array(o),0); w+=[float(np.hypot(x[1]-b[0],x[2]-b[1])) for x in res[nm]['win'] if x[0]==p]
        res[nm]['med_rel']=float(np.median(w)) if w else None; res[nm]['n_rel']=len(w); print('  이웃 판의 공통 밀림을 빼면',nm,len(w),res[nm]['med_rel'])
    print('전체 중앙 %.3f'%np.median([np.hypot(x[2],x[3]) for x in allv])); json.dump(res,open(sys.argv[2],'w'),indent=1)
