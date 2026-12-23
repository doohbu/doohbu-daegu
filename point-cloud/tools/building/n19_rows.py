"""이웃한 창 있는 판끼리 창 줄 높이 차 (오른쪽 − 왼쪽, m). 판마다 잰 쪽 사진 가운데값 → 가로 평균 밝기의 z 옆모습 상관. n19_rows.py <판 json> z0 z1 판이름 …"""
from nlib import *
A=json.load(open(sys.argv[1])); z0,z1=map(float,sys.argv[2:4]); I={a[0]:i for i,a in enumerate(A)}; Z=np.arange(z1,z0,-.02); H={}
for nm in sys.argv[4:]:
    i=I[nm]; _,s0,s1,d=A[i]; L=(s0,A[i-1][3]) if i else None; R_=(s1,A[i+1][3]) if i<len(A)-1 else None; S=np.arange(s0+.1,s1-.1,.05); C=sorted(cams(s0,s1,d),key=lambda x:abs(x[0]-(s0+s1)/2)/x[1])[:7]; G=np.array([np.where(vis(S,d,p,L,R_)[None],grab(p,P[p],plane(S,Z,d)).astype(np.float32),np.nan) for *_,p in C])
    with np.errstate(all='ignore'): v=np.nanmean(np.nanmedian(G,0),1)
    v=cv2.GaussianBlur(v[:,None],(0,0),2)[:,0]-cv2.GaussianBlur(v[:,None],(0,0),70)[:,0]; H[nm]=v
def lag(a,b):
    m=40; r=[np.corrcoef(a[m:-m],b[m+j:len(b)-m+j])[0,1] for j in range(-m,m+1)]; j=int(np.argmax(r)); return -(j-m)*.02,r[j]
q=sys.argv[4:]
for a,b in zip(q[:-1],q[1:]):
    w=[lag(H[a][k:k+500],H[b][k:k+500]) for k in range(0,len(Z)-499,250)]; al=lag(H[a],H[b]); print(a,b,'차 %+.2f 상관 %.2f'%al,'| z 구간별',['%+.2f'%x[0] for x in w])
