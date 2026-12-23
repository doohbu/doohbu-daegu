"""사진마다 벽에 편 그림의 층 이음 줄 (가로로 이어진 어두운 줄) 과 갈색 띠 윗선의 높이 z. 줄 간격도 낸다. 사용: lines.py <면 json> <면> <꼭대기> <자세> <x0> <x1> <사진,…>"""
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from fc import *
fj,f,T,ps,x0,x1,ot=sys.argv[1:8];x0,x1=float(x0),float(x1);F=json.load(open(fj))[f];K=Cams(ps);W=Wall(F['a'],F['b'],F['n'],0.,F['gz'],0.,float(T));W.tab=np.array(F['tab'],float);X,x,h=W.grid(.02);z=h+F['gz']
for q in ot.split(','):
    i=[k for k,p in enumerate(K.P) if p.startswith(q)][0];p=np.median(cv2.cvtColor(K.warp(i,X)[0],cv2.COLOR_BGR2GRAY).astype(np.float32)[:,(x>x0)&(x<x1)],1);b=np.array([p[max(0,j-30):j-8].mean()-p[j+8:j+30].mean() if 30<j<len(p)-30 else 0 for j in range(len(p))]);s=(z>5)&(z<14);bz=z[s][np.argmax(b[s])];v=cv2.blur(p[:,None],(1,45))[:,0]-cv2.blur(p[:,None],(1,5))[:,0];o=[]
    # 줄 간격 P · 첫 줄 자리: z 12 m 위에서 줄의 세기를 가장 크게 하는 격자
    g=(z>bz+1.5)&(z<bz+1.5+27);best=max(((np.interp(np.arange(bz+1.5+c,bz+28.5,P)*-1,-z,v).clip(-1,6).mean(),P,bz+1.5+c) for P in np.arange(2.5,2.9,.01) for c in np.arange(0,P,.04)))
    print(q,'띠 %.2f 간격 %.2f 띠 위 첫 줄 %.2f (띠에서 %.2f) 세기 %.1f'%(bz,best[1],best[2],best[2]-bz,best[0]))
