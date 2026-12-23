"""203동 동쪽 끝 난간 44.0 → 43.7, 층 간격 2.690 → 2.678. 앞 값을 남긴다"""
from clib import *; import trimesh; from trimesh.visual import TextureVisuals
J = json.load(open(B + 'walls.json')); o208 = json.dumps(J['towers']['208']); t = J['towers']['203']; Wd = {a['id']: a for a in t['walls']}; NEW, OLD = 43.7, 44.0; ch = []
for i, a in Wd.items():
    if i in ('203_E01',) or (a['face'] == 'S' and a['kind'] == 'panel' and not a.get('tower_front') and i >= '203_S08') or (a['kind'] == 'jog' and a['face'] == 'S' and i >= '203_SJ07'):
        assert abs(a['z_top'] - OLD) < .01, (i, a['z_top']); a['z_top'], a['z_top_prev'], a['z_top_uncertainty_m'] = NEW, OLD, .25; a['corners'][2][2] = a['corners'][3][2] = NEW; ch.append(i)
    elif a['z_top'] == OLD: a['z_top_uncertainty_m'] = .2 if a['face'] in 'SW' else .4
fz = [round(24.71 + n * 2.678, 2) for n in range(-12, 12) if t['ground_z']['S'] + 1 < 24.71 + n * 2.678 < NEW]
t.update(floor_pitch_prev_m=t['floor_pitch_m'], floor_pitch_m=2.678, floor_pitch_uncertainty_m=.02, floor_lines_z_prev=t['floor_lines_z'], floor_lines_z=fz, parapet_z_east_end=NEW, revision='2026-12-23: 동쪽 끝(S08–S12) 난간 윗선 44.0 → 43.7. 앞 값은 가운데 한 곳에서 읽은 것이었다. 층 간격 2.690 → 2.678. RESULT.md 9절'); assert json.dumps(J['towers']['208']) == o208
f = open(B + 'walls.json.tmp', 'w'); json.dump(J, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno()); f.close(); os.replace(B + 'walls.json.tmp', B + 'walls.json')
s = trimesh.load(B + '203.glb'); g = lambda q: np.array([[x, z, -y] for x, y, z in q]); a8, a7 = Wd['203_S08'], Wd['203_S07']; e = np.array(a8['corners'][1][:2]) - np.array(a8['corners'][0][:2]); e /= np.linalg.norm(e); x0 = np.array(a8['corners'][0][:2]); out = trimesh.Scene(); riser = []
for nm, m in s.geometry.items():
    v = np.array(m.vertices)
    if nm in ch: v = g(Wd[nm]['corners'])
    if nm == '203_roof':
        q = v.reshape(-1, 4, 3)
        for r in q:
            if ((np.c_[r[:, 0], -r[:, 2]].mean(0) - x0) @ e) > 0: r[:, 1] = NEW
        v = q.reshape(-1, 3); k = [r for r in q if r[0, 1] == NEW]; w = min(k, key=lambda r: (np.c_[r[:, 0], -r[:, 2]].mean(0) - x0) @ e); p = sorted(w.tolist(), key=lambda c: (np.array([c[0], -c[2]]) - x0) @ e)[:2]; p.sort(key=lambda c: -c[2]); riser = np.array([p[0], p[1], [p[1][0], OLD, p[1][2]], [p[0][0], OLD, p[0][2]]])
    out.add_geometry(trimesh.Trimesh(v, m.faces, visual=TextureVisuals(uv=m.visual.uv) if getattr(m.visual, 'uv', None) is not None else None, process=False), geom_name=nm, node_name=nm)
out.add_geometry(trimesh.Trimesh(riser, [[0, 1, 2], [0, 2, 3]], process=False), geom_name='203_roof_step', node_name='203_roof_step'); out.export(B + '203.tmp.glb'); os.replace(B + '203.tmp.glb', B + '203.glb')
c = trimesh.load(B + '203.glb'); print('고친 벽', ch); print('GLB', len(s.geometry), '→', len(c.geometry), 'UV', sum(getattr(m.visual, 'uv', None) is not None for m in c.geometry.values()), 'walls.json 과 어긋난 벽', [i for i, a in Wd.items() if np.abs(np.array(c.geometry[i].vertices) - g(a['corners'])).max() > .01]); print('계단 턱', riser.round(1).tolist(), '층 줄', len(fz), fz[0], fz[-1])
