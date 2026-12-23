"""브라우저 시험의 공통 도구.

- 127.0.0.1 의 빈 포트에 정적 서버를 열고, 그 밖의 요청은 모두 막는다.
- app.js 는 고치지 않는다. 내려보낼 때만 끝에 한 줄을 붙여 안쪽 상태를 window.__t 로 읽는다.
- 건물 안 길이는 앱의 식과 따로, 1 cm 간격 표본으로 센다.
"""
import contextlib
import functools
import http.server
import json
import math
import os
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

PROTO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROTO / 'scripts'))
SITE = Path(os.environ.get('SIM_SITE', PROTO / 'site'))       # 고치기 전 코드를 잴 때 바꾼다
HOOK = """
;window.__t={THREE,camera,controls,renderer,scene,records:()=>buildingRecords,inst:()=>installed,
  pend:()=>pending,select:(h)=>handleSelection(h),clear:()=>clearPending(),
  plain:()=>installed.map(({visual,...d})=>d)};
window.__t.look=(p,t)=>{const c=window.__t;c.controls.enableDamping=false;c.camera.position.set(...p);c.controls.target.set(...t);c.controls.update();c.camera.updateMatrixWorld();c.scene.updateMatrixWorld();};
window.__t.px=(q)=>{const c=window.__t,v=new window.__t.THREE.Vector3(...q).project(c.camera),r=c.renderer.domElement.getBoundingClientRect();
  return [r.left+(v.x+1)/2*r.width,r.top+(1-v.y)/2*r.height,v.z];};
window.__t.vis=(q)=>{const c=window.__t,o=c.camera.position.clone(),d=new window.__t.THREE.Vector3(...q).sub(o),L=d.length();
  const m=c.scene.getObjectByName('OSM_BUILDINGS');m.updateMatrixWorld();
  const h=new window.__t.THREE.Raycaster(o,d.normalize(),0,L+5).intersectObject(m,false)[0];return h?Math.abs(h.distance-L):99;};
"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    extra = {}                                                  # {'sites/이름': 폴더}

    def log_message(self, *a):
        pass

    def translate_path(self, path):
        clean = path.split('?')[0].split('#')[0].lstrip('/')
        for prefix, folder in self.extra.items():
            if clean.startswith(prefix + '/'):
                rel = os.path.normpath(clean[len(prefix) + 1:])
                if rel.startswith('..'):
                    return os.devnull
                return str(Path(folder) / rel)
        return super().translate_path(path)


@contextlib.contextmanager
def app(query='', mounts=None, viewport=(1250, 800), frozen=False):
    """(page, log) 를 준다. log = {'console': [...], 'blocked': [...], 'errors': [...]}"""
    handler = type('H', (Quiet,), {'extra': mounts or {}})
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(handler, directory=str(SITE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{srv.server_port}/'
    log = {'console': [], 'blocked': [], 'errors': []}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
            pg = b.new_page(viewport={'width': viewport[0], 'height': viewport[1]}, accept_downloads=True)

            def route(r):
                u = r.request.url
                if u.startswith(base + 'js/app.js'):
                    r.fulfill(body=(SITE / 'js/app.js').read_text(encoding='utf-8') + HOOK, content_type='text/javascript')
                elif u.startswith((base, 'blob:', 'data:')):
                    r.continue_()
                else:
                    log['blocked'].append(u[:80])
                    r.abort()

            pg.route('**/*', route)
            # frozen 이면 처음부터 그리지 않는다. CPU 로 그리므로 쉬지 않고 그리면 시험이 느려진다. 그리는 주기만 늦춘다 (클릭 판정은 그리기와 무관하다).
            pg.add_init_script('window.requestAnimationFrame=(f)=>{window.__frame=f;if(!window.__still)setTimeout(()=>f(performance.now()),200);}')
            pg.on('console', lambda m: log['console'].append((m.type, m.text[:300])) if m.type in ('error', 'warning') else None)
            pg.on('pageerror', lambda e: log['errors'].append(str(e)[:300]))
            pg.on('dialog', lambda d: d.accept())
            if frozen:
                pg.add_init_script('window.__still=true')
            pg.goto(base + (query or '?site=data/daegu-1km.json'))
            pg.wait_for_function('window.__t&&__t.records().length>0', timeout=60000, polling=100)
            pg.wait_for_function("!document.getElementById('datasetBanner').textContent.includes('불러오는 중')", timeout=120000, polling=100)
            yield pg, log
            b.close()
    finally:
        srv.shutdown()
        srv.server_close()


def picture(pg, path):
    """멈춘 화면에서 한 장만 그려 저장한다. 그리는 데 걸린 시간 (초) 을 돌려준다."""
    s = pg.evaluate('''()=>{const t=performance.now();window.__frame(t);const g=__t.renderer.getContext();
      g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,new Uint8Array(4));return (performance.now()-t)/1000;}''')
    pg.screenshot(path=path, timeout=60000)
    return s


# ---- 화면 조작 -------------------------------------------------------------------------------------
def status(pg):
    return pg.inner_text('#status')


def look(pg, pos, target):
    pg.evaluate('([p,t])=>__t.look(p,t)', [pos, target])


def click(pg, q):
    x, y, _ = pg.evaluate('q=>__t.px(q)', q)
    pg.mouse.click(x, y)
    pg.wait_for_timeout(60)


def clickable(pg, points, box=(20, 890, 135, 745)):
    """점마다 카메라에서 바로 보이고, 패널에 가리지 않는가."""
    for q in points:
        if pg.evaluate('q=>__t.vis(q)', q) > .05:
            return False
        x, y, _ = pg.evaluate('q=>__t.px(q)', q)
        if not (box[0] < x < box[1] and box[2] < y < box[3]):
            return False
    return True


def set_input(pg, sel, value):
    pg.evaluate("""([s,v])=>{const e=document.querySelector(s);e.value=v;
      e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));}""", [sel, str(value)])


def direct_hit(pg, building_id, q1, q2, normal):
    """화면에서 안 보이는 자리는 클릭 처리 함수에 같은 자료를 바로 넣는다."""
    pg.evaluate("""([id,a,b,n])=>{const V=(p)=>new window.__t.THREE.Vector3(...p);const rec=__t.records().find(r=>String(r.id)===String(id));
      for(const p of [a,b])__t.select({point:V(p),normal:V(n),buildingId:rec.id,isBuilding:true,isSky:false});}""",
                [building_id, q1, q2, normal])


def installed(pg):
    return pg.evaluate('()=>__t.plain()')


# ---- 앱과 따로 만든 기하 ---------------------------------------------------------------------------
def ring(points):
    p = [tuple(q[:2]) for q in points]
    if len(p) > 3 and math.dist(p[0], p[-1]) < .01:
        p.pop()
    return p


def area(p):
    return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) / 2


def inside(p, x, y):
    c = False
    for i in range(len(p)):
        x1, y1 = p[i]
        x2, y2 = p[(i + 1) % len(p)]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def walls_of(b):
    """[(a, b, 접선, 바깥 법선, 길이)] — 동 · 북 좌표."""
    p = ring(b['points'])
    s = 1 if area(p) > 0 else -1
    out = []
    for i in range(len(p)):
        a, c = p[i], p[(i + 1) % len(p)]
        L = math.dist(a, c)
        if L < .01:
            continue
        t = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        out.append((a, c, t, (t[1] * s, -t[0] * s), L))
    return out


def length_inside(buildings, a, b, step=.01):
    """세계 좌표 선분 a–b 가 건물 속을 지나는 길이 (m), 1 cm 표본."""
    L = math.dist(a, b)
    n = max(2, int(L / step))
    near = []
    for r in buildings:
        p = ring(r['points'])
        xs, ys = [q[0] for q in p], [q[1] for q in p]
        if max(a[0], b[0]) < min(xs) or min(a[0], b[0]) > max(xs) or max(-a[2], -b[2]) < min(ys) or min(-a[2], -b[2]) > max(ys):
            continue
        y0 = r.get('base_y', 0) or 0
        near.append((p, y0, y0 + r['height']))
    k = 0
    for i in range(n):
        f = (i + .5) / n
        x, y, z = (a[j] + (b[j] - a[j]) * f for j in range(3))
        k += any(y0 <= y < y1 and inside(p, x, -z) for p, y0, y1 in near)
    return k / n * L


def strip_world(e):
    """설치된 선 조명의 관이 실제로 놓이는 두 점 (벽에서 띄운 자리)."""
    n, g = e['normal'], e['offset']
    return [[p[i] + n[i] * g for i in range(3)] for p in e['points'][:2]]


# ---- 색 ------------------------------------------------------------------------------------------
def lab(rgb):
    c = [v / 255 for v in rgb]
    c = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c]
    m = ((.4124, .3576, .1805), (.2126, .7152, .0722), (.0193, .1192, .9505))
    xyz = [sum(a * b for a, b in zip(r, c)) / w for r, w in zip(m, (.95047, 1, 1.08883))]
    f = [v ** (1 / 3) if v > .008856 else 7.787 * v + 16 / 116 for v in xyz]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def delta_e(a, b):
    return math.dist(lab(a), lab(b))


def tube_pixel(pg, q, key=sum):
    """점 q 를 지나는 세로 29화소에서 key 가 가장 큰 (보통 가장 밝은) 화소."""
    px = pg.evaluate("""q=>{const c=__t,v=c.px(q),gl=c.renderer.getContext();c.renderer.render(c.scene,c.camera);
      const r=c.renderer.domElement.getBoundingClientRect(),o=[];
      for(let d=-14;d<=14;d++){const u=new Uint8Array(4);gl.readPixels(Math.round((v[0]-r.left)*gl.drawingBufferWidth/r.width),
        Math.round(gl.drawingBufferHeight-(v[1]-r.top)*gl.drawingBufferHeight/r.height)+d,1,1,gl.RGBA,gl.UNSIGNED_BYTE,u);o.push([...u].slice(0,3));}
      return o;}""", q)
    return max(px, key=key)


# ---- 결과 표 --------------------------------------------------------------------------------------
class Report:
    def __init__(self):
        self.rows = []

    def add(self, key, ok, detail):
        self.rows.append({'key': key, 'ok': bool(ok), 'detail': detail})
        print(('통과 ' if ok else '실패 ') + key + ' — ' + detail, flush=True)

    @contextlib.contextmanager
    def guard(self, key):
        """시험이 도중에 넘어져도 나머지를 계속 돌린다."""
        try:
            yield
        except Exception as e:                                  # noqa: BLE001
            self.add(key, False, '시험이 넘어짐: ' + str(e).splitlines()[0][:160])

    def finish(self):
        bad = [r['key'] for r in self.rows if not r['ok']]
        print(f'== {len(self.rows) - len(bad)}/{len(self.rows)} 통과' + (', 실패: ' + ', '.join(bad) if bad else ''))
        out = os.environ.get('SIM_REPORT')
        if out:
            Path(out).write_text(json.dumps(self.rows, ensure_ascii=False, indent=1), encoding='utf-8')
        return 1 if bad else 0
