"""H2 길이를 판 json 에서 바로. y7_h2.py <json> <w0> <w1>"""
import json, sys
A = json.load(open(sys.argv[1])); lo, hi = map(float, sys.argv[2:4]); L = g = 0
for a in A:
    w = max(0, min(a['s1'], hi) - max(a['s0'], lo)); q = [x for x in a.get('groups', []) if x is not None] if a['known'] else []; L += w; g += w * (len(q) == 3 and max(q) - min(q) <= .2)
print(sys.argv[1], 'H2 길이 %.1f / %.1f = %.0f%%' % (g, hi - lo, 100 * g / (hi - lo)))
