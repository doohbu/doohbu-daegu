"""모델 비교 시험 묶음 화면 점검 (DA3 판) (내부 확인용, 화면 사진은 work/viewer/ 에만).
사용: ~/apt-recon/webcheck/bin/python viewer_shot5.py <url> <out 접두>
판 A · B 고르기 → 판 색 (위 · 비스듬히) → 덩어리 1 · 번호 → 사진 색 · B 숨기기 → 자세 판 덩어리 0 순서로 누르고, 단계마다 화면 사진을 남긴다.
"""
import sys
from playwright.sync_api import sync_playwright
url, pre = sys.argv[1], sys.argv[2]


def click(pg, text, wait=1500):
    pg.get_by_text(text, exact=True).first.click(); pg.wait_for_timeout(wait)


def pick(pg, label, option, wait=1500):
    pg.get_by_label(label, exact=True).first.click(); pg.wait_for_timeout(700)
    pg.get_by_role('option', name=option, exact=True).first.click(); pg.wait_for_timeout(wait)


with sync_playwright() as p:
    br = p.chromium.launch(args=["--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--enable-gpu"])
    pg = br.new_page(viewport={'width': 1600, 'height': 900})
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.goto(url); pg.wait_for_timeout(20000)
    pg.screenshot(path=f'{pre}_default.png')                 # 기본 VGGT 층이 사진 색인지 (11-11 dd 변수 충돌 고침 확인)
    click(pg, 'VGGT 점')                                    # 기본 VGGT 끄기
    click(pg, '파노라마 자리 (VGGT, 주황 + 앞 방향)')        # 주황 카메라 끄기 (판 B 주황과 겹치지 않게)
    pick(pg, '판 A', 'DA3 Giant 광선 자세', 20000)
    pick(pg, '판 B', 'VGGT 12뷰 (같은 덩어리, 견줄 기준)', 20000)
    pick(pg, '색', '판 색 (A 파랑 · B 주황)', 4000)
    click(pg, '시험 길 위에서', 4000)
    pg.screenshot(path=f'{pre}_ab_all_role_top.png')
    click(pg, '시험 길 비스듬히 (남서쪽에서)', 4000)
    pg.screenshot(path=f'{pre}_ab_all_role_obl.png')
    pick(pg, '덩어리', '덩어리 1', 15000)
    click(pg, '덩어리 번호', 2000)
    pg.screenshot(path=f'{pre}_ab_chunk1_role_obl.png')
    pick(pg, '색', '사진 색', 4000)
    click(pg, '판 B 보이기', 2000)
    pg.screenshot(path=f'{pre}_a_chunk1_photo_obl.png')
    click(pg, '판 B 보이기', 2000)
    pick(pg, '판 A', 'DA3 Giant', 15000)
    pick(pg, '덩어리', '덩어리 7', 15000)
    pick(pg, '색', '판 색 (A 파랑 · B 주황)', 4000)
    click(pg, '시험 길 위에서', 4000)
    pg.screenshot(path=f'{pre}_ab_da3default_chunk7_role_top.png')
    br.close()
print('브라우저 오류', len(errs), errs[:5])
print('끝')
