"""건물 자료 형식 시험. 인자 없이 돌리면 저장소의 가상 예제로, --site-dir 를 주면 그 폴더의 자료로 잰다.

기준: 모든 동이 뜬다 · 보이는 모델과 벽 면의 위치 차 중앙 0.3 m 이하 · 동마다 벽 2면씩 설치해 성공 98 % 이상, 길이 오차 0.05 m 이하 ·
저장 → 불러오기 뒤 좌표 차 1 mm 이하 · 예전 자료도 그대로 열림.
"""
import argparse
import json
import math
import statistics
import sys
import tempfile
from pathlib import Path

from harness import PROTO, Report, app, click, clickable, installed, length_inside, look, picture, status, strip_world

R = Report()


def on(w, f, y):
    return [w['a'][0] + (w['b'][0] - w['a'][0]) * f, y, w['a'][1] + (w['b'][1] - w['a'][1]) * f]


def models(pg, site):
    want = {b['id'] for b in site['buildings']}
    got = set(pg.evaluate('()=>__t.records().map(r=>r.id)'))
    meshes = [b for b in site['buildings'] if b.get('mesh')]
    shown = pg.evaluate("""()=>{const o={};__t.scene.traverse(g=>{if(g.userData.buildingId!==undefined){let n=0;
      g.traverse(m=>{if(m.isMesh)n+=(m.geometry.index||m.geometry.attributes.position).count/3;});
      const b=new __t.THREE.Box3().setFromObject(g);o[g.userData.buildingId]=[n,b.min.y,b.max.y];}});return o;}""")
    R.add('B1 모든 동이 뜸', want == got and all(shown.get(b['id'], [0])[0] > 0 for b in meshes),
          f"{len(got)}/{len(want)}동, 모델 {len(shown)}/{len(meshes)}개, 삼각형 {sum(v[0] for v in shown.values()):,.0f}개 — {pg.inner_text('#datasetBanner')}")
    if meshes:
        # 벽 면마다 고르게 뽑은 점에서 바깥 6 m 부터 안쪽으로 광선을 쏘아, 화면에 보이는 모델에 처음 닿는 자리와 벽 면의 거리를 잰다
        per = pg.evaluate("""([ids,n])=>{const T=__t.THREE,rc=new T.Raycaster(),out=[];let s=7;const rnd=()=>(s=(s*16807)%2147483647)/2147483647;
          const G={};__t.scene.traverse(g=>{if(g.userData.buildingId!==undefined)G[g.userData.buildingId]=g;});
          for(const r of __t.records()){if(!G[r.id])continue;const W=r.walls.filter(w=>w.length>=2),A=W.reduce((a,w)=>a+w.length,0);
            for(const w of W)for(let k=Math.max(2,Math.round(n*w.length/A));k--;){
              const f=.05+.9*rnd(),y=w.y0+(w.y1-w.y0)*(.04+.9*rnd()),N=new T.Vector3(w.normal[0],0,w.normal[1]);
              const p=new T.Vector3(w.a[0]+(w.b[0]-w.a[0])*f,y,w.a[1]+(w.b[1]-w.a[1])*f);
              rc.set(p.clone().addScaledVector(N,1.5),N.clone().negate());rc.far=12;
              const h=rc.intersectObject(G[r.id],true)[0];out.push([r.id,h?h.distance-1.5:null]);}}
          return out;}""", [[b['id'] for b in meshes], 60])
        d = [abs(v) for _, v in per if v is not None]
        by = {}
        for i, v in per:
            by.setdefault(i, []).append(abs(v) if v is not None else 12)
        worst = max(by, key=lambda i: statistics.median(by[i]))
        q = statistics.quantiles(d, n=10)
        R.add('B2 모델과 벽 면의 위치 차', statistics.median(d) <= .3 and len(d) > .95 * len(per),
              f'광선 {len(per)}개 (빗나감 {len(per) - len(d)}), 중앙 {statistics.median(d):.3f} m, 90 % {q[8]:.3f} m, 가장 나쁜 동 {worst} 중앙 {statistics.median(by[worst]):.3f} m')
        tops = {b['id']: shown[b['id']][1] - b['base_y'] for b in meshes}
        R.add('모델 바닥이 자료의 바닥과 맞음', all(-3 < v < .05 for v in tops.values()), f'모델 밑 − 바닥 높이 {min(tops.values()):.2f}…{max(tops.values()):.2f} m (밑동은 땅에 묻힘)')


def cautions(pg, site):
    want = {b['id']: b['caution'] for b in site['buildings'] if b.get('caution')}
    shown = {}
    for b in site['buildings']:
        pg.evaluate("""id=>{const V=__t.THREE.Vector3,r=__t.records().find(r=>r.id===id),w=r.walls[0];
          __t.select({point:new V(w.a[0],w.y0+1,w.a[1]),normal:new V(w.normal[0],0,w.normal[1]),buildingId:id,isBuilding:true,isSky:false});__t.clear();}""", b['id'])
        if pg.locator('#buildingCaution').is_visible():
            shown[b['id']] = pg.inner_text('#buildingCaution')
    R.add('실제와 다른 곳 알림', shown.keys() == want.keys() and all(want[i] in shown[i] for i in want), f'{len(shown)}/{len(want)}동 {list(shown)}')


def installs(pg, site, count):
    rec = {r['id']: r for r in pg.evaluate('()=>__t.records()')}
    solid = list(rec.values())
    n = ok = 0
    worst, why, mouse, deep = 0, [], 0, 0
    pg.click('[data-tool=line]')
    for b in rec.values():
        done = 0
        for w in sorted(b['walls'], key=lambda w: -w['length']):
            if done == count:
                break
            h = w['y1'] - w['y0']
            vertical = done % 2 == 1
            q = [on(w, .5, w['y0'] + h * .25), on(w, .5, w['y0'] + h * .85)] if vertical else [on(w, .12, w['y0'] + h * .6), on(w, .88, w['y0'] + h * .6)]
            want = math.dist(*q)
            # 카메라: 벽 앞. 옆 동에 가리면 가까이 · 비스듬히 · 위에서 본다
            c, nx, nz, seen = on(w, .5, w['y0'] + h * .55), w['normal'][0], w['normal'][1], False
            for D in (max(w['length'], h) * 1.4 + 8, max(w['length'], h) * .95 + 4):
                for side in (0, .5, -.5, 1, -1):
                    for up in (.1, .5, 1):
                        look(pg, [c[0] + nx * D - nz * D * side, c[1] + D * up, c[2] + nz * D + nx * D * side], c)
                        if clickable(pg, q):
                            seen = True
                            break
                    if seen:
                        break
                if seen:
                    break
            if not seen:
                continue                                       # 이 벽은 어디서도 안 보인다 → 같은 동의 다음 긴 벽
            done += 1
            n += 1
            mouse += 1
            k = len(installed(pg))
            click(pg, q[0])
            click(pg, q[1])
            now = installed(pg)
            if len(now) != k + 1:
                why.append((w['id'], status(pg)[:90]))
                pg.keyboard.press('Escape')
                continue
            e = now[-1]
            err = abs(e['length'] - want)
            worst = max(worst, err)
            deep = max(deep, length_inside([{'points': r['points'], 'height': r['height'], 'base_y': r['base_y']} for r in solid], *strip_world(e), step=.02))
            ok += err <= .05 and e['buildingId'] == b['id']
    total = count * len(rec)
    R.add('B3 동마다 벽 2면 설치', n == total and ok >= .98 * total and deep <= .05,
          f'{ok}/{total} 성공 (마우스 {mouse}), 가장 큰 길이 오차 {worst:.4f} m, 건물 안 길이 최대 {deep:.3f} m, 실패 {why[:3]}')
    # 투광기 · 지붕 조명도 하나씩 넣어 저장한다
    pg.click('[data-tool=flood]')
    click(pg, q[0])
    before = installed(pg)
    with pg.expect_download() as d:
        pg.click('#btnExport')
    plan = json.loads(Path(d.value.path()).read_text(encoding='utf-8'))
    tmp = Path(tempfile.mkdtemp())
    (tmp / 'plan.json').write_text(json.dumps(plan), encoding='utf-8')
    pg.click('#btnClear')
    pg.set_input_files('#fileImport', str(tmp / 'plan.json'))
    pg.wait_for_timeout(400)
    after = installed(pg)
    gap = max((math.dist(p, r) for a, c in zip(before, after) for p, r in zip(a['points'], c['points'])), default=9)
    linked = all(e['anchors'] and all(x['wall_id'] for x in e['anchors']) for e in plan['entries'])
    R.add('B4 저장 → 불러오기', len(after) == len(before) and gap <= .001 and linked and plan['version'] == 3,
          f'{len(after)}/{len(before)}개, 좌표 차 {gap * 1000:.3f} mm, 모두 (건물, 벽, 벽 위 좌표) 를 가짐 — {status(pg)}')
    # 저장한 세계 좌표를 일부러 어긋나게 하고, 벽 위 좌표만으로 다시 붙는지 본다
    for e in plan['entries']:
        e['points'] = [[p[0] + 3, p[1] + 2, p[2] - 4] for p in e['points']]
    (tmp / 'moved.json').write_text(json.dumps(plan), encoding='utf-8')
    pg.set_input_files('#fileImport', str(tmp / 'moved.json'))
    pg.wait_for_timeout(400)
    again = installed(pg)
    gap = max((math.dist(p, r) for a, c in zip(before, again) for p, r in zip(a['points'], c['points'])), default=9)
    R.add('벽 위 좌표로 다시 붙기', len(again) == len(before) and gap <= .001, f'5 m 넘게 어긋난 파일 → 좌표 차 {gap * 1000:.3f} mm')
    return tmp / 'plan.json'


def pictures(pg, site, shot):
    """그림만 남긴다 (판정 없음). 전체 밤 · 낮, 가장 높은 벽 둘에 조명을 단 가까운 모습."""
    took = [picture(pg, shot('11-전체-밤'))]
    pg.click('#btnDay')
    took.append(picture(pg, shot('12-전체-낮')))
    pg.click('#btnNight')
    b = max(pg.evaluate('()=>__t.records()'), key=lambda r: max(w['length'] for w in r['walls']) * (r['mesh'] is not None))
    w = max(b['walls'], key=lambda w: w['length'])
    h, n, L = w['y1'] - w['y0'], w['normal'], w['length']
    c = on(w, .5, w['y0'] + h * .5)
    D = max(L, h) * 1.15 + 6
    look(pg, [c[0] + n[0] * D - n[1] * D * .45, c[1] + D * .25, c[2] + n[1] * D + n[0] * D * .45], c)
    for tool, tone, pts in (('line', '3000K', [(.02, .96), (.98, .96)]), ('line', '6500K', [(.03, .1), (.03, .9)]), ('line', 'rgb', [(.97, .1), (.97, .9)]),
                            ('indirect', '3000K', [(.1, .12), (.9, .12), (.5, .4)]), ('flood', '3000K', [(.5, .5)])):
        pg.click(f'[data-tool={tool}]')
        pg.click(f'[data-color="{tone}"]')
        for f, v in pts:
            click(pg, on(w, f, w['y0'] + h * v))
    pg.click('#installList .entry >> nth=0')
    took.append(picture(pg, shot('13-설치')))
    print(f"그림 3장, 한 장 그리는 데 {', '.join(f'{t:.1f}' for t in took)} 초 (CPU), 설치 {len(installed(pg))}개 — {status(pg)}")


def height_swap(folder, plan, mounts_for):
    """높이만 바꾼 자료에서 같은 저장 파일을 열면, 벽의 같은 비율 자리에 다시 붙어야 한다."""
    site = json.loads((folder / 'site.json').read_text(encoding='utf-8'))
    k = .93
    for b in site['buildings']:
        b.pop('mesh', None)
        for f in ('height', 'roof_height'):
            if f in b:
                b[f] = round(b[f] * k, 4)
        for w in b.get('walls', []):
            w['y1'] = round(w['y0'] + (w['y1'] - w['y0']) * k, 4)
    site.pop('scenery', None)
    tmp = Path(tempfile.mkdtemp())
    (tmp / 'site.json').write_text(json.dumps(site), encoding='utf-8')
    base = {str(b['id']): b['base_y'] for b in site['buildings']}
    old = json.loads(plan.read_text(encoding='utf-8'))['entries']
    with app('?site=sites/x/site.json', mounts_for(tmp), frozen=True) as (pg, log):
        pg.set_input_files('#fileImport', str(plan))
        pg.wait_for_timeout(400)
        now = installed(pg)
        gap = max(abs((p[1] - base[str(a['buildingId'])]) * k - (r[1] - base[str(a['buildingId'])])) + math.hypot(p[0] - r[0], p[2] - r[2])
                  for a, c in zip(old, now) for p, r in zip(a['points'], c['points']))
        R.add('높이를 바꾼 자료에 다시 붙기', len(now) == len(old) and gap <= .003, f'높이 × {k} → 벽의 같은 비율 자리와 {gap * 1000:.1f} mm 차 — {status(pg)}')


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--site-dir', type=Path)
    a.add_argument('--part', choices=('모델', '설치', '그림'))
    a.add_argument('--shots')
    o = a.parse_args()
    folder = (o.site_dir or PROTO / 'site/data/example').resolve()
    site = json.loads((folder / 'site.json').read_text(encoding='utf-8'))
    tag = 'in' if o.site_dir else 'ex'
    shot = (lambda n: f'{o.shots}/{tag}-{n}.png') if o.shots else None
    mounts = lambda f: {'sites/x': str(f)}
    plan = None
    with app('?site=sites/x/site.json', mounts(folder), frozen=True) as (pg, log):
        pg.set_default_timeout(20000)
        if o.part in (None, '모델'):
            with R.guard('B1 · B2'):
                models(pg, site)
            with R.guard('실제와 다른 곳 알림'):
                cautions(pg, site)
        if o.part in (None, '설치'):
            with R.guard('B3 · B4'):
                plan = installs(pg, site, 2)
        if shot and o.part in (None, '그림'):
            with R.guard('그림'):
                pictures(pg, site, shot)
        bad = [c for c in log['console'] if c[0] == 'error']
        R.add('콘솔 오류 · 외부 요청 0', not log['errors'] and not bad and not log['blocked'], f"오류 {log['errors'][:2]}, 콘솔 {bad[:2]}, 막은 요청 {log['blocked'][:2]}")
    if plan:
        with R.guard('높이를 바꾼 자료에 다시 붙기'):
            height_swap(folder, plan, mounts)
    return R.finish()


if __name__ == '__main__':
    sys.exit(main())
