"""이슈 1번 요구 시험 (대구역 1km 자료, 실제 마우스 클릭).

python tests/test_requirements.py            지금 코드
SIM_SITE=<다른 site 폴더> python …           다른 판을 같은 잣대로 잰다
"""
import argparse
import json
import math
import random
import sys

from harness import (PROTO, Report, app, click, clickable, delta_e, direct_hit, installed, length_inside, look, ring,
                     set_input, status, strip_world, tube_pixel, walls_of)

DATA = json.loads((PROTO / 'site/data/daegu-1km.json').read_text(encoding='utf-8'))['buildings']
R = Report()
GAP = .18                                                     # 기본 외벽 돌출


def at(w, f, y):
    a, c = w[0], w[1]
    return [a[0] + (c[0] - a[0]) * f, y, -(a[1] + (c[1] - a[1]) * f)]


def has(pg, sel):
    return pg.locator(sel).count() > 0


def reset(pg):
    pg.keyboard.press('Escape')
    if pg.locator('#btnClear').is_visible():                   # 단 조명이 없으면 보이지 않는다
        pg.click('#btnClear')
    pg.click('[data-tool=line]')


def color(pg, mode, hex_):
    """색 단추가 있으면 단추로, 없으면 (고치기 전) 색 칸에 근사 색을 넣는다."""
    if has(pg, f'[data-color="{mode}"]'):
        pg.click(f'[data-color="{mode}"]')
        if mode == 'rgb':
            set_input(pg, '#color', hex_)
    else:
        set_input(pg, '#color', hex_)


def penetrating_pairs():
    """같은 평면의 두 벽 가운데를 이은 선이 자기 건물을 뚫는 짝."""
    out = []
    for b in DATA:
        W = [w for w in walls_of(b) if w[4] >= 2]
        for i, (a1, c1, t1, n1, _) in enumerate(W):
            m1 = [(a1[k] + c1[k]) / 2 for k in (0, 1)]
            for a2, c2, _, n2, _ in W[:i]:
                m2 = [(a2[k] + c2[k]) / 2 for k in (0, 1)]
                d = [m2[0] - m1[0], m2[1] - m1[1]]
                if n1[0] * n2[0] + n1[1] * n2[1] < .94 or abs(d[0] * n1[0] + d[1] * n1[1]) > .4:
                    continue
                s = d[0] * t1[0] + d[1] * t1[1]
                e = [m1[0] + t1[0] * s, m1[1] + t1[1] * s]
                h = b['height'] * .7
                p = [[q[0] + n1[0] * GAP, h, -(q[1] + n1[1] * GAP)] for q in (m1, e)]
                if length_inside([b], *p) > .5:
                    out.append((b, m1, m2, n1, h))
    return out


def penetration(pg):
    real = direct = 0
    leaks, silent = [], 0
    cases = []
    for b, m1, m2, n, h in penetrating_pairs():
        cases.append(('돌출부', b, [m1[0], h, -m1[1]], [m2[0], h, -m2[1]], n))
    for b in DATA:                                             # 겹친 다른 건물 속으로 들어가는 벽
        for a, c, t, n, L in walls_of(b):
            if L < 5:
                continue
            h = b['height'] / 2
            q = [at((a, c), f, h) for f in (.02, .98)]
            s = [[p[0] + n[0] * GAP, h, p[2] - n[1] * GAP] for p in q]
            if length_inside(DATA, *s, step=.05) > .5:
                cases.append(('겹친 건물', b, q[0], q[1], n))
    kinds = {k: sum(c[0] == k for c in cases) for k in ('돌출부', '겹친 건물')}
    for kind, b, q1, q2, n in cases:
        k = len(installed(pg))
        seen = False
        if kind == '돌출부':
            mx, mz, D = (q1[0] + q2[0]) / 2, (q1[2] + q2[2]) / 2, max(math.dist(q1, q2) * 1.6, 25)
            for up in (.55, 1.3):
                for side in (0, .5, -.5):
                    look(pg, [mx + n[0] * D - n[1] * D * side, b['height'] * up + 4, mz - n[1] * D - n[0] * D * side], [mx, q1[1], mz])
                    if clickable(pg, (q1, q2)):
                        seen = True
                        break
                if seen:
                    break
        if seen:
            click(pg, q1)
            click(pg, q2)
            real += 1
        else:
            direct_hit(pg, b['id'], q1, q2, [n[0], 0, -n[1]])
            direct += 1
        now = installed(pg)
        if len(now) > k:
            leaks.append((kind, b['id'], round(length_inside(DATA, *strip_world(now[-1])), 2)))
        elif '뚫' not in status(pg):
            silent += 1
        pg.keyboard.press('Escape')
    bad = [x for x in leaks if x[2] > .05]
    R.add('A1 뚫는 배치 거절', not bad and not silent,
          f'{len(cases)}건 {kinds} (마우스 {real} · 직접 {direct}) 가운데 뚫고 설치 {len(bad)}건 {bad[:3]}, 까닭을 안 보인 거절 {silent}건')
    reset(pg)


def normal_walls(pg, shot=None):
    W = [(b, w) for b in DATA for w in walls_of(b) if w[4] > 15]
    random.Random(3).shuffle(W)
    used, ok, worst, fails = 0, 0, 0, []
    for b, w in W:
        if used >= 20:
            break
        a, c, t, n, L = w
        h, D = b['height'], max(w[4], b['height']) * 1.5 + 10
        clean = [[p[0] + n[0] * GAP, p[1], p[2] - n[1] * GAP] for p in (at(w, .14, h * .5), at(w, .86, h * .5))]
        if length_inside(DATA, *clean, step=.05) > 0:
            continue
        mx, my = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
        look(pg, [mx + n[0] * D + 8, h * .6 + 6, -(my + n[1] * D) + 5], [mx, h / 2, -my])
        Q = [at(w, .15, h * .5), at(w, .85, h * .62), at(w, .5, h * .1), at(w, .52, h * .9)]
        if not clickable(pg, Q):
            continue
        used += 1
        for q1, q2 in ((Q[0], Q[1]), (Q[2], Q[3])):
            dx, dy = math.dist((q1[0], q1[2]), (q2[0], q2[2])), abs(q2[1] - q1[1])
            k = len(installed(pg))
            click(pg, q1)
            click(pg, q2)
            now = installed(pg)
            if len(now) == k:
                fails.append((b['id'], status(pg)[:60]))
                pg.keyboard.press('Escape')
                continue
            err = abs(now[-1]['length'] - max(dx, dy))
            worst = max(worst, err)
            ok += err <= .01
    if shot:
        pg.wait_for_timeout(200)
        pg.screenshot(path=shot)
    R.add('A2 정상 벽 40개', ok == 40, f'{ok}/40, 가장 큰 길이 오차 {worst:.4f} m, 거절 {fails[:2]}')
    reset(pg)


def roofs(pg):
    rows = []
    for b in DATA:
        p = ring(b['points'])
        i = max(range(len(p)), key=lambda i: math.dist(p[i], p[(i + 1) % len(p)]))
        a, c = p[i], p[(i + 1) % len(p)]
        L, h = math.dist(a, c), b['height']
        ang = abs(math.degrees(math.atan2(c[1] - a[1], c[0] - a[0]))) % 90
        if L < 20 or min(ang, 90 - ang) < 15:
            continue
        cx, cy = sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)
        f = lambda u, g: [(a[0] + (c[0] - a[0]) * u) * (1 - g) + cx * g, h, -((a[1] + (c[1] - a[1]) * u) * (1 - g) + cy * g)]
        q1, q2 = f(.1, .15), f(.9, .15)
        look(pg, [cx - 10, h + L * 1.8, -cy + L * .5], [cx, h, -cy])
        if not clickable(pg, (q1, q2)):
            continue
        k = len(installed(pg))
        click(pg, q1)
        click(pg, q2)
        now = installed(pg)
        if len(now) == k:
            pg.keyboard.press('Escape')
            continue
        s, e = now[-1]['points'][:2]
        d = abs(math.degrees(math.atan2(-(e[2] - s[2]), e[0] - s[0]) - math.atan2(c[1] - a[1], c[0] - a[0]))) % 180
        rows.append((b['id'], round(min(d, 180 - d), 2)))
        if len(rows) == 6:
            break
    R.add('A3 지붕 정렬', len(rows) == 6 and max(r[1] for r in rows) <= 1, f'변과 각도 차 {[r[1] for r in rows]}°')
    reset(pg)


def wall_for_colour(pg):
    for b in DATA:
        for w in walls_of(b):
            a, c, t, n, L = w
            h, mx, my = b['height'], (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
            if L <= 15:
                continue
            look(pg, [mx + n[0] * 16, h / 2, -(my + n[1] * 16)], [mx, h / 2, -my])
            f = 4 / L
            q = [at(w, .5 - f, h / 2), at(w, .5 + f, h / 2)]
            if clickable(pg, q):
                return b, w, q
    raise RuntimeError('색을 잴 벽이 없다')


def colours(pg, shot=None):
    b, w, q = wall_for_colour(pg)
    default = pg.evaluate("()=>document.querySelector('[data-color].active')?.dataset.color||document.getElementById('color').value")
    n, px = w[3], {}
    mid = at(w, .5 - 2 / w[4], b['height'] / 2)
    mid = [mid[0] + n[0] * GAP, mid[1], mid[2] - n[1] * GAP]
    modes = []
    for mode, hex_ in (('3000K', '#ffb46b'), ('6500K', '#fff9fd'), ('rgb', '#00ff00')):
        color(pg, mode, hex_)
        click(pg, q[0])
        click(pg, q[1])
        px[mode] = tube_pixel(pg, mid, (lambda c: c[1] - c[0] - c[2]) if mode == 'rgb' else sum)
        modes.append(installed(pg)[-1].get('colorMode'))
        if shot:
            pg.screenshot(path=shot.replace('.png', f'-{mode}.png'))
        pg.click('#btnUndo')
    d = delta_e(px['3000K'], px['6500K'])
    R.add('A4 색 구분', d >= 15, f'3000K {px["3000K"]} · 6500K {px["6500K"]} → ΔE {d:.1f}, 초록 {px["rgb"]}')
    R.add('색 세 가지 · 기본 전구색', default == '3000K' and modes == ['3000K', '6500K', 'rgb'], f'기본 {default}, 저장되는 방식 {modes}')
    color(pg, '3000K', '#ffb46b')
    reset(pg)


def flood(pg, shot=None):
    for b in sorted(DATA, key=lambda b: -b['height']):
        for w in walls_of(b):
            a, c, t, n, L = w
            h, D = b['height'], max(L, b['height']) * 1.5 + 10
            mx, my = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
            look(pg, [mx + n[0] * D + 8, h * .6 + 6, -(my + n[1] * D) + 5], [mx, h / 2, -my])
            q = at(w, .5, h * .3)
            if L > 10 and clickable(pg, [q, at(w, .3, h * .8)]):
                break
        else:
            continue
        break
    pg.click('[data-tool=flood]')
    click(pg, q)
    now = installed(pg)
    R.add('A5 투광기 한 번 클릭', len(now) == 1 and now[0]['type'] == 'flood', f'한 번 누른 뒤 {len(now)}대 — {status(pg)[:60]}')
    if not now:
        pg.keyboard.press('Escape')
        R.add('투광기 각도 고치기', False, '한 번 클릭으로 설치되지 않아 잴 수 없음')
        reset(pg)
        return
    pg.click('#installList .entry >> nth=0')
    before = pg.evaluate("()=>__t.inst()[0].visual.group.children.find(o=>o.geometry?.type==='ConeGeometry').quaternion.toArray()")
    for s, v in (('#selElevation', 60), ('#selAngle', 30), ('#selPan', 45)):
        set_input(pg, s, v)
    e = installed(pg)[0]
    after = pg.evaluate("()=>__t.inst()[0].visual.group.children.find(o=>o.geometry?.type==='ConeGeometry').quaternion.toArray()")
    R.add('투광기 각도 고치기', (e['elevation'], e['angle'], e['pan']) == (60, 30, 45) and math.dist(before, after) > .05,
          f"상향각 {e['elevation']} · 조사각 {e['angle']} · 좌우 {e['pan']}, 빛 원뿔도 돌아감")
    if shot:
        pg.wait_for_timeout(200)
        pg.screenshot(path=shot)
    reset(pg)


def editing(pg, shot=None):
    b, w, q = wall_for_colour(pg)
    click(pg, q[0])
    click(pg, q[1])
    c0 = installed(pg)[0]['color']
    color(pg, 'rgb', '#ff0000')
    c1 = installed(pg)[0]['color']
    R.add('설치 직후 색 바꾸기', c0 == c1, f'앞 조명 색 {c0} → {c1} (바뀌면 안 됨)')
    up = [[p[0], p[1] + 1.5, p[2]] for p in q]
    click(pg, up[0])
    click(pg, up[1])
    pg.click('#installList .entry >> nth=0')
    pg.click('[data-sel-color="6500K"]')
    E = installed(pg)
    sep = E[0].get('colorMode') == '6500K' and E[1]['color'] == '#ff0000' and pg.locator('[data-color].active').get_attribute('data-color') == 'rgb'
    R.add('다음 설치 · 선택한 조명 가르기', sep, f"선택 {E[0].get('colorMode')}, 다른 조명 {E[1]['color']}, 다음 설정 그대로 rgb")
    p0 = E[0]['points']
    set_input(pg, '#selLength', '5')
    L = installed(pg)[0]['length']
    v = float(pg.input_value('#selV'))
    set_input(pg, '#selV', f'{v + 1:.2f}')
    set_input(pg, '#selU', f"{float(pg.input_value('#selU')) + .5:.2f}")
    p1 = installed(pg)[0]['points']
    dy, dh = p1[0][1] - p0[0][1], math.dist((p1[0][0], p1[0][2]), (p0[0][0], p0[0][2]))
    R.add('목록에서 위치 · 길이 고치기', abs(L - 5) < .005 and abs(dy - 1) < .011 and abs(dh - .5) < .011,
          f'길이 {L:.3f} m, 위로 {dy:.3f} m, 옆으로 {dh:.3f} m')
    set_input(pg, '#selLength', '500')
    kept = installed(pg)[0]['length']
    R.add('벽을 벗어나는 고침 거절', abs(kept - 5) < .005, f'500 m 를 넣은 뒤 길이 {kept:.2f} m — {status(pg)[:50]}')
    if shot:
        pg.screenshot(path=shot)
    reset(pg)


def totals(pg):
    b, w, q = wall_for_colour(pg)
    want = {'line': 0, 'indirect': 0}
    y = 0
    for tool, k in (('line', 2), ('indirect', 1), ('flood', 1)):
        pg.click(f'[data-tool={tool}]')
        for _ in range(k):
            y += .6
            for p in [q[0], q[1], q[1]][:{'line': 2, 'indirect': 3, 'flood': 1}[tool]]:
                click(pg, [p[0], p[1] - 1.2 + y, p[2]])
            if tool in want:
                want[tool] += installed(pg)[-1]['length']
    text = pg.inner_text('.metrics').replace('\n', ' ')
    ok = all(s in text for s in ('2개', '1개', '1대', f"{want['line']:.2f} m", f"{want['indirect']:.2f} m"))
    R.add('종류별 개수 · 길이 합계', ok, text)
    reset(pg)


def banner(pg):
    text = pg.inner_text('#datasetBanner')
    R.add('배너 높이 표기', '일부 추정' not in text and '모두 추정' in text, text)
    b, w, q = wall_for_colour(pg)
    click(pg, q[0])
    pg.keyboard.press('Escape')
    info = pg.inner_text('#buildingInfo')
    R.add('건물 높이의 출처', f"{b['height']:.1f}" in info and '추정' in info, info.replace('\n', ' '))


def old_json(pg):
    old = json.loads((PROTO / 'tests/fixtures/plan-v2.json').read_text(encoding='utf-8'))['entries']
    pg.set_input_files('#fileImport', str(PROTO / 'tests/fixtures/plan-v2.json'))
    pg.wait_for_timeout(300)
    now = installed(pg)
    d = max((math.dist(p, r) for a, c in zip(old, now) for p, r in zip(a['points'][:1 if a['type'] == 'flood' else 3], c['points'])), default=9)
    # 투광기: 예전에는 둘째 점이 방향이었다. 빛의 방향이 그대로여야 한다.
    f, src = old[2], [old[2]['points'][0][i] + old[2]['normal'][i] * .34 for i in range(3)]
    want = math.degrees(math.atan2(f['points'][1][0] - src[0], -(f['points'][1][2] - src[2])))
    axis = pg.evaluate("""()=>{const m=__t.inst()[2]?.visual.group.children.find(o=>o.geometry?.type==='ConeGeometry');
      if(!m)return null;const v=new __t.THREE.Vector3(0,-1,0).applyQuaternion(m.quaternion);return [v.x,v.y,v.z];}""")
    got = math.degrees(math.atan2(axis[0], -axis[2])) if axis else 999
    turn = abs((got - want + 180) % 360 - 180)
    ok = len(now) == 3 and d <= .001 and turn < .2 and [e['color'] for e in now] == [e['color'] for e in old]
    R.add('A6 version 2 불러오기', ok, f'{len(now)}/3개, 좌표 차 {d * 1000:.2f} mm, 투광 방향 차 {turn:.2f}°, 색 그대로')


PARTS = {                                                     # 서로 기대지 않는 묶음. run_all.py 가 동시에 돌린다
    '뚫림': [('A1 뚫는 배치 거절', lambda pg, s: penetration(pg))],
    '벽': [('A2 정상 벽 40개', lambda pg, s: normal_walls(pg, s('02-벽-설치'))), ('A3 지붕 정렬', lambda pg, s: roofs(pg))],
    '화면': [('A4 색 구분', lambda pg, s: colours(pg, s('03-색'))), ('A5 투광기 한 번 클릭', lambda pg, s: flood(pg, s('04-투광기'))),
             ('설치 뒤 고치기', lambda pg, s: editing(pg, s('05-고치기'))), ('종류별 개수 · 길이 합계', lambda pg, s: totals(pg)),
             ('배너 · 높이 출처', lambda pg, s: banner(pg)), ('A6 version 2 불러오기', lambda pg, s: old_json(pg))],
}


def main(part=None, shots=None):
    s = (lambda n: f'{shots}/{n}.png') if shots else (lambda n: None)
    with app() as (pg, log):
        pg.wait_for_timeout(300)
        if shots:
            pg.screenshot(path=s('01-처음'))
        pg.set_default_timeout(20000)
        for key, fn in [x for k, v in PARTS.items() if part in (None, k) for x in v]:
            with R.guard(key):
                fn(pg, s)
            if key != 'A6 version 2 불러오기':
                with R.guard('정리'):
                    reset(pg)
        bad = [c for c in log['console'] if c[0] == 'error']
        R.add('A7 콘솔 오류 · 외부 요청 0', not log['errors'] and not bad and not log['blocked'],
              f"오류 {log['errors'][:2]}, 콘솔 오류 {bad[:2]}, 막은 요청 {log['blocked'][:2]}")
    return R.finish()


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--part', choices=list(PARTS))
    a.add_argument('--shots', help='화면 그림을 넣을 폴더')
    o = a.parse_args()
    sys.exit(main(o.part, o.shots))
