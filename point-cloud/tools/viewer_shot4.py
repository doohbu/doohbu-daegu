"""단지 전체 MVS 층 화면 점검 (내부 확인용, 화면 사진은 work/viewer/ 에만). 사용: ~/apt-recon/webcheck/bin/python viewer_shot4.py <url> <out 접두>"""
import sys
from playwright.sync_api import sync_playwright
url, pre = sys.argv[1], sys.argv[2]


def click(pg, text, wait=1500):
    pg.get_by_text(text, exact=False).first.click(); pg.wait_for_timeout(wait)


with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--enable-gpu"])
    pg = br.new_page(viewport={'width': 1600, 'height': 900})
    pg.goto(url); pg.wait_for_timeout(25000)
    click(pg, 'VGGT 점')                                   # VGGT 끄기
    click(pg, 'MVS 밀집 점 (단지 전체', 30000)              # 처음 켤 때 588만 점을 받는다
    click(pg, '위에서 (전체)', 5000)
    pg.screenshot(path=f'{pre}_mvs_full_top.png')
    click(pg, '비스듬히 (남서쪽에서)', 5000)
    pg.screenshot(path=f'{pre}_mvs_full_oblique.png')
    br.close()
print('끝')
