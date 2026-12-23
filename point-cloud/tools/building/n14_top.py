"""북쪽 난간 윗선 (x6_tops 와 같은 셈, 북쪽 면). 거리 > 20 m, 옆 22 m 안. n14_top.py <판 json>"""
from nlib import *
for nm,s0,s1,d in json.load(open(sys.argv[1])):
    for who in ('멀다','가깝다'):
        s=(s0+s1)/2; hw=min(.8,(s1-s0)/2-.2); S=np.arange(s-hw,s+hw,1/30); Z=np.arange(50,40,-1/30); r=[]
        for w in ('fit','held'):
            for sp,dp,p in cams(s0,s1,d,w):
                if (dp>20)!=(who=='멀다') or abs(sp-s)>(22 if who=='멀다' else 8) or sp<-60: continue
                I=cv2.GaussianBlur(rgb((p,P[p],plane(S,Z,d))),(0,0),1).astype(float); g=I.mean(2); sky=np.median(g[:20]); lo=np.median(g[-60:]); h=[]
                for j in range(g.shape[1]):
                    f=I[:,j,0]-I[:,j,2]; b=np.flatnonzero((g[:,j]<(sky+lo)/2) ); len(b) and h.append(Z[b[0]])
                r.append((p[:4]+('h' if w=='held' else ''),round(float(np.median(h)),2) if h and sky-lo>15 else None))
        v=[x[1] for x in r if x[1] is not None]; print(nm,who,'n%d'%len(v),'중앙 %.2f 벌어짐 %.2f'%(np.median(v),np.ptp(v)) if v else '-',r)
