"""14절 사진 입힌 땅 · 덩어리 층 화면 점검 (내부 확인용, 화면 사진은 work/viewer/ 에만 둔다 — 사진에서 나온 텍스처가 보인다).
사용: ~/apt-recon/webcheck/bin/python tools/viewer_shot_tex.py <url> <out 접두>
기본 VGGT 층을 끄고, 사진 입힌 땅 · 덩어리 두 층을 켠 뒤 시점 단추 넷 (단지 위 · 남서 · 북동 · 서쪽 줄 가까이) 을 차례로 찍는다.
"""
import sys
from playwright.sync_api import sync_playwright
url, pre = sys.argv[1], sys.argv[2]
L_MASS = '사진 입힌 덩어리 (14절 단지 전체 26개 동 · 바닥은 사진 틀 높이 · 거리뷰 사진, 내부 전용)'
L_GROUND = '사진 입힌 땅 (14절, 촬영 길 둘레 · 회색 = 못 본 땅 · 거리뷰 사진, 내부 전용)'
VIEWS = [('사진 땅 · 덩어리: 단지 위에서', 'top'), ('사진 땅 · 덩어리: 남서쪽 조감', 'sw'), ('사진 땅 · 덩어리: 북동쪽 조감', 'ne'),
         ('사진 땅 · 덩어리: 서쪽 줄 가까이', 'w')]


def click(pg, text, wait=1500):
    pg.get_by_text(text, exact=True).first.click(); pg.wait_for_timeout(wait)


with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--enable-gpu"])
    pg = br.new_page(viewport={'width': 1600, 'height': 900})
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.goto(url); pg.wait_for_timeout(15000)
    click(pg, 'VGGT 점', 1500)            # 기본 VGGT 끄기
    click(pg, '동 윤곽 · v5 높이 상자', 800)   # 검정 상자 끄기 (사진 덩어리와 겹침)
    click(pg, L_GROUND, 2000)
    click(pg, L_MASS, 30000)
    for lab, nm in VIEWS:
        click(pg, lab, 5000)
        pg.screenshot(path=f'{pre}_{nm}.png')
    br.close()
print('브라우저 오류', len(errs), errs[:5])
print('끝')
