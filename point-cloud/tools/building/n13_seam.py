"""참고: 세로 홈 벽의 깊이를 가로 이음매(높이 시차)로만. 열 평균의 z 옆모습을 고역 통과 → 쌍별 상관"""
import n3_depth as N; from nlib import *
def one(a):
    A,i=a; nm,s0,s1,d=A[i]; L=(s0,A[i-1][3]) if i else None; R_=(s1,A[i+1][3]) if i<len(A)-1 else None; C=cams(s0,s1,d); S=np.arange(s0+.15,s1-.15,.05); Z=np.arange(36,10,-.02); ds=d+np.arange(-1,1.01,.04); q=np.full((len(ds),len(C),len(C)),np.nan)
    for j,x in enumerate(ds):
        G=[]
        for *_,p in C:
            m=vis(S,x,p,L,R_)
            if m.sum()<8: G.append(None); continue
            v=np.median(grab(p,P[p],plane(S[m],Z,x)).astype(np.float32),1); v=cv2.GaussianBlur(v[:,None],(1,0) if 0 else (0,0),1.5)[:,0]-cv2.GaussianBlur(v[:,None],(0,0),12)[:,0]; G.append((v-v.mean())/(v.std()+1e-3))
        for u in range(len(C)):
            for w in range(u):
                if G[u] is not None and G[w] is not None: q[j,u,w]=q[j,w,u]=(G[u]*G[w]).mean()
    W=N.weight(C,(s0+s1)/2); I=list(range(len(C))); return nm,N.peak(q,I,ds,W),[N.peak(q,I[k::3],ds,W) for k in range(3)]
if __name__=='__main__':
    A=json.load(open(sys.argv[1]))
    with ProcessPoolExecutor(NW) as ex:
        for r in ex.map(one,[(A,i) for i in range(len(A))]): print(r[0],'이음매 d %s 상관 %.2f'%(None if r[1][0] is None else round(r[1][0],2),r[1][1]),[(None if g[0] is None else round(g[0],2),round(g[1],2)) for g in r[2]])
