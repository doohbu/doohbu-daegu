"""15절 DA3 한 자리 점 층 화면 점검 (내부 확인용, 화면 사진은 work/viewer/ 에만 — 사진 색 점이다).
사용: ~/apt-recon/webcheck/bin/python tools/viewer_shot_spot.py <url> <out 접두>"""
import sys
from playwright.sync_api import sync_playwright
url, pre = sys.argv[1], sys.argv[2]
L = sys.argv[3] if len(sys.argv) > 3 else 'DA3 한 자리 점 (15절: 파노라마 SXE-8TB… 한 장 · 회전 뷰 18장 · 사진 색, 내부 전용)'
VIEWS = [('한 자리 (SXE-8TB): 파노라마 눈높이', 'eye'), ('한 자리 (SXE-8TB): 위에서', 'top'), ('한 자리 (SXE-8TB): 남서쪽 조감', 'obl')]
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--enable-gpu"])
    pg = br.new_page(viewport={'width': 1600, 'height': 900}); errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.goto(url); pg.wait_for_timeout(15000)
    for t, w in (('VGGT 점', 1500), ('동 윤곽 · v5 높이 상자', 800), ('파노라마 자리 (VGGT, 주황 + 앞 방향)', 800), (L, 15000)):
        pg.get_by_text(t, exact=True).first.click(); pg.wait_for_timeout(w)
    for lab, nm in VIEWS:
        pg.get_by_text(lab, exact=True).first.click(); pg.wait_for_timeout(4000); pg.screenshot(path=f'{pre}_{nm}.png')
    br.close()
print('브라우저 오류', len(errs), errs[:3]); print('끝')
