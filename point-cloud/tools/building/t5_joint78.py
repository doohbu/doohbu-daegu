from flib import *; import trimesh; from trimesh.visual import TextureVisuals
J = json.load(open(B + 'walls.json')); T = {a['id']: a for a in J['towers']['203']['walls']}; o208 = json.dumps(J['towers']['208']); c, u, w = frame('203'); R_ = json.load(open('../picks/joints_203.json')); ch = []
us = lambda q: (float((np.array(q[:2]) - c) @ u), float((np.array(q[:2]) - c) @ w)); XY = lambda a, b: [round(float(v), 3) for v in c + u * a + w * b]
for key, (l, r) in (('S07|S08', ('203_S07', '203_S08')),):
    new = round(float(np.median(R_[key])), 2); old = us(T[l]['corners'][1])[0]; jog = [i for i, a in T.items() if a['kind'] == 'jog' and a['face'] == 'S' and abs(us(a['corners'][0])[0] - old) < .02]; assert len(jog) == 1, jog
    for i, ids in ((l, (1, 2)), (r, (0, 3)), (jog[0], (0, 1, 2, 3))):
        a = T[i]; a['joint_prev_s'] = round(old, 2); a['joint_uncertainty_m'] = .2
        for n in ids: a['corners'][n][:2] = XY(new, us(a['corners'][n])[1])
        a['width_m'] = round(float(np.hypot(*(np.array(a['corners'][1][:2]) - a['corners'][0][:2]))), 2); ch.append(i)
    print(key, '%.2f → %.2f' % (old, new), jog)
S_ = [(us(a['corners'][0])[0], us(a['corners'][1])[0], us(a['corners'][0])[1]) for a in T.values() if a['kind'] == 'panel' and a['face'] == 'S']; N_ = [(us(a['corners'][1])[0], us(a['corners'][0])[0], us(a['corners'][0])[1]) for a in T.values() if a['kind'] == 'panel' and a['face'] == 'N']; br = sorted({round(x, 2) for q in S_ + N_ for x in q[:2]}); at = lambda L, x: next(q[2] for q in L if q[0] - .02 <= x <= q[1] + .02); st = us(T['203_S08']['corners'][0])[0]; roof = [[(*XY(a, b), 43.7 if (x0 + x1) / 2 > st else 44.0) for a, b in ((x0, at(S_, m)), (x1, at(S_, m)), (x1, at(N_, m)), (x0, at(N_, m)))] for x0, x1 in zip(br[:-1], br[1:]) if x1 - x0 > .015 for m in [(x0 + x1) / 2]]
assert json.dumps(J['towers']['208']) == o208; f = open(B + 'walls.json.tmp', 'w'); json.dump(J, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno()); f.close(); os.replace(B + 'walls.json.tmp', B + 'walls.json')
g = lambda q: np.array([[x, z, -y] for x, y, z in q]); s = trimesh.load(B + '203.glb'); o = trimesh.Scene(); ar = lambda m: float(m.area)
for n, m in s.geometry.items():
    uv = getattr(m.visual, 'uv', None); v, F = m.vertices, m.faces
    if n in ch: v = g(T[n]['corners'])
    if n == '203_roof': v = np.vstack([g(q) for q in roof]); F = [[4*i + a for a in t] for i in range(len(roof)) for t in ((0, 1, 2), (0, 2, 3))]; print('지붕 넓이 %.1f → %.1f' % (ar(m), ar(trimesh.Trimesh(v, F, process=False))))
    if n == '203_roof_step': b0, b1 = at(S_, st + .05), at(N_, st + .05); v = g([(*XY(st, b0), 43.7), (*XY(st, b1), 43.7), (*XY(st, b1), 44.0), (*XY(st, b0), 44.0)]); F = [[0, 1, 2], [0, 2, 3]]
    o.add_geometry(trimesh.Trimesh(v, F, visual=TextureVisuals(uv=uv) if uv is not None else None, process=False), geom_name=n, node_name=n)
o.export(B + '203.tmp.glb'); os.replace(B + '203.tmp.glb', B + '203.glb'); k = trimesh.load(B + '203.glb'); print('조각', len(k.geometry), '다른 벽', [i for i, a in T.items() if np.abs(np.array(k.geometry[i].vertices) - g(a['corners'])).max() > .01], '고친 벽', ch)
P = sorted(S_); print('앞면 판 사이 틈', max(abs(a[1] - b[0]) for a, b in zip(P[:-1], P[1:])))
