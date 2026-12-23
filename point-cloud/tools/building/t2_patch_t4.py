"""203동 넷째 탑 옆 · 뒷면 바닥 44.0 → 43.7 (동쪽 끝 지붕에 맞춤)"""
from clib import *; import trimesh; from trimesh.visual import TextureVisuals
J = json.load(open(B + 'walls.json')); old = json.loads(json.dumps(J)); T = {a['id']: a for a in J['towers']['203']['walls']}; ID = ['203_T4E', '203_T4N', '203_T4W']
for i in ID: a = T[i]; assert a['z_bottom'] == 44.0; a['z_bottom_prev'], a['z_bottom'] = 44.0, 43.7; a['corners'][0][2] = a['corners'][1][2] = 43.7
f = open(B + 'walls.json.tmp', 'w'); json.dump(J, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno()); f.close(); os.replace(B + 'walls.json.tmp', B + 'walls.json')
g = lambda q: np.array([[x, z, -y] for x, y, z in q]); s = trimesh.load(B + '203.glb'); o = trimesh.Scene()
for n, m in s.geometry.items(): uv = getattr(m.visual, 'uv', None); o.add_geometry(trimesh.Trimesh(g(T[n]['corners']) if n in ID else m.vertices, m.faces, visual=TextureVisuals(uv=uv) if uv is not None else None, process=False), geom_name=n, node_name=n)
o.export(B + '203.tmp.glb'); os.replace(B + '203.tmp.glb', B + '203.glb')
c = trimesh.load(B + '203.glb'); print('조각', len(s.geometry), len(c.geometry), 'walls.json 과 다른 벽', [i for i, a in T.items() if np.abs(np.array(c.geometry[i].vertices) - g(a['corners'])).max() > .01], '바뀐 벽', [a['id'] for k in J['towers'] for a, b in zip(J['towers'][k]['walls'], old['towers'][k]['walls']) if a != b])
# 탑 바닥 ↔ 그 자리 지붕 높이
r = np.array(c.geometry['203_roof'].vertices).reshape(-1, 4, 3); from matplotlib.path import Path
for i, a in T.items():
    if a['kind'] != 'tower': continue
    p0, p1 = np.array(a['corners'][0]), np.array(a['corners'][1]); h = [float(q[0, 1]) for t in (.05, .5, .95) for q in r if Path(np.c_[q[:, 0], -q[:, 2]]).contains_point((p0 + (p1 - p0) * t)[:2], radius=.02) or Path(np.c_[q[:, 0], -q[:, 2]]).contains_point((p0 + (p1 - p0) * t)[:2], radius=-.02)]; print(i, '바닥', a['z_bottom'], '지붕', sorted({round(x, 2) for x in h}))
