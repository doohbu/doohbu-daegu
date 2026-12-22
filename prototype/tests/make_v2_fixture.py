"""예전 화면 (저장 형식 version 2) 에서 실제로 저장한 JSON 을 만든다. 고치기 전 코드에서 한 번만 돌렸다.

SIM_SITE=<고치기 전 site 폴더> python tests/make_v2_fixture.py
"""
from harness import PROTO, app, click, clickable, look, walls_of

with app() as (pg, log):
    done = 0
    for b in pg.evaluate('()=>__t.records()'):
        for a, c, t, n, L in walls_of(b):
            h = b['height']
            if L < 15 or done >= 3:
                continue
            mx, my, D = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2, max(L, h) * 1.5 + 10
            look(pg, [mx + n[0] * D + 8, h * .6 + 6, -(my + n[1] * D) + 5], [mx, h / 2, -my])
            at = lambda f, g: [a[0] + (c[0] - a[0]) * f, h * g, -(a[1] + (c[1] - a[1]) * f)]
            q = [at(.2, .5), at(.8, .5), at(.5, .8)]
            if not clickable(pg, q):
                continue
            tool = ('line', 'indirect', 'flood')[done]
            pg.click(f'[data-tool={tool}]')
            for p in q[:{'line': 2, 'indirect': 3, 'flood': 2}[tool]]:
                click(pg, p)
            done += 1
    with pg.expect_download() as d:
        pg.click('#btnExport')
    d.value.save_as(PROTO / 'tests/fixtures/plan-v2.json')
