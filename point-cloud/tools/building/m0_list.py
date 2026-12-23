"""205 · 208동 벽 목록 (면 좌표 s,d) 과 뒷면을 보는 사진 자리. m0_list.py <동>"""
from e1_ortho import *
k=sys.argv[1]; P=load_poses(f'../work/pose_{k}.npz'); J=json.load(open(B+'walls.json'))['towers'][k]
for f in 'SN':
    c,t,n=side(k,f); print('면',f)
    for a in J['walls']:
        if a['face']==f and a['kind'] in('panel','tower') or (f=='N' and a['kind']=='end'):
            q=np.array(a['corners'])[:2,:2]-c; print(' ',a['id'],a['kind'],a['status'],a.get('uncertainty_m'),'s %.2f–%.2f d %.2f–%.2f'%(*(q@t),*(q@n)),a['z_bottom'],a['z_top'])
c,t,n=side(k,'N'); r=V[k]-c; print('윤곽 s',(r@t).min().round(2),(r@t).max().round(2),'d',(r@n).min().round(2),(r@n).max().round(2)); top=max(r@n)
print('뒷면 쪽 사진 (d 는 윤곽 뒷면에서)'); print(' '.join('%s%s:%.0f/%.0f'%(p[:4],'h' if held(p) else '',(np.array(q[1:3])-c)@t,(np.array(q[1:3])-c)@n-top) for p,q in sorted(P.items(),key=lambda x:(np.array(x[1][1:3])-c)@t) if 2<(np.array(q[1:3])-c)@n-top<75))
print('서쪽 고친 자세와 겹치는 사진'); z=np.load('../facade/work/pose203nW2_conv.npz',allow_pickle=True); print({x:z[x].shape for x in z.files})
