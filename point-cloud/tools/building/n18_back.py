"""205 · 208동 뒷면 후보: 뒷면 판 · 옆면 · 끝벽 · 지붕 (205는 S10 오른쪽 끝도) 만 바꿔 cand/ 에 쓴다. K=<동> n18_back.py"""
from nlib import *; import trimesh; from trimesh.visual import TextureVisuals
k=K; WB=os.environ.get('WB',f'../work/back{k}/'); OUT=os.environ.get('OUTN',f'{k}_back'); W0=json.load(open(B+'walls.json')); J=json.loads(json.dumps(W0)); tw=J['towers'][k]; A=json.load(open(WB+'final.json')); D=json.load(open(WB+'f3.json')); H=json.load(open(WB+'h3.json')); E=json.load(open(WB+'joints.json' if 'WB' in os.environ else f'../picks/back_joints_{k}.json')); UC=json.loads(os.environ.get('UC','{}')); ek=list(E); old={a['id']:a for a in tw['walls']}; XY=lambda s,d:[round(float(v),3) for v in c+t*s+n*d]
seam=dict([('N07',.19),('N11',.15),('N15',.10)]) if k=='205' else {}; CLOSE=('N01','N02','N03','N04','N05') if k=='208' else (); q0=old[f'{k}_N01']; zb,zt=q0['corners'][0][2],q0['corners'][2][2]; ref=float(np.median([a[3] for a in A])); new=[]; tab=[]
def wall(i,kind,p0,p1,**e):
    a,b=XY(*p0),XY(*p1); v=np.array(b)-a; L=float(np.hypot(*v)); return dict(id=f'{k}_{i}',kind=kind,face='N',corners=[[*a,zb],[*b,zb],[*b,zt],[*a,zt]],normal=[round(float(v[1]/L),4),round(float(-v[0]/L),4),0.],width_m=round(L,2),z_bottom=q0['z_bottom'],z_top=q0['z_top'],**({'z_top_uncertainty_m':q0['z_top_uncertainty_m']} if 'z_top_uncertainty_m' in q0 else {}),**e)
for i,(nm,s0,s1,d) in enumerate(A):
    r=D[nm]; g=[x if x is not None and q>.2 else None for x,q in zip(r['groups'],r.get('gcorr',[0]*3))]; v=[x for x in g if x is not None]; sp=max(v)-min(v) if len(v)==3 else None; vd='못 잼' if sp is None or r['n']<6 else '통과' if sp<=.2 else '미달'; ve=[E[ek[i]]['verdict'],E[ek[i+1]]['verdict']]; ve='못 잼' if '못 잼' in ve else '미달' if '미달' in ve else '통과'; h=H[nm]['med']; vh='못 잼' if h is None else '통과' if h<=.2 else '미달'; al=[vd,ve,vh]; V_='통과' if al==['통과']*3 else ' · '.join(x for x in('못 잼','미달') if x in al); cl=nm in CLOSE
    new.append(wall(nm,'panel',(s0,d),(s1,d),status='measured' if V_=='통과' else 'unknown' if cl else 'uncertain',uncertainty_m=UC.get(nm,1.5) if cl else .2 if nm in seam else round(max(.1,(sp if sp is not None else .4)/2),2),source='재지 못해 닫은 판. 경계는 서로 '+('0.7–2 m' if UC else '1.5–2.5 m')+' 어긋난 사진들의 중앙값, 깊이는 오른쪽 절반의 같은 종류 벽 값' if cl else '세로 홈 벽: 깊이는 가로 이음매의 높이 시차 (참고 방법)' if nm in seam else '판 전체 깊이 훑기 (가림 뺌), 세 무리',relief_m=round(d-ref,2),verdict=V_,depth_verdict=vd,joint_verdict=ve,heldout_verdict=vh,depth_groups=[None if x is None else round(x,2) for x in g],depth_photos=r['n'],heldout_median_m=None if h is None else round(h,2),heldout_median_minus_photo_shift_m=None if H[nm]['med_rel'] is None else round(H[nm]['med_rel'],2)))
    tab.append('| %s | %.2f…%.2f | %.2f%s | %s | %s | %s | %s | %s |'%(nm,s0,s1,d,' (이음매)' if nm in seam else ' (닫음)' if cl and nm!='N02' else '','못 잼' if vd=='못 잼' else '%.3f'%sp,ve,'—' if h is None else '%.2f (%d장)'%(h,len(H[nm]['photos'])),'—' if H[nm]['med_rel'] is None else '%.2f'%H[nm]['med_rel'],V_))
for i in range(1,len(A)): a,b=A[i-1],A[i]; new.append(wall('NJ%02d'%i,'jog',(a[2],a[3]),(a[2],b[3]),status='unknown' if a[0] in CLOSE else 'uncertain',uncertainty_m=UC.get(a[0],1.5) if a[0] in CLOSE else .2,source='두 판 사이의 옆면',joint_verdict=E[ek[i]]['verdict']))
new=[a for a in new if a['width_m']>.005]; walls=[]; T_=lambda q,i,p:(q['corners'][i].__setitem__(slice(0,2),p)); done=False; chg=[]
sS=lambda q:(float((np.array(q[:2])-c)@-t),float((np.array(q[:2])-c)@n))   # 앞면 가로 (u), 뒷면 깊이
def resize(a): v=np.array(a['corners'][1][:2])-a['corners'][0][:2]; L=float(np.hypot(*v)); a['width_m']=round(L,2); a['normal']=[round(float(v[1]/L),4),round(float(-v[0]/L),4),0.]
for a in tw['walls']:
    if a['face']=='N' and a['kind'] in('panel','jog'):
        if not done: walls+=new; done=True
        continue
    if k=='205' and a['id']=='205_S10':
        a['corners_prev']=json.loads(json.dumps(a['corners'])); w_=sS(a['corners'][1])[1]
        for i in (1,2): T_(a,i,[round(float(v),3) for v in c-t*16.40+n*w_])
        resize(a); a['end_note']='오른쪽 끝 16.63 → 16.40 m (RESULT 14-4절)'; chg.append(a['id'])
    if a['kind']=='end':
        a['corners_prev']=json.loads(json.dumps(a['corners'])); east=a['id'].endswith('E01'); nb=XY(A[0][1],A[0][3]) if east else XY(A[-1][2],A[-1][3])
        for i in ((1,2) if east else (0,3)): T_(a,i,nb)
        if k=='205' and east:
            w_=sS(a['corners'][0])[1]
            for i in (0,3): T_(a,i,[round(float(v),3) for v in c-t*16.40+n*w_])
        resize(a); a['back_joint_verdict']=E[ek[0] if east else ek[-1]]['verdict']; a['status']='uncertain'; chg.append(a['id'])
    walls.append(a)
tw['walls']=walls; tw['back_revision']='후보 2026-12-23: 뒷면 경계 · 깊이 · 끝벽 다시 잼. RESULT.md '+('18절' if UC else '17절')
S_=sorted((sS(a['corners'][0])[0],sS(a['corners'][1])[0],sS(a['corners'][0])[1]) for a in walls if a['kind']=='panel' and a['face']=='S'); N_=sorted((-b,-a,d) for _,a,b,d in A); at=lambda L,x:next(q[2] for q in L if q[0]-.03<=x<=q[1]+.03); UV=lambda a,b:XY(-a,b); lo=max(S_[0][0],N_[0][0]); hi=min(S_[-1][1],N_[-1][1]); br=sorted({round(min(max(x,lo),hi),3) for q in S_+N_ for x in q[:2]}); F_=[]
for x0,x1 in zip(br[:-1],br[1:]):
    if x1-x0>.003: m=(x0+x1)/2; F_.append([UV(x0,at(S_,m)),UV(x1,at(S_,m)),UV(x1,at(N_,m)),UV(x0,at(N_,m))])
for e,sg in((0,1),(-1,-1)):
    us,un=(S_[0][0],N_[0][0]) if e==0 else (S_[-1][1],N_[-1][1]); ws,wn=S_[e][2],N_[e][2]; m=lo if e==0 else hi
    if abs(us-un)>.003: tri=[UV(us,ws),UV(m,wn if abs(us-m)<1e-6 else ws),UV(un,wn)]; F_.append(tri)
g=lambda q:np.array([[x,z,-y] for x,y,z in q]); vs,fs=[],[]
for q in F_:
    p=np.array(q); ar=sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p))); q=q if ar>0 else q[::-1]; b=len(vs); vs+=[(*x,zt) for x in q]; fs+=[[b,b+i,b+i+1] for i in range(1,len(q)-1)]
s=trimesh.load(B+f'{k}.glb'); o=trimesh.Scene(); T={a['id']:a for a in walls}; add=lambda nm,v,F,uv=None:o.add_geometry(trimesh.Trimesh(v,F,visual=TextureVisuals(uv=uv) if uv is not None else None,process=False),geom_name=nm,node_name=nm)
for a in walls: add(a['id'],g(a['corners']),[[0,1,2],[0,2,3]],[[0,0],[1,0],[1,1],[0,1]])
for nm,m in s.geometry.items():
    if nm in old: continue
    if nm==f'{k}_roof': M=trimesh.Trimesh(g(vs),fs,process=False); print('지붕 넓이 %.1f → %.1f'%(m.area,M.area),'위를 보는 면',bool((M.face_normals[:,1]>.99).all())); add(nm,g(vs),fs)
    else: add(nm,np.array(m.vertices),m.faces)
out=f'../cand/walls_{OUT}.json'; f=open(out+'.tmp','w'); json.dump(J,f,ensure_ascii=False,indent=1); f.close(); os.replace(out+'.tmp',out); o.export(f'../cand/{OUT}.tmp.glb'); os.replace(f'../cand/{OUT}.tmp.glb',f'../cand/{OUT}.glb')
G=trimesh.load(f'../cand/{OUT}.glb'); keep=[i for i,a in old.items() if (a['face']=='S' or a['kind']=='tower') and i not in chg]; print(k,'앞면 · 탑 그대로',all(T[i]==old[i] for i in keep),len(keep),'바꾼 앞면 · 끝벽',chg,'| 다른 동 그대로',all(J['towers'][q]==W0['towers'][q] for q in W0['towers'] if q!=k),'| 층 줄 · 윗선 그대로',all(tw[x]==W0['towers'][k][x] for x in('floor_lines_z','parapet_z','tower_top_z')))
print('GLB 조각',len(G.geometry),'벽',len(walls),'다른 벽',[i for i,a in T.items() if np.abs(np.array(G.geometry[i].vertices)-g(a['corners'])).max()>.01],'이름 겹침',len(T)!=len(walls))
P_=sorted(((np.array(a['corners'][0][:2]),np.array(a['corners'][1][:2])) for a in walls if a['kind'] in('panel','jog','end')),key=lambda x:0*x[0][0]); ends=np.array([q for p in P_ for q in p]); un=[tuple(q.round(2)) for q in ends if (np.linalg.norm(ends-q,axis=1)<.02).sum()%2]; print('안 닫힌 모서리',un)
for i in ('E01','W01'): a=T[f'{k}_{i}']; print(i,'끝 (앞 · 뒤) u',[round(sS(a['corners'][j])[0],2) for j in((0,1) if i=='E01' else (1,0))])
print('\n'.join(tab)); open(WB+'table.md','w').write('\n'.join(tab))
