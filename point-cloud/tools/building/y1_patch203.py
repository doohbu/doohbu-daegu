"""203동 동쪽 난간 43.7 → 43.9, 넷째 탑 51.85 → 52.07 (각 보정값, RESULT 13-2 · 14절). 윗선 불확실도에 공통 치우침 가능성을 더한다"""
from clib import *; import trimesh; from trimesh.visual import TextureVisuals
J = json.load(open(B + 'walls.json')); old = json.loads(json.dumps(J)); t = J['towers']['203']; M = {43.7: 43.9, 51.85: 52.07}; ch = []
for a in t['walls']:
    hit = False
    for q in a['corners']:
        if q[2] in M: q[2] = M[q[2]]; hit = True
    for h in ('z_top', 'z_bottom'):
        if a[h] in M: a[h + '_before_tilt'] = a[h]; a[h] = M[a[h]]
    if hit: ch.append(a['id'])
    if a['kind'] in ('panel', 'jog', 'end', 'tower'): a['z_top_uncertainty_m'] = .4 if a['z_top'] > 50 else .3
t['parapet_z_east_end_before_tilt'], t['parapet_z_east_end'] = t['parapet_z_east_end'], 43.9; t['tower_top_z_before_tilt'] = list(t['tower_top_z']); t['tower_top_z'][3] = 52.07; t['grade'] = '통과'
t['grade_note'] = '남쪽 앞면만. 북쪽 · H1 은 미통과 (RESULT 1절). 높이 불확실도 (난간 0.3 · 탑 0.4 m) 에는 모든 사진의 윗부분이 함께 치우쳤을 가능성을 어림으로 더했다. 그 치우침은 재지 못했다'
t['revision_tilt'] = '2026-12-23: 각 보정으로 동쪽 난간 43.7 → 43.9, 넷째 탑 51.85 → 52.07. 근거: 맞춤에 안 쓴 탑 윗선의 벌어짐이 줄었다. RESULT.md 13-2절'
f = open(B + 'walls.json.tmp', 'w'); json.dump(J, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno()); f.close(); os.replace(B + 'walls.json.tmp', B + 'walls.json')
s = trimesh.load(B + '203.glb'); o = trimesh.Scene()
for n, m in s.geometry.items():
    v = np.array(m.vertices); 
    for a, b in M.items(): v[np.abs(v[:, 1] - a) < .004, 1] = b
    uv = getattr(m.visual, 'uv', None); o.add_geometry(trimesh.Trimesh(v, m.faces, visual=TextureVisuals(uv=uv) if uv is not None else None, process=False), geom_name=n, node_name=n)
o.export(B + '203.tmp.glb'); os.replace(B + '203.tmp.glb', B + '203.glb'); c = trimesh.load(B + '203.glb'); g = lambda q: np.array([[x, z, -y] for x, y, z in q])
print('바뀐 벽', ch); print('조각', len(s.geometry), len(c.geometry), '다른 벽', [a['id'] for a in t['walls'] if np.abs(np.array(c.geometry[a['id']].vertices) - g(a['corners'])).max() > .01], '남은 옛 높이', [n for n, m in c.geometry.items() if any(np.abs(np.array(m.vertices)[:, 1] - a).min() < .004 for a in M)], '208 불변', old['towers']['208'] == J['towers']['208']); print({n: sorted(set(np.array(m.vertices)[:, 1].round(2))) for n, m in c.geometry.items() if 'roof' in n})
