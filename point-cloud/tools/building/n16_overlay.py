"""후보의 북쪽 선을 사진 위에. 초록 통과 · 주황 그 밖. n16_overlay.py <출력> <walls.json> id머리:az범위 …"""
from nlib import *; from v1_front import color
D=json.load(open(sys.argv[2]))['towers'][K]['walls']; T=[]
for arg in sys.argv[3:]:
    h,s_=arg.split(':'); p=next(q for q in P if q.startswith(h)); q=P[p]; sc=560; hw=1.25; tgt=float(s_); v=c+t*tgt+n*1.7-np.array(q[1:3]); az=math.atan2(*v); fw=np.array([math.sin(az),math.cos(az),0]); rt=np.array([math.cos(az),-math.sin(az),0]); near=CAM[p][1]<16; pit=math.radians(48 if near else 22); f2=fw*math.cos(pit)+np.array([0,0,math.sin(pit)]); up=-fw*math.sin(pit)+np.array([0,0,math.cos(pit)]); x=np.arange(-hw,hw,1/sc); y=np.arange(.75,-.75,-1/sc); X,Y=np.meshgrid(x,y); Wd=(X[...,None]*rt+f2+Y[...,None]*up).reshape(-1,3); I=color(p,Wd@RW(q).T).reshape(X.shape+(3,)).clip(0,255).astype('uint8')[:,:,::-1].copy(); C0=np.array(q[1:4])
    for a in D:
        if a['kind'] not in('panel','end','jog') or (a['face']!='N' and a['kind']!='end'): continue
        k=np.array(a['corners']); m=k.mean(0)-C0
        if np.dot(a['normal'][:2],m[:2])>0: continue
        for i in range(4):
            e=k[i]+(k[(i+1)%4]-k[i])*np.linspace(0,1,60)[:,None]-C0; z=e@f2; ok=z>.5; L=np.stack([(e@rt/np.maximum(z,.5)+hw)*sc,(.75-e@up/np.maximum(z,.5))*sc],1); L=L[ok]
            if a['kind']=='jog': continue
            if len(L)>1: cv2.polylines(I,[np.round(np.clip(L,-9000,9000)*8).astype(np.int32)],False,(0,220,0) if a.get('verdict','통과' if a['status']=='measured' else '')=='통과' else (0,140,255),1,cv2.LINE_AA,3)
    cv2.putText(I,f'{p[:5]} {"held" if held(p) else "fit"} s{CAM[p][0]:.0f} d{CAM[p][1]:.0f}',(8,22),0,.6,(255,0,255),2); T.append(I)
T+=[T[0]*0]*(len(T)%2); cv2.imwrite(sys.argv[1],np.vstack([np.hstack(T[i:i+2]) for i in range(0,len(T),2)]))
