#!/bin/bash
# 깊이 → 판 json 의 d 를 갱신 → 다시 (세 번)
for i in 1 2 3; do ./run.sh n3_depth.py ../work/north/p$i.json ../work/north/f$i.json > ../work/north/f$i.txt || exit 1
python3 -c "
import json;A=json.load(open('../work/north/p$i.json'));D=json.load(open('../work/north/f$i.json'))
json.dump([[n,a,b,round(D[n]['d'],2) if D[n]['d'] is not None else d] for n,a,b,d in A],open('../work/north/p$((i+1)).json','w'))"; done; cat ../work/north/f3.txt
