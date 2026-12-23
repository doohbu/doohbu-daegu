"""찍은 화면을 대표 그림(webp)으로 줄이고, 한눈에 볼 모음도 만든다. 사용: posters.py <찍은 폴더>"""
import os
import sys
from PIL import Image
S = sys.argv[1]
O = os.path.expanduser('~/lightlab/runs/viewer-3d/www/img/')
V = 'b203 b205 b208 ground photo mvs spot1 spot19 trellis cheongnim 8792 8791 8780 sim'.split()
W = Image.new('RGB', (1500, 5 * 330), 'white')
for i, x in enumerate(V):
    m = Image.open(f'{S}/p-{x}.png').convert('RGB')
    if x != 'sim':
        m.save(f'{O}p-{x}.webp', quality=82)
    m.thumbnail((490, 325))
    W.paste(m, ((i % 3) * 500, (i // 3) * 330))
W.save(f'{S}/sheet.jpg')
