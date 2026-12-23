"""깊이가 0.2 m 넘게 바뀌는 이음마다 양쪽 창 줄의 높이 차를 잰다 (이음에서 0–0.3 · 0.3–0.6 · 0.6–0.9 m 떨어진 0.3 m 띠, 1.34 m 마다 1.4 m 창). 사용: joints.py <면 json> <이름> [면 S]"""
import cv2,json,sys,numpy as np
F=json.load(open(sys.argv[1]))[f:=(sys.argv+['S'])[3] if len(sys.argv)>3 else 'S'];n=sys.argv[2];r=.02;T=json.load(open(f'{n}/{n}_{f}.json'))['top_m'];A=cv2.imread(f'{n}/{n}_{f}.png',-1);g=cv2.cvtColor(A[...,:3],cv2.COLOR_BGR2GRAY).astype(np.float32);t=F['tab']
for i in range(1,len(t)):
    if abs(t[i][2]-t[i-1][2])<.2:continue
    o=[];x=t[i][0]
    for off in(.3,.6,.9):
        X=int(x/r);w=int(.3/r);q=int((off-.3)/r)+2;d=[];s=int(.4/r);H=int(.7/r)
        for h in np.arange(10,min(t[i][3],t[i-1][3])-2,1.34):
            y=int((T-h)/r)
            if X-q-w<0 or X+q+w>A.shape[1] or (A[y-H-s:y+H+s,X-q-w:X+q+w,3]==0).any():continue
            a=g[y-H:y+H,X-q-w:X-q].mean(1)
            if a.std()<6:continue
            v=[np.corrcoef(a,g[y-H+k:y+H+k,X+q:X+q+w].mean(1))[0,1] for k in range(-s,s+1)]
            if max(v)>.8:d.append((np.argmax(v)-s)*r)
        o.append((len(d),round(float(np.median(np.abs(d))),2) if d else None))
    print(F['ids'][i-1][-3:],'|',F['ids'][i][-3:],'깊이 %.2f → %.2f'%(t[i-1][2],t[i][2]),'(창 수, 높이 차 중앙 m)',o)
