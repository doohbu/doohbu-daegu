"""벽 그림의 층 줄 (흰 띠 아래 끝) 을 walls.json 의 floor_lines_z 와 층마다 견준다. 사용: floors.py <동> <면 json> <그림 이름, 예: 208w>"""
import sys,json,cv2,numpy as np
T,fj,N=sys.argv[1:4];f=sys.argv[4] if len(sys.argv)>4 else 'S';t=json.load(open('../walls.json'))['towers'][T];F=json.load(open(fj))[f];J=json.load(open(f'{N}/{N}_{f}.json'));r=J['m_per_px'];top=J['top_m'];A=cv2.imread(f'{N}/{N}_{f}.png',-1);g=cv2.cvtColor(A[...,:3],cv2.COLOR_BGR2GRAY).astype(np.float32);al=A[...,3]>0;w=int(.2/r);base=np.median([q[3] for q in F['tab']]);O={}
for i,q in zip(F['ids'],F['tab']):
    if q[3]>base+3 or q[1]-q[0]<5: continue
    s=slice(int((q[0]+1)/r),int((q[1]-1)/r));m=al[:,s];p=(g[:,s]*m).sum(1)/np.maximum(m.sum(1),1);ok=m.mean(1)>.6;c=np.r_[0,np.cumsum(p)];e=np.full(len(p),-1e9);k=np.arange(w,len(p)-w);e[k]=(c[k]-c[k-w])/w-(c[k+w]-c[k])/w;d=[]
    for z in t['floor_lines_z']:
        y=(top-(z-F['gz']))/r;a,b=int(y-.9/r),int(y+.9/r)
        if a<w or b>len(p)-w or not ok[a:b].all(): d.append(np.nan);continue
        d.append((y-(a+e[a:b].argmax()))*r)
    O[i]=d
M=np.array(list(O.values()));z=np.array(t['floor_lines_z']);md=np.nanmedian(M,0);v=~np.isnan(md);c=np.polyfit(z[v],md[v],1)
for i,d in O.items(): print(i,np.round(d,2).tolist())
print('층 줄 차 (그림 − 형상, m) 중앙',np.round(md,2).tolist());print('그림의 층 간격',round(t['floor_pitch_m']*(1+c[0]),3),'형상',t['floor_pitch_m'],'· 차의 최대',round(float(np.nanmax(np.abs(md))),2))
