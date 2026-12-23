"""깊이가 바뀌는 이음의 양쪽에서 가장 가까운 창 띠 (폭 0.3 m) 끼리 층마다 높이 차 (오른쪽 − 왼쪽, m, + = 오른쪽이 높다) 를 잰다. joints.py 는 이음 바로 옆 띠만 써서 기둥이 있으면 못 잰다.
사용: joints_win.py <면 json> <면> <이름> [--shot <자세> <사진 앞 글자,…>: 같은 값을 한 장의 사진을 맞추지 않고 편 것에서 잰다]"""
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from fc import *
fj,f,n=sys.argv[1:4];F=json.load(open(fj))[f];r=.02;T=json.load(open(f'{n}/{n}_{f}.json'))['top_m'];A=cv2.imread(f'{n}/{n}_{f}.png',-1);t=F['tab'];w=int(.3/r);prof=lambda g,c:cv2.GaussianBlur(np.gradient(g[:,c:c+w].mean(1))[:,None].astype(np.float32),(1,0+9),2)[:,0]
G=cv2.cvtColor(A[...,:3],cv2.COLOR_BGR2GRAY).astype(np.float32);al=A[...,3]>0
def strip(i,side):      # 창이 있는 띠: 세로 밝기의 흩어짐이 판 안 최댓값의 60 % 를 처음 넘는 곳
    x0,x1=int(t[i][0]/r)+4,int(t[i][1]/r)-4-w;c=np.arange(x0,x1,5)
    if not len(c):return None
    y=slice(int(3/r),int((T-14)/r));s=np.array([(lambda p:np.std(p-cv2.blur(p[:,None].astype(np.float32),(1,133))[:,0]))(G[y,k:k+w].mean(1)) if al[y,k:k+w].mean()>.7 else 0 for k in c]);g=np.flatnonzero(s>max(12,.6*s.max()));return None if not len(g) else int(c[g[-1] if side==0 else g[0]])
def cmp_(g,ok,a,b):
    p,q=prof(g,a),prof(g,b);d=[];H=int(.9/r);s=int(.7/r)
    for h in np.arange(3,T-2,1.33):
        y=int((T-h)/r)
        if y-H-s<0 or y+H+s>len(p) or not(ok[y-H:y+H,a:a+w].all() and ok[y-H-s:y+H+s,b:b+w].mean()>.98):continue
        v=[np.corrcoef(p[y-H:y+H],q[y-H+k:y+H+k])[0,1] for k in range(-s,s+1)];k=int(np.argmax(v))
        if v[k]>.6 and 0<k<2*s:d.append((h,-(k-s)*r))
    return d
S=[]
if '--shot' in sys.argv:
    k=sys.argv.index('--shot');K=Cams(sys.argv[k+1]);W=Wall(F['a'],F['b'],F['n'],0.,F['gz'],0.,T);W.tab=np.array(t,float);X,_,_=W.grid(r)
    for q in sys.argv[k+2].split(','): i=[j for j,p in enumerate(K.P) if p.startswith(q)][0];S.append((q,cv2.cvtColor(K.warp(i,X)[0],cv2.COLOR_BGR2GRAY).astype(np.float32),float((K.C[i,:2]-W.a)@W.u)))
for i in range(1,len(t)):
    if abs(t[i][2]-t[i-1][2])<.2:continue
    a,b=strip(i-1,0),strip(i,1);nm=f"{F['ids'][i-1][4:]} | {F['ids'][i][4:]}"
    if a is None or b is None:print(nm,'창 띠 없음');continue
    d=cmp_(G,al,a,b);z=np.array([v for _,v in d]);o=f"{nm} 띠 {a*r:.1f} · {b*r:.1f} m: 창 {len(z)} 크기 중앙 {np.median(abs(z)):.2f} 부호 중앙 {np.median(z):+.2f} 아래 · 위 절반 {np.median(z[:len(z)//2]):+.2f} · {np.median(z[len(z)//2:]):+.2f}" if len(z)>3 else f'{nm} 창 {len(z)} (모자람)'
    for q,g,x in S:
        if abs(x-t[i][0])<14: e=np.array([v for h,v in cmp_(g,np.ones_like(al),a,b) if h>9]);o+=f" | {q} {np.median(e):+.2f} ({len(e)})" if len(e)>3 else ''
    print(o)
