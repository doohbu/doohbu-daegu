"""208 대강 깊이: 넓게(±3 m) 훑고 쌍별 꼭대기를 봄. z 20–50"""
import n3_depth as N; from nlib import *
if __name__=='__main__':
    A=json.load(open(sys.argv[1])); z0,z1=map(float,sys.argv[2:4]); J=[]
    for nm,s0,s1,d in A: C=[x for x in cams(s0,s1,d,'fit',2.,8,60)]; J.append((nm,s0,s1,None,None,C,d+np.arange(-3,3.01,.1),z0,z1))
    with ProcessPoolExecutor(NW) as ex:
        for a,(nm,q) in zip(J,ex.map(N.one,J)):
            C,ds=a[5:7]; print(nm,'%.1f–%.1f'%a[1:3])
            for i in range(len(C)):
                r=[]
                for k in range(len(C)):
                    v=q[:,i,k]; r.append('  .   ' if k==i or not np.isfinite(v).any() or np.nanmax(v)<.3 else '%+.1f/%2.0f'%(ds[np.nanargmax(v)],100*np.nanmax(v)))
                print('%5s %4.0f/%2.0f'%(C[i][2][:4],*C[i][:2]),' '.join(r))
