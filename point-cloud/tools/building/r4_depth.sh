#!/bin/bash
# 깊이 세 번 되풀이 (17절과 같음), DMAX 48 판정 · 62 참고
for D in 48 62; do export DMAX=$D; cp ../work/back2/p0.json ../work/back2/q0.json; for i in 0 1 2 3; do RG=$([ $i = 0 ] && echo 1.2 || echo .6) ./e2.sh n3_depth.py ../work/back2/q$i.json ../work/back2/d${D}_$i.json > ../work/back2/d${D}_$i.txt; python3 -c "
import json;A=json.load(open('../work/back2/q$i.json'));D=json.load(open('../work/back2/d${D}_$i.json'));json.dump([[n,a,b,round(D[n]['d'],2) if D[n]['d'] is not None and n<'N06' else d] for n,a,b,d in A],open('../work/back2/q$((i+1)).json','w'))"; done; cp ../work/back2/q4.json ../work/back2/final$D.json; echo "== $D m"; grep -E "^N0[1-5]" ../work/back2/d${D}_3.txt; done
