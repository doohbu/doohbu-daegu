"""TRELLIS.2 층 화면 점검 (내부 확인용). 사용: ~/apt-recon/webcheck/bin/python viewer_shot3.py <url> <out 접두>"""
import sys
from playwright.sync_api import sync_playwright
url, pre = sys.argv[1], sys.argv[2]
def click(pg, text):
    pg.get_by_text(text, exact=False).first.click(); pg.wait_for_timeout(1500)
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--enable-gpu"])
    pg = br.new_page(viewport={'width': 1600, 'height': 900})
    pg.goto(url); pg.wait_for_timeout(25000)
    click(pg, '시험 구역으로 가기'); pg.wait_for_timeout(2000)
    click(pg, 'TRELLIS.2 생성 메시'); pg.wait_for_timeout(20000)
    pg.screenshot(path=f'{pre}_trellis_with_vggt.png')
    click(pg, 'VGGT 점'); pg.wait_for_timeout(4000)
    pg.screenshot(path=f'{pre}_trellis_only.png')
    click(pg, '위에서 (전체)'); pg.wait_for_timeout(5000)
    pg.screenshot(path=f'{pre}_trellis_top.png')
    br.close()
print('끝')
