"""북쪽 판 목록 (면 좌표 s,d) 과 북쪽을 보는 파노라마 목록"""
from e1_ortho import *
P=load_poses('../work/pose_203_t.npz'); J=json.load(open(B+'walls.json'))['towers']['203']['walls']; c,t,n=side('203','N')
print({k:v for k,v in J[0].items()})
for a in J:
    if a['face']=='N' or a['kind']=='end':
        q=np.array(a['corners'])[:2,:2]-c; print(a['id'],a['kind'],a['status'],a.get('uncertainty_m'),a.get('relief_m'),'s %.2f–%.2f d %.2f–%.2f'%(*(q@t),*(q@n)),a['z_bottom'],a['z_top'],a['source'][-24:])
print('cam')
for p,q in sorted(P.items(),key=lambda x:(np.array(x[1][1:3])-c)@t):
    x=np.array(q[1:3])-c; s,d=x@t,x@n-1.8
    if 3<d<70 and -80<s<80: print(p[:5],'h' if held(p) else '-','s%.1f d%.1f'%(s,d))
