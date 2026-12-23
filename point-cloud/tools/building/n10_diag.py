"""판마다 무리 안 사진 · 쌍: 전체 깊이에서의 상관, 시차 무게. n10_diag.py <판 json> 이름 …"""
import n3_depth as N; from nlib import *
if __name__=='__main__':
    A=json.load(open(sys.argv[1])); J=[]
    for i,(nm,s0,s1,d) in enumerate(A):
        if nm not in sys.argv[2:]: continue
        C=cams(s0,s1,d); J.append((nm,s0,s1,(s0,A[i-1][3]) if i else None,(s1,A[i+1][3]) if i<len(A)-1 else None,C,d+np.arange(-1.2,1.21,.05),10.,36.))
    with ProcessPoolExecutor(NW) as ex:
        for a,(nm,q) in zip(J,ex.map(N.one,J)):
            C,ds=a[5],a[6]; W=N.weight(C,(a[1]+a[2])/2); al,_=N.peak(q,list(range(len(C))),ds,W); print(nm,'전체 d %.2f'%al)
            for i in range(len(C)):
                r=[]
                for k in range(len(C)):
                    v=q[:,i,k]; r.append('  .   ' if k==i or not np.isfinite(v).all() else '%+.1f/%2.0f'%(ds[np.argmax(v)],100*v.max()))
                print('%5s %4.0f/%2.0f'%(C[i][2][:4],*C[i][:2]),' '.join(r),' w',' '.join('%.1f'%x for x in W[i]))
