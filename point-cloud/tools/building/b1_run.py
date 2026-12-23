"""뒷면 재기 차례 (16절 마지막 방법). b1_run.py <동> edges|depth  설정 = work/back<동>/cfg.json {panels:[[이름,d]], edges:[s…](판 수+1), hand:{번호:{사진:s}}}"""
import json,sys,subprocess as sp,os,numpy as np
k,st=sys.argv[1:3]; W=f'../work/back{k}/'; F=f'../figs/back{k}/'; C=json.load(open(W+'cfg.json')); env=dict(os.environ,K=k,BADP=','.join(C.get('bad',[]))); A=C['panels']; E=C['edges']; N=len(A); PY=sys.executable
def run(*a,**e):
    r=sp.run([PY,"-W","ignore",*a],env=dict(env,**e),capture_output=True,text=True)
    if r.returncode: print(r.stderr[-900:]); raise SystemExit(1)
    return r.stdout
ed=lambda i:max(([A[i-1][1]] if i else [])+([A[i][1]] if i<N else [])); nm=lambda i:(A[i-1][0] if i else 'L')+'_'+(A[i][0] if i<N else 'R')
if st=='edges':
    L=[f'{nm(i)}:{E[i]}:{ed(i)}' for i in range(N+1)]; print(run('n4_edge.py',W+'e.json',F+'e.png',*L))
    for j in range(0,N+1,5): run('n7_grid.py',F+f'g{j//5}.png',*L[j:j+5])
else:
    e=json.load(open(W+'e.json')); H=C.get('hand',{}); J={}
    if 'hand_raw' in C:      # 사진 차례 (s, 거리) 로 늘어놓음
        os.environ.update(K=k); from nlib import CAM
        for a,b in C['hand_raw'].items(): q=sorted((CAM[p],p[:4],v) for h,v in b.items() for p in CAM if p.startswith(h)); H[a]=[[x[1],x[2]] for x in q]
    for i in range(N+1):
        r=e[nm(i)]; v=H.get(nm(i)); s=[x[1] for x in v] if v else r['s']; o=dict(src='확대 그림에서 읽음' if v else '자동',v=v or list(zip([p[:4] for p in r['ids']],np.round(r['s'],2))),n=len(s),s=round(float(np.median(s)),2),diff=round(float(abs(np.median(s[::2])-np.median(s[1::2]))),3)); o['verdict']='못 잼' if len(s)<6 else '통과' if o['diff']<=.25 else '미달'; J[nm(i)]=o; print('경계',nm(i),o['src'],o['n'],o['s'],o['diff'],o['verdict'])
    json.dump(J,open(f'../picks/back_joints_{k}.json','w'),ensure_ascii=False,indent=1); S=[C.get('fix',{}).get(nm(i),J[nm(i)]['s']) for i in range(N+1)]; p=[[a[0],S[i],S[i+1],a[1]] for i,a in enumerate(A)]
    for it,rg in enumerate(['1.2','.6','.6','.6']):
        json.dump(p,open(W+f'p{it}.json','w')); o=run('n3_depth.py',W+f'p{it}.json',W+f'f{it}.json',RG=rg); D=json.load(open(W+f'f{it}.json')); last=p; p=[[a,b,c,round(D[a]['d'],2) if D[a]['d'] is not None else d] for a,b,c,d in p]
        if it in(0,3): print('범위',rg); print(o)
    json.dump(p,open(W+'p4.json','w')); print(run('n13_seam.py',W+'p4.json'))
