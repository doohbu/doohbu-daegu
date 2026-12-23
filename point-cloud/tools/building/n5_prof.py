"""갈라진 판의 깊이 곡선: 사진 쌍마다 따로, 0.1 m 칸. n5_prof.py 이름:s0:s1:d:dL:dR …"""
import n3_depth as N; from nlib import *
if __name__=='__main__':
    J=[]
    for a in sys.argv[1:]:
        nm,*v=a.split(':'); s0,s1,d,dl,dr=map(float,v); C=cams(s0,s1,d); C=[C[k] for k in np.unique(np.linspace(0,len(C)-1,15).round().astype(int))]; J.append((nm,s0,s1,(s0,dl),(s1,dr),C,d+np.arange(-1.2,1.21,.05),10.,36.))
    with ProcessPoolExecutor(NW) as ex:
        for j,(nm,q) in zip(J,ex.map(N.one,J)):
            C,ds=j[5:7]; print(nm,' '.join('%.0f/%.0f'%(x[0],x[1]) for x in C)); print('  합',' '.join('%+.1f:%.2f'%(ds[i],np.nanmean(q[i])) for i in range(0,len(ds),2)))
            for i in range(len(C)):
                r=[]
                for k in range(len(C)):
                    v=q[:,i,k]; r.append(' .   ' if not np.isfinite(v).all() or np.nanmax(v)<.35 else '%+.2f'%ds[np.nanargmax(v)])
                print('  %4.0f/%2.0f'%C[i][:2],' '.join(r))
