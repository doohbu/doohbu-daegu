"""보고서용 3D 자료 줄이기 (내부 전용). 점: 헤더 없는 uint16 xyz(3) + uint8 rgb(3), 축척은 json 에."""
import numpy as np,json,os,sys
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
H=os.path.expanduser('~/lightlab/runs/'); O=H+'viewer-3d/www/d/'; R=H+'streetview-recon/work/'
rng=np.random.default_rng(0)
def save(name,P,C,n):
    if len(P)>n: k=rng.choice(len(P),n,replace=False);P,C=P[k],C[k]
    lo,hi=P.min(0),P.max(0);s=(hi-lo)/65535
    open(O+name+'.bin','wb').write(np.round((P-lo)/s).astype('<u2').tobytes()+C.astype('u1').tobytes())
    json.dump(dict(n=len(P),lo=lo.tolist(),s=s.tolist()),open(O+name+'.json','w'));print(name,len(P),lo,hi,os.path.getsize(O+name+'.bin')/1e6)
def vox(P,C,v,m=1):
    q=np.floor((P-P.min(0))/v).astype(np.int64);d=q.max(0)+1;key=(q[:,0]*d[1]+q[:,1])*d[2]+q[:,2]
    _,i,c=np.unique(key,return_index=True,return_counts=True);i=i[c>=m];return P[i],C[i]
w=sys.argv[1]
if w=='mvs':
    z=np.load(R+'viewer/mvs_all.npz');P,C=z['P'],z['C'];k=(P[:,0]>-300)&(P[:,0]<235)&(P[:,1]>-275)&(P[:,1]<230)&(P[:,2]>-25)&(P[:,2]<62);P,C=P[k],C[k]
    save('mvs',*vox(P,C,.45,3),700000)
if w=='sxe':
    z=np.load(R+'viewer/da3_face_SXE_full.npz');c=z['cam'];P,C=z['P'],z['C'];k=np.linalg.norm(P-c,axis=1)<32;save('spot1',*vox(P[k],C[k],.05),600000)
if w=='g19':
    z=np.load(R+'spot_lab/hyb19/register/fused_G.npz')
    for f in z.files:print(f,z[f].shape,z[f].dtype)
    ks=z.files;P=z['P'];C=z['C'];c=np.median(P,0);k=(np.abs(P-c)<[45,55,25]).all(1);save('spot19',*vox(P[k],C[k],.08,2),800000)
if w=='ground':
    h=np.load('/mnt/hdd/recon/site2/plate_mesh/heights.npz');G=h['G'];ins=h['inside'];print(np.isnan(G).mean(),np.nanpercentile(G[ins],[0,5,50,95,100]))
    im=Image.open('/mnt/hdd/recon/site2/quality/b3/ground_blend.png');a=np.asarray(im.reduce(2).convert('RGBA'));print(a.shape,G.shape)
    t=a.copy();e=t[...,3]<128;t[e,:3]=(168,172,166);t[...,3]=np.where(ins,255,0);Image.fromarray(t).save(O+'ground.webp',quality=82,method=4)
    s=20;g=np.nan_to_num(G,nan=float(np.nanmedian(G)));ny,nx=g.shape;yy=np.arange(0,ny+1,s).clip(0,ny-1);xx=np.append(np.arange(0,nx,s),nx-1)
    if yy[-1]!=ny-1: yy=np.append(yy,ny-1)
    from scipy.ndimage import gaussian_filter
    q=gaussian_filter(g,5)[np.ix_(yy,xx)];json.dump(dict(x=[round(-132+x*.1+.05,2) for x in xx.tolist()],y=[round(115-y*.1-.05,2) for y in yy.tolist()],h=np.round(q,2).ravel().tolist(),w=nx*.1,l=ny*.1,x0=-132,y1=115),open(O+'ground.json','w'));print(os.path.getsize(O+'ground.webp')/1e6,q.min(),q.max())
