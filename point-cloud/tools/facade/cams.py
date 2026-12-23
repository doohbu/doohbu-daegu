"""면 앞의 사진 자리 (앞 거리 · 벽 따라) 와 판 목록. 사용: cams.py <면 json> <면> <자세>"""
import json,sys,numpy as np
F=json.load(open(sys.argv[1]))[sys.argv[2]];z=np.load(sys.argv[3]);a,n=np.array(F['a']),np.array(F['n']);u=np.array([-n[1],n[0]]);C=z['C'][:,:2]-a;D,A=C@n,C@u;L=max(t[1] for t in F['tab']);print('법선 방위 %.0f° 길이 %.1f 땅 %.2f'%(np.degrees(np.arctan2(*n))%360,L,F['gz']))
for i,t,s in zip(F['ids'],F['tab'],F['status']):print(i,[round(x,2) for x in t],s)
print([(str(z['pids'][i])[:8],int(D[i]),int(A[i])) for i in np.argsort(A) if 8<D[i]<60 and -25<A[i]<L+25])
