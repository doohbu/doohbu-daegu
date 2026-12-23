"""서쪽 거리 사진 자세: 고친 것과 앞 것의 차, 그리고 두 동 뒷면에서 쓰는 사진과 겹치는가"""
from e1_ortho import *
z=np.load('../facade/work/pose203nW2_conv.npz',allow_pickle=True); A={str(p):(r,c_) for p,r,c_ in zip(z['pids'],z['R'],z['C'])}; P3=load_poses('../work/pose_203_t.npz'); c3,u,w=frame('203'); fr={k:frame(k) for k in('203','205','208')}
f=lambda R1,R2: math.degrees(math.acos(np.clip((np.trace(R1@R2.T)-1)/2,-1,1)))
PP={k:load_poses(f'../work/pose_{k}.npz') for k in('205','208','201','206','207')}; n_=0
for p,(r,c_) in A.items():
    if p not in P3: continue
    a=f(r,RW(P3[p])); a2=f(r.T,RW(P3[p])); a=min(a,a2); d=np.array(c_)-P3[p][1:4]
    if a>.05 or np.abs(d).max()>.03:
        x=np.array(P3[p][1:3])-c3; print(p[:5],'h' if held(p) else '-','203틀 u %.0f w %.0f'%(x@u,x@w),'각 %.2f° 자리차 동 %.2f 북 %.2f 위 %.2f'%(a,*d),'쓰는 동',{k:(round(float((np.array(q[p][1:3])-fr[k][0])@-fr[k][1]) if k in fr else 0),round(float((np.array(q[p][1:3])-fr[k][0])@fr[k][2]) if k in fr else 0)) for k,q in PP.items() if p in q}); n_+=1
print(n_,'장 바뀜 /',len(A))
print('203 앞면 쪽 자세와 두 동 자세의 차 (같은 사진)'); 
for k in('205','208'):
    q=PP[k]; o=[p for p in q if p in P3]; D=np.array([np.array(q[p][1:4])-P3[p][1:4] for p in o]); an=[f(RW(q[p]),RW(P3[p])) for p in o]; print(k,len(o),'자리 차 중앙',np.median(abs(D),0).round(2),'최대',abs(D).max(0).round(2),'각 중앙 %.2f 최대 %.2f'%(np.median(an),max(an)))
