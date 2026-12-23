"""208동 동쪽 큰길 사진: 자리, 처음 자세와의 차, 다른 동 자세 파일과의 차, 각 동까지 거리, 메시 벽 점 수"""
from flib import *
P=load_poses('../work/pose_208.npz'); c,u,w=frame('208'); n=w; O_={k:load_poses(f'../work/pose_{k}.npz') for k in('201','202','203','205','206','207')}; E0=load_poses('../work/pose_208_e0.npz'); A0=load_poses('../work/pose_208_a.npz')
print({k:(((V[k]-c)@-u).round(0).tolist(),((V[k]-c)@w).round(0).tolist()) for k in KS})
ang=lambda a,b: math.degrees(math.acos(np.clip((np.trace(RW(a)@RW(b).T)-1)/2,-1,1)))
for p,q in sorted(P.items(),key=lambda x:((np.array(x[1][1:3])-c)@-u)):
    x=np.array(q[1:3])-c; s,d=x@-u,x@w
    if s>-45: continue
    t=[p[:4]+('h' if held(p) else ''),'s%.0f d%.0f z%.2f'%(s,d,q[3])]; i=np.array(pose0(p)[1:3])-q[1:3]; t.append('색인과 차 s%.2f d%.2f'%(-(i@-u),-(i@w)))
    for k,Q in list(O_.items())+[('e0',E0),('a',A0)]:
        if p in Q: y=np.array(Q[p][1:3])-q[1:3]; t.append('%s: s%+.2f d%+.2f z%+.2f 각%.2f'%(k,y@-u,y@w,Q[p][3]-q[3],ang(Q[p],q)))
    f=WK+'cache/'+p+'.npz'
    if os.path.exists(f): z=np.load(f)['t']; t.append('메시벽 '+str({KS[i]:int((z==i).sum()) for i in range(len(KS)) if (z==i).sum()>200}))
    print(' '.join(t))
