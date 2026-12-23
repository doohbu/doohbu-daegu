"""한 면만의 따로 된 자세: 벽에 편 그림의 높이 z 가 z' = z1 + (z − z0)·s 로 가도록 사진마다 회전 · 자리를 고친다 (자리에는 0.5 · 0.5 · 1.5 m 의 벌).
사용: pose_zfix.py <면 json> <면> <꼭대기> <자세> <z0> <z1> <s> <사진,…> <out 자세>"""
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from fc import *
from scipy.optimize import least_squares
fj,f,T,ps,z0,z1,s,ot,op=sys.argv[1:10];z0,z1,s=map(float,(z0,z1,s));F=json.load(open(fj))[f];K=Cams(ps);W=Wall(F['a'],F['b'],F['n'],0.,F['gz'],0.,float(T));W.tab=np.array(F['tab'],float);X,x,h=W.grid(1.);X=X[h>8].reshape(-1,3);Y=X.copy();Y[:,2]=z1+(X[:,2]-z0)*s;R,C=K.R.copy(),K.C.copy()
for q in ot.split(','):
    i=[k for k,p in enumerate(K.P) if p.startswith(q)][0];d=X-C[i];d/=np.linalg.norm(d,axis=1)[:,None];n=np.linalg.norm(X-C[i],axis=1)
    def res(p,w=1): M=cv2.Rodrigues(p[:3])[0];e=(Y-C[i]-p[3:]);e/=np.linalg.norm(e,axis=1)[:,None];return np.r_[((e@M.T-d)*n[:,None]).ravel()/.05,w*p[3:]/np.array([.5,.5,1.5])*np.sqrt(len(X))*.3]
    r=least_squares(res,np.zeros(6));p=r.x;M=cv2.Rodrigues(p[:3])[0];e=np.linalg.norm(res(p,0)[:-3].reshape(-1,3),axis=1)*.05;R[i]=R[i]@M;C[i]=C[i]+p[3:];print(q,'회전 %.2f° 자리'%np.degrees(np.linalg.norm(p[:3])),p[3:].round(2),'남은 차 중앙 %.3f 최대 %.3f m'%(np.median(e),e.max()))
np.savez(op,pids=np.array(K.P),R=R,C=C)
