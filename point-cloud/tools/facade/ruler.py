"""벽마다 위쪽 8 m 에 높이 눈금을 붙인다 (난간 높이 읽기). 사용: python -I ruler.py <동> <번호,…> <그림>"""
import cv2, numpy as np, sys, json
o=[]
for j in sys.argv[2].split(','):
    T=json.load(open(f'{sys.argv[1]}/{sys.argv[1]}_{j}.json')); a=cv2.imread(f'{sys.argv[1]}/{sys.argv[1]}_{j}.png',-1); b=a[:int(9/.025),:560,:3].copy(); b[a[:b.shape[0],:560,3]==0]=(255,0,255); b=cv2.copyMakeBorder(b,0,0,0,560-b.shape[1]+8,cv2.BORDER_CONSTANT)
    for h in np.arange(T['top_m']//1, T['top_m']-9, -.5): y=int((T['top_m']-h)/.025); cv2.line(b,(0,y),(14 if h%1 else 40,y),(0,0,255),1); (h%1==0) and cv2.putText(b,f'{j}:{h:.0f}',(44,y+5),0,.5,(0,0,255),1)
    o.append(b)
while len(o)%4: o.append(np.zeros_like(o[0]))
cv2.imwrite(sys.argv[3],np.concatenate([np.concatenate(o[i:i+4],1) for i in range(0,len(o),4)],0),[1,90])
