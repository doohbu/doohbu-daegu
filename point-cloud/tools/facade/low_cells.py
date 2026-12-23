"""아래층 (땅 위 12 m 아래) 표본 120칸 (씨앗 3). 사용: low_cells.py <이름> <out.jpg>"""
import sys,json,cv2,numpy as np
N,O=sys.argv[1:3];f=sys.argv[3] if len(sys.argv)>3 else 'S';A=cv2.imread(f'{N}/{N}_{f}.png',-1);r=.02;T=json.load(open(f'{N}/{N}_{f}.json'))['top_m'];al=cv2.resize((A[...,3]>0).astype(np.float32),(int(A.shape[1]*r/.25),int(T/.25)),interpolation=cv2.INTER_AREA)>=.5;h=T-(np.arange(al.shape[0])+.5)*.25;y,x=np.nonzero(al&((h<12)&(h>0))[:,None]);p=np.random.default_rng(3).choice(len(y),120,replace=False);A[A[...,3]==0]=(255,0,255,255);P=cv2.copyMakeBorder(A[...,:3],70,70,70,70,cv2.BORDER_CONSTANT,value=(90,90,90));o=np.zeros((10*174,12*174,3),np.uint8)
for q,i in enumerate(p):
    cy,cx=int((y[i]+.5)*12.5)+70,int((x[i]+.5)*12.5)+70;c=cv2.resize(P[cy-60:cy+60,cx-60:cx+60],(170,170),interpolation=cv2.INTER_CUBIC);cv2.rectangle(c,(77,77),(93,93),(0,0,255),1);cv2.putText(c,str(q),(3,13),0,.45,(0,0,255),1);o[q//12*174:q//12*174+170,q%12*174:q%12*174+170]=c
cv2.imwrite(O,o,[1,92])
