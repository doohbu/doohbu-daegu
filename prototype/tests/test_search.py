"""단지 찾기 시험: 이름 → 후보 → 열기.

python tests/test_search.py                         저장소에 든 목록만
python tests/test_search.py --sites-dir <폴더>      저장소 밖의 단지 목록 (catalog.json) 도. 목록의 모든 단지를 이름으로 찾아 연다
"""
import argparse
import functools
import http.server
import json
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import HOOK, SITE, Quiet, Report

R = Report()
LOADED = "window.__t&&__t.records().length>0&&!document.getElementById('datasetBanner').textContent.includes('불러오는 중')"


def names(pg):
    return pg.eval_on_selector_all('#finderList li', "e=>e.map(x=>({id:x.dataset.id,text:x.innerText.replace(/\\n+/g,' | ')}))")


def main(sites):
    handler = type('H', (Quiet,), {'extra': {'sites': str(sites)} if sites else {}})
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(handler, directory=str(SITE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base, bad = f'http://127.0.0.1:{srv.server_port}/', []
    catalog = json.loads((SITE / 'data/catalog.json').read_text(encoding='utf-8'))['complexes']
    if sites:
        catalog = json.loads((sites / 'catalog.json').read_text(encoding='utf-8'))['complexes'] + catalog
    if sites and (sites / 'auto/catalog.json').is_file():
        ids = {c['id'] for c in catalog}
        extra = [c for c in json.loads((sites / 'auto/catalog.json').read_text(encoding='utf-8'))['complexes'] if c['id'] not in ids]
        n = len(json.loads((sites / 'catalog.json').read_text(encoding='utf-8'))['complexes'])
        catalog[n:n] = extra
    catalog = [c for c in catalog if not c.get('partial')] or catalog          # 온전한 단지만 후보다
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        pg = b.new_page(viewport={'width': 1250, 'height': 800})

        def route(r):
            u = r.request.url
            if u.startswith(base + 'js/app.js'):
                r.fulfill(body=(SITE / 'js/app.js').read_text(encoding='utf-8') + HOOK, content_type='text/javascript')
            elif u.startswith((base, 'blob:', 'data:')):
                r.continue_()
            else:
                bad.append('밖으로 나간 요청 ' + u[:80])
                r.abort()
        pg.route('**/*', route)
        pg.on('pageerror', lambda e: bad.append(str(e)[:200]))
        pg.on('dialog', lambda d: d.accept())
        pg.goto(base)
        pg.wait_for_selector('#finderList li')
        first = names(pg)
        R.add('C1 처음에 단지 찾기', pg.locator('#finder').is_visible() and len(first) == len(catalog), f'{len(first)}곳 {[e["id"] for e in first]}')
        shown = all(c['name'] in e['text'] and c['address'] in e['text'] and f"{c['dongs']}개 동" in e['text'] for c, e in zip(catalog, first))
        R.add('C2 후보에 이름 · 주소 · 동 수', shown, first[0]['text'])
        pg.keyboard.press('Escape')
        R.add('연 단지가 없으면 닫히지 않음', pg.locator('#finder').is_visible(), 'ESC 를 눌러도 남는다')

        # 낱말 순서 · '동' · 붙여 쓰기가 달라도 찾는가 (가상의 이름으로 찾기 함수만 잰다)
        fake = [['1', '가온동 하늘 마루', '한밭광역시 은하구 가온동'], ['2', '하늘마루', '달빛시 가온구 바다동'], ['3', '별빛성1단지', '한밭광역시 은하구 노을동'],
                ['4', '별빛성2단지', '한밭광역시 은하구 노을동'], ['5', '한밭별빛2차구름타운', '한밭광역시 은하구 솔동'], ['6', '한밭별빛2차무지개아파트', '한밭광역시 은하구 솔동']]
        asks = [('가온하늘마루', '1'), ('하늘마루 가온동', '1'), ('하늘마루가온', '1'), ('가온동 마루 하늘', '1'), ('달빛시 하늘마루', '2'), ('별빛성 2단지', '4'),
                ('노을동 별빛성', '3'), ('별빛2차 무지개', '6'), ('한밭별빛2차무지개아파트', '6'), ('ㅂㅂㅅ', '3'), ('한밭 은하구 솔동 무지개', '6')]
        got = pg.evaluate("async([L,Q])=>{const m=await import('./js/search.js');return Q.map(([q])=>m.findComplexes(L.map(([id,name,address])=>({id,name,address,site:null})),q).map(c=>c.id));}", [fake, asks])
        wrong = [(q, want, g) for (q, want), g in zip(asks, got) if not g or g[0] != want]
        R.add('낱말 순서 · 붙여 쓰기', not wrong, f'{len(asks) - len(wrong)}/{len(asks)} 첫째 후보 {wrong}')
        if sites and (sites / 'queries.json').is_file():        # 저장소 밖의 시험 단지: [{q, id}]
            pg.wait_for_function("async()=>true")
            pg.wait_for_timeout(1500)
            rank = {}
            for x in json.loads((sites / 'queries.json').read_text(encoding='utf-8')):
                pg.fill('#finderInput', x['q'])
                ids = [] if '찾지 못' in pg.inner_text('#finderInfo') else [e['id'] for e in names(pg)]
                rank[x['q']] = ids.index(x['id']) + 1 if x['id'] in ids else 0
            R.add('시험 단지가 5번째 안', all(0 < v <= 5 for v in rank.values()), str(rank))

        pg.fill('#finderInput', '없는단지이름')
        info = pg.inner_text('#finderInfo')
        R.add('C3 없는 이름', '찾지 못했습니다' in info and len(names(pg)) == len(catalog), info)
        pg.press('#finderInput', 'Enter')
        R.add('없는 이름에서 엔터', '?site=' not in pg.url, '아무 단지도 열지 않는다')

        for c in catalog:
            tries = [c['name'], c['name'].replace(' ', ''), *c.get('aliases', [])]
            if c['name'].split()[-1][:2] != '단지':               # 동네 + 이름의 앞부분. '단지' 만으로는 찾을 말이 없다
                tries.append(c['address'].split()[-1] + ' ' + c['name'].split()[-1][:2])
            miss = []
            for q in tries:
                pg.fill('#finderInput', q)
                got = [] if '찾지 못' in pg.inner_text('#finderInfo') else [e['id'] for e in names(pg)][:5]
                if c['id'] not in got:
                    miss.append(q)
            R.add(f"찾기 · {c['name']}", not miss, f'{len(tries)}가지로 넣어 5번째 안 {len(tries) - len(miss)}번' + (f', 못 찾음 {miss}' if miss else ''))

        for i, (q, want) in enumerate([('청림동 현대', 'cheongnim-hyundai')] * bool(sites) + [(c['name'], c['id']) for c in catalog]):
            c = next(e for e in catalog if e['id'] == want)
            pg.goto(base)
            pg.wait_for_selector('#finderList li')
            pg.fill('#finderInput', q)
            t = time.time()
            if i % 2:
                pg.click(f'#finderList li[data-id="{want}"]')
            else:
                pg.press('#finderInput', 'Enter')
            pg.wait_for_url('**/?site=*', timeout=10000)
            pg.wait_for_function(LOADED, timeout=60000, polling=100)
            # 부속 (계단탑 등) 은 동이 아니다
            n = pg.evaluate("()=>__t.records().filter(r=>!/탑/.test(r.name||'')).length")
            R.add(f'열기 · “{q}”', n == c['dongs'] and not pg.locator('#finder').is_visible(), f"{n}개 동, {time.time() - t:.1f}초 — {pg.inner_text('#datasetBanner')}")

        pg.click('#btnFind')
        pg.wait_for_selector('#finderList li')
        pg.keyboard.press('Escape')
        R.add('연 뒤 다시 찾기 · 닫기', not pg.locator('#finder').is_visible(), 'ESC 로 닫힌다')
        pg.goto(base + '?site=data/nothing.json')
        pg.wait_for_function("document.getElementById('status').textContent.includes('못했어요')", timeout=10000)
        R.add('없는 자료', '단지 찾기' in pg.inner_text('#status'), pg.inner_text('#status'))
        R.add('콘솔 오류 · 외부 요청 0', not bad, str(bad[:3]))
        b.close()
    srv.shutdown()
    return R.finish()


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--sites-dir', type=Path)
    sys.exit(main(a.parse_args().sites_dir))
