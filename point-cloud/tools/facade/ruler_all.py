"""여러 동의 위쪽 (58–38 m) 을 작게 모아 1 m 눈금으로 본다. 사용: python -I ruler_all.py <그림> <동_벽 …>"""
import cv2, numpy as np, sys, json, os
o=[]; px=.05
for nm in sys.argv[2:]:
    t=nm.split('_')[0]; f=f'{t}/{nm}.png'
    if not os.path.exists(f): continue
    J=json.load(open(f'{t}/{nm}.json')); a=cv2.imread(f,-1); s=J['m_per_px']; T=J['top_m']; mid=a.shape[1]//2; w=min(a.shape[1],int(9/s)); x0=0 if a.shape[1]<int(20/s) else int(12/s); b=a[int((T-58)/s):int((T-38)/s),x0:x0+w]; c=b[...,:3].copy(); c[b[...,3]==0]=(255,0,255); c=cv2.resize(c,(int(w*s/px),int(20/px)),interpolation=cv2.INTER_AREA); c=cv2.copyMakeBorder(c,18,4,34,int(9/px)-c.shape[1]+4,cv2.BORDER_CONSTANT)
    for h in range(38,59): y=18+int((58-h)/px); cv2.line(c,(24 if h%5 else 12,y),(40,y),(0,255,255),1); (h%2==0) and cv2.putText(c,str(h),(1,y+4),0,.38,(0,255,255),1)
    cv2.putText(c,nm,(40,13),0,.45,(255,255,255),1); o.append(c)
while len(o)%12: o.append(np.zeros_like(o[0]))
cv2.imwrite(sys.argv[1],np.concatenate([np.concatenate(o[i:i+12],1) for i in range(0,len(o),12)],0),[1,90])
