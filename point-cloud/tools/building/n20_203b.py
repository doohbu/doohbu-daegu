"""203동 후보 2: cand/203_north 에서 W01 아래 끝 (서쪽 땅 −2.21 → −2.46) 과 N16|N17 (35.48 → 35.45) 만 바꿈"""
from nlib import *; import trimesh; from trimesh.visual import TextureVisuals
J=json.load(open('../cand/walls_203_north.json')); J0=json.loads(json.dumps(J)); tw=J['towers']['203']; T={a['id']:a for a in tw['walls']}; T0={a['id']:a for a in J0['towers']['203']['walls']}; G=trimesh.load('../cand/203_north.glb')
XY=lambda s,d:[round(float(v),3) for v in c+t*s+n*d]; dn=lambda a:float((np.array(a['corners'][0][:2])-c)@n); S1=35.45; zw=-2.46
for i,ids in (('203_N16',(1,2)),('203_N17',(0,3)),('203_NJ16',(0,1,2,3))):
    a=T[i]; a['joint_prev_s']=35.48
    for j in ids: d=float((np.array(a['corners'][j][:2])-c)@n); a['corners'][j][:2]=XY(S1,d)
    L=np.array(a['corners'][1][:2])-a['corners'][0][:2]; a['width_m']=round(float(np.hypot(*L)),2)
    if 'joint_verdict' in a: a['joint_verdict']='통과'; a['joint_note']='자세가 틀린 w3ws 를 빼고 여섯 장: 홀짝 차 0.19 m (넣으면 0.29)'
a=T['203_W01']; a['z_bottom_prev']=a['z_bottom']; a['z_bottom']=zw
for j in (0,1): a['corners'][j][2]=zw
tw['ground_z']['W_prev']=tw['ground_z']['W']; tw['ground_z']['W']=zw; tw['ground_note']='서쪽 땅은 자세가 틀린 서쪽 사진 네 장을 빼고 다시 셈한 값. RESULT.md 17-2 · 18절'; tw['north_revision_2']='후보 2 (2026-12-23): N16|N17 35.48 → 35.45, W01 아래 끝 −2.21 → −2.46'
x0=N0=None; g=lambda q:np.array([[x,z,-y] for x,y,z in q]); o=trimesh.Scene(); old=np.array(XY(35.48,0)[:2])
for nm,m in G.geometry.items():
    uv=getattr(m.visual,'uv',None); v=np.array(m.vertices)
    if nm in T: v=g(T[nm]['corners'])
    elif nm=='203_roof':
        s=(np.c_[v[:,0],-v[:,2]]-c)@t; k=np.abs(s-35.48)<.012; dd=(np.c_[v[:,0],-v[:,2]]-c)@n; print('지붕에서 옮긴 꼭짓점',int(k.sum())); w=c+t*S1+n*dd[k][:,None]; v[k,0]=w[:,0]; v[k,2]=-w[:,1]
    o.add_geometry(trimesh.Trimesh(v,m.faces,visual=TextureVisuals(uv=uv) if uv is not None else None,process=False),geom_name=nm,node_name=nm)
f=open('../cand/walls_203_north2.json.tmp','w'); json.dump(J,f,ensure_ascii=False,indent=1); f.close(); os.replace('../cand/walls_203_north2.json.tmp','../cand/walls_203_north2.json'); o.export('../cand/203_north2.tmp.glb'); os.replace('../cand/203_north2.tmp.glb','../cand/203_north2.glb')
K2=trimesh.load('../cand/203_north2.glb'); print('바뀐 벽',[(i,round(float(np.abs(np.array(T[i]['corners'])-T0[i]['corners']).max()),3)) for i in T if T[i]['corners']!=T0[i]['corners']],'GLB 와 다른 벽',[i for i,a in T.items() if np.abs(np.array(K2.geometry[i].vertices)-g(a['corners'])).max()>.01],'지붕 넓이 %.2f → %.2f'%(G.geometry['203_roof'].area,K2.geometry['203_roof'].area),'폭 N16 %.2f→%.2f N17 %.2f→%.2f'%(T0['203_N16']['width_m'],T['203_N16']['width_m'],T0['203_N17']['width_m'],T['203_N17']['width_m']))
