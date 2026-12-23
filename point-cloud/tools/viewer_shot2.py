"""시험 구역 고해상도 층 화면 점검 (내부 확인용). 사용: ~/apt-recon/webcheck/bin/python viewer_shot2.py <url> <out 접두>"""
import sys, time
from playwright.sync_api import sync_playwright
url, pre = sys.argv[1], sys.argv[2]
def click(pg, text):
    pg.get_by_text(text, exact=False).first.click(); pg.wait_for_timeout(1500)
with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--enable-gpu"])
    pg = br.new_page(viewport={'width': 1600, 'height': 900})
    pg.goto(url); pg.wait_for_timeout(25000)
    click(pg, '시험 구역으로 가기'); pg.wait_for_timeout(3000)
    # 전역 VGGT 끄고 MVS 켜기
    click(pg, 'VGGT 점'); click(pg, 'MVS 밀집 점'); pg.wait_for_timeout(12000)
    pg.screenshot(path=f'{pre}_mvs.png')
    click(pg, 'MVS 밀집 점'); click(pg, '3DGS (시험 구역'); pg.wait_for_timeout(12000)
    pg.screenshot(path=f'{pre}_gs.png')
    br.close()
print('끝')
