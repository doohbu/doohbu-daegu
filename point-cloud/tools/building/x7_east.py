from e1_ortho import *
T = json.load(open(B + 'walls.json'))['towers']['203']; c, t, n = side('203', 'S'); o = []
for a in T['walls']:
    if a['face'] == 'S' and a['kind'] == 'panel': q = np.array([x[:2] for x in a['corners'][:2]]) - c; z = [x[2] for x in a['corners']]; o.append((a.get('id'), round(float(np.mean(q @ t)), 1), round(float(np.mean(q @ n)), 2), round(max(z), 2)))
print(' '.join(f'{i}:{s}:{d}:{z}' for i, s, d, z in o))
