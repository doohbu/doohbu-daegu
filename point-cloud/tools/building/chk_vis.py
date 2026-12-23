from c2_sweep import *; from matplotlib.path import Path
k,f,d0=sys.argv[1],sys.argv[2],float(sys.argv[3]); P=load_poses(f'../work/pose_{k}.npz'); c,t,n=side(k,f); r=V[k]-c; s0,s1=(r@t).min(),(r@t).max(); print('s',s0.round(1),s1.round(1),'바깥 끝',(r@n).max().round(1))
C=choose(k,P,f,d0,'fit',s0-1.2,s1+1.2); I=np.unique(np.linspace(0,len(C)-1,16).round().astype(int)); PA={q:Path(v) for q,v in V.items() if q!=k}
for j,(s,d,p) in enumerate(C):
    x=np.array(P[p][1:3]); w=[c+t*q+n*(d0+.3) for q in np.linspace(s0+1,s1-1,8)]; b=[any(PA[q].contains_points(x+(y-x)*np.linspace(0,1,120)[:,None]).any() for q in PA) for y in w]; ob=[abs(q-s)>1.5*d for q in np.linspace(s0+1,s1-1,8)]; print('*' if j in I else ' ',p[:6],'s%.0f d%.0f'%(s,d),'가림',''.join('x' if a else ('/' if o else '.') for a,o in zip(b,ob)))
