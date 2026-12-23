import numpy as np,sys
z=np.load(f'../work/rl_{sys.argv[1]}_S.npz')
for g in ('0','1','2','fit'): print(g,'파노라마 수(가로 위치마다) 중앙',np.median(z['n'+g]),'| 3장 이상인 길이 %.0f%%'%(100*(z['n'+g]>=3).mean()),'최고 상관 중앙',np.round(np.nanmedian(np.nanmax(np.nan_to_num(z['Q'+g],nan=-1),0)),2),'깊이 중앙',np.round(np.median(z['d'+g][z['q'+g]>.2]) if (z['q'+g]>.2).any() else np.nan,2))
