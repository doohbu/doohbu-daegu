"""높이 불확실도만 키운다 (형상 · 자세 불변). RESULT 15-1절"""
from clib import *
J = json.load(open(B + 'walls.json')); keep = {k: json.dumps([a['corners'] for a in t['walls']]) for k, t in J['towers'].items()}
S = {'203': (.27, .38), '205': (1.14, 1.20), '208': (.52, .42)}      # 시험 보정에서 땅–난간 · 땅–탑 높이가 준 양의 최대
for k, (sp, st) in S.items():
    t = J['towers'][k]
    for a in t['walls']:
        if 'z_top_uncertainty_m' in a: b = a.setdefault('z_top_uncertainty_before_common_m', a['z_top_uncertainty_m']); a['z_top_uncertainty_m'] = round(math.hypot(b, st if a['z_top'] > t['parapet_z'] + 3 else sp), 2)
    t.setdefault('parapet_z_uncertainty_before_common_m', t.get('parapet_z_uncertainty_m')); t['parapet_z_uncertainty_m'] = max(a['z_top_uncertainty_m'] for a in t['walls'] if a['kind'] == 'panel' and not a.get('tower_front'))
    t['height_bias_note'] = f'사진 전체에 공통인 위아래 각 오차가 남아 있고 고치지 못했다 (RESULT 15-1절). 시험 보정에서는 땅–난간 높이가 최대 {sp} m, 땅–탑이 최대 {st} m 낮아졌다. 치우침은 높게 잰 쪽으로 짐작한다'
    print(k, '난간 ±%.2f' % t['parapet_z_uncertainty_m'], '탑 ±%.2f' % max(a['z_top_uncertainty_m'] for a in t['walls'] if a['z_top'] > t['parapet_z'] + 3))
assert all(json.dumps([a['corners'] for a in J['towers'][k]['walls']]) == v for k, v in keep.items())
f = open(B + 'walls.json.tmp', 'w'); json.dump(J, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno()); f.close(); os.replace(B + 'walls.json.tmp', B + 'walls.json')
