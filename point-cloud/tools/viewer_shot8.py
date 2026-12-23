"""VGGT-Ω 전체 실행 층 화면 점검 (내부 확인용, 화면 사진은 work/viewer/ 에만).
사용: ~/apt-recon/webcheck/bin/python viewer_shot8.py <url> <out 접두>
기본 화면 (VGGT 층 사진 색) → 위에서 · 비스듬히 (VGGT) → VGGT 끄고 'VGGT-Ω 점 (전체 실행 …)' 켜기 → 위에서 · 비스듬히 순서로 찍는다.
"""
import sys
from playwright.sync_api import sync_playwright
url, pre = sys.argv[1], sys.argv[2]
VO_LABEL = 'VGGT-Ω 점 (전체 실행: VGGT 와 같은 365곳 · 덩어리 144개, 신뢰도 분위 0.3, 하늘 점 뺌)'


def click(pg, text, wait=1500):
    pg.get_by_text(text, exact=True).first.click(); pg.wait_for_timeout(wait)


with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--enable-gpu"])
    pg = br.new_page(viewport={'width': 1600, 'height': 900})
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.goto(url); pg.wait_for_timeout(20000)
    pg.screenshot(path=f'{pre}_default.png')                 # 기본 VGGT 층이 사진 색인지
    click(pg, '위에서 (전체)', 4000)
    pg.screenshot(path=f'{pre}_vggt_top.png')
    click(pg, 'VGGT 점', 1500)                              # 기본 VGGT 끄기
    click(pg, VO_LABEL, 25000)                              # VGGT-Ω 전체 켜기 (약 45 MB)
    pg.screenshot(path=f'{pre}_vo_top.png')
    click(pg, '비스듬히 (남서쪽에서)', 4000)
    pg.screenshot(path=f'{pre}_vo_obl.png')
    click(pg, VO_LABEL, 1500); click(pg, 'VGGT 점', 15000)  # 다시 VGGT 로 (같은 시점)
    pg.screenshot(path=f'{pre}_vggt_obl.png')
    br.close()
print('브라우저 오류', len(errs), errs[:5])
print('끝')
