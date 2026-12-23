"""면 json 에서 이어진 판 몇 개만 떼어 새 면 json 을 만든다 (자리의 원점을 옮긴다). 사용: subface.py <면 json> <면> <id,…> <out json> [손 목록 in] [손 목록 out]"""
import json,sys,numpy as np
i_,f,ids,o=sys.argv[1:5];F=json.load(open(i_))[f];ids=ids.split(',');k=[i for i,q in enumerate(F['ids']) if q in ids];x0,x1=F['tab'][k[0]][0],F['tab'][k[-1]][1];a,b=np.array(F['a']),np.array(F['b']);u=(b-a)/np.linalg.norm(b-a);G={**F,'a':(a+u*x0).tolist(),'b':(a+u*x1).tolist(),'tab':[[F['tab'][i][0]-x0,F['tab'][i][1]-x0]+F['tab'][i][2:] for i in k]}
for q in('ids','status','zb','zt'):G[q]=[F[q][i] for i in k]
json.dump({f:G},open(o,'w'));print(o,'원점',round(x0,2),'길이',round(x1-x0,2),'꼭대기',round(max(t[3] for t in G['tab']),2))
if len(sys.argv)>6: json.dump([[p-x0,q-x0,c,d] for p,q,c,d in json.load(open(sys.argv[5])) if q>x0 and p<x1],open(sys.argv[6],'w'))
