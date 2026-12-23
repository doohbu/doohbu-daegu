"""단계별 3D (내부 전용): 한 자리 메시, 맞추기 전·뒤 벽 점, 요철, 믿을 수 있는 벽, 잰 선, 조립. 좌표 GLB = (동, 위, −북)."""
import sys; sys.path.insert(0,'/mnt/hdd/recon/site2/buildings/tools')
from flib import *; import trimesh,colorsys; from PIL import Image
O_=os.path.expanduser('~/lightlab/runs/viewer-3d/www/d/'); PM=trimesh.visual.material.PBRMaterial
g3=lambda X:np.stack([X[...,0],X[...,2],-X[...,1]],-1)
J=json.load(open('/mnt/hdd/recon/site2/buildings/walls.json'))['towers']['203']; W=J['walls']; NW_=json.load(open('/mnt/hdd/recon/site2/buildings/cand/walls_203_north.json')); NW_=NW_.get('towers',{}).get('203',NW_)['walls']; P=load_poses(WK+'pose_203_t.npz'); c,u,w=frame('203')
def mat(col,name=None): return PM(name=name or str(col),baseColorFactor=[*col,255],metallicFactor=0.,roughnessFactor=1.,doubleSided=True)
def mesh_(V_,F,col): return trimesh.Trimesh(g3(np.asarray(V_,float)),F,process=False,visual=trimesh.visual.TextureVisuals(material=mat(col)))
def out(name,items):
    S=trimesh.Scene(); [S.add_geometry(m,geom_name=n,node_name=n) for n,m in items]; S.export(O_+name); print(name,os.path.getsize(O_+name)/1e6)
def save(name,X,C):
    lo,hi=X.min(0),X.max(0); s=(hi-lo)/65535; open(O_+name+'.bin','wb').write(np.round((X-lo)/s).astype('<u2').tobytes()+C.astype('u1').tobytes()); json.dump(dict(n=len(X),lo=lo.tolist(),s=s.tolist()),open(O_+name+'.json','w')); print(name,len(X),os.path.getsize(O_+name+'.bin')/1e6)
def pano():
    ids=[p for p in P if p.startswith('uQ93')]; p=ids[0]; v,f=mesh(p); q=P[p]; A={}
    for i,n in enumerate(('front','right','back','left')): h=math.radians(90*i); A[n]=np.array([[math.cos(h),-math.sin(h),0],[0,0,-1],[math.sin(h),math.cos(h),0]])
    A['top']=np.array([[1,0,0],[0,1,0],[0,0,1.]]); A['bottom']=np.array([[1,0,0],[0,-1,0],[0,0,-1.]])
    r=np.linalg.norm(v[f],axis=2).max(1); e=np.linalg.norm(v[f]-np.roll(v[f],1,1),axis=2).max(1); f=f[(r<75)&(e<6)]; m=v[f].mean(1); N=list(A); k=np.stack([m@A[n][2] for n in N]).argmax(0); I=[]
    for i,n in enumerate(N):
        t=v[f[k==i]].reshape(-1,3); 
        if not len(t): continue
        d=t@A[n].T; uv=np.c_[.5+.5*d[:,0]/d[:,2],.5-.5*d[:,1]/d[:,2]].clip(0,1); im=Image.open(R+f'panos/{p}/{n}.jpg').convert('RGB').resize((1024,1024),Image.LANCZOS); b=io.BytesIO(); im.save(b,'JPEG',quality=82); b.seek(0); im=Image.open(b); im.load()
        I.append((n,trimesh.Trimesh(g3(world(t,q)),np.arange(len(t)).reshape(-1,3),process=False,visual=trimesh.visual.TextureVisuals(uv=uv,material=PM(name=n,baseColorTexture=im,metallicFactor=0.,roughnessFactor=1.,doubleSided=True)))))
    out('pano.glb',I)
def align():
    T=KS.index('203'); rng=np.random.default_rng(0); sp=rng.normal(size=(150,3)); sp=.45*sp/np.linalg.norm(sp,axis=1)[:,None]; st={}
    for name,Q in (('before',{p:pose0(p) for p in P}),('after',P)):
        X,C=[],[]; mv={p:np.hypot(*(np.array(P[p][1:3])-pose0(p)[1:3])) for p in P if (np.load(WK+'cache/'+p+'.npz')['t']==T).sum()>2500}; top=sorted(mv,key=mv.get)[-12:]; print('12곳 이동',[round(float(mv[p]),2) for p in top])
        for i,p in enumerate(sorted(P)):
            z=np.load(WK+'cache/'+p+'.npz'); m=(z['t']==T)&(z['X'][:,2]<46)&(p in top); x=z['X'][m].astype(float); x=x[np.random.default_rng(1).permutation(len(x))[:16000]]; col=np.array(colorsys.hls_to_rgb((top.index(p) if p in top else 0)/12,.45,.7))*255
            X+= [world(x,Q[p]),sp+np.array(Q[p][1:4])]; C+=[np.tile(col,(len(x),1)),np.tile(col if p in top else [150,152,146],(len(sp),1))]
        X,C=np.vstack(X),np.vstack(C); save('wall_'+name,X,C); s=(X[:,:2]-c)@u; d=(X[:,:2]-c)@w; k=(abs(s)<35)&(X[:,2]>12)&(X[:,2]<30)&(d<0); st[name]=[round(float(np.median(d[k])),2),round(float(np.median(abs(d[k]-np.median(d[k])))),3),round(float(np.percentile(d[k],90)-np.percentile(d[k],10)),2)]
    print('앞면 벽 점 두께 [자리, MAD, 10–90 %]',st)
def quad(w_): return np.array(w_['corners'],float)
F2=[[0,1,2],[0,2,3]]
def ramp(t): a=np.array([[60,90,165],[215,215,205],[205,85,45]],float); t=np.clip(t,0,1)*2; i=min(int(t),1); return (a[i]+(a[i+1]-a[i])*(t-i)).round().astype(int).tolist()
def relief():
    S=[a for a in W if a['face']=='S' and a['kind'] in('panel','jog')]; D=[a for a in S if a['kind']=='panel']; ww=lambda q:(q[:,:2]-c)@w; base=ww(quad(next(a for a in D if a['id'].endswith('S03')))).mean(); print({a['id']:round(float(base-ww(quad(a)).mean()),2) for a in D})
    for k,n in ((1,'relief1'),(5,'relief5')):
        I=[]
        for a in S:
            q=quad(a); d=ww(q)-base; r=-d.mean() if a['kind']=='panel' else None; q[:,:2]+=np.outer(d*(k-1),w); I.append((a['id'],mesh_(q,F2,ramp(.5+r/1.9) if r is not None else [150,150,146])))
        out(n+'.glb',I)
def status():
    C={'measured':[92,150,110],'uncertain':[222,150,60],'unknown':[170,170,166]}; I=[(a['id'],mesh_(quad(a),F2,C[a['status']])) for a in NW_]; out('status.glb',I+roofs())
def roofs(): S=trimesh.load(B+'cand/203_north.glb'); return [(n,trimesh.Trimesh(m.vertices,m.faces,process=False,visual=trimesh.visual.TextureVisuals(material=mat([185,186,180])))) for n,m in S.geometry.items() if 'roof' in n]
def lines():
    I=[(a['id'],mesh_(quad(a),F2,[205,206,200])) for a in W]+roofs(); i=0
    def bar(p,q,t,col):
        nonlocal i; p,q=np.array(p,float),np.array(q,float); m=trimesh.creation.cylinder(t,segment=[g3(p),g3(q)],sections=6); m.visual=trimesh.visual.TextureVisuals(material=mat(col)); I.append((f'line{i}',m)); i+=1
    par,tow,gr,fl,co=[215,60,45],[35,95,190],[120,80,45],[60,150,125],[235,150,30]
    for a in W:
        if a['kind']=='tower' or a['face']!='S': continue
        q=quad(a); n=np.append(np.array(a['normal'][:2])*.06,0); q=q+n
        if a['kind']=='panel':
            T_=a['z_top']>48; bar(q[3],q[2],.3,tow if T_ else par); bar(q[0],q[1],.3,gr)
            for z in J['floor_lines_z']: p0,p1=q[0].copy(),q[1].copy(); p0[2]=p1[2]=z; bar(p0,p1,.1,fl)
            for k in (0,1): bar(q[k],q[3-k],.16,co)
    out('lines.glb',I)
import io
def plain():
    for k in ('203','205','208'):
        S=trimesh.load(B+'cand/'+('203_north' if k=='203' else k+'_back')+'.glb'); out(f'plain{k}.glb',[(n,trimesh.Trimesh(m.vertices,m.faces,process=False,visual=trimesh.visual.TextureVisuals(material=mat([203,204,198])))) for n,m in S.geometry.items()]); print(k,len(S.geometry))
def fig():
    im=Image.open(B+'figs/relief_203.png').convert('RGB'); im.crop((0,22,im.width,im.height//2-14)).save(O_+'../img/sweep.webp',quality=85); im=Image.open(B+'figs/tower_tops.png').convert('RGB'); im.save(O_+'../img/tops.webp',quality=85); print(im.size)
globals()[sys.argv[1]]()
