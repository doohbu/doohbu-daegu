"""단계별 3D 의 대표 그림. 사용: posters2.py <찍은 폴더>"""
import os, sys
from PIL import Image
S = sys.argv[1]; O = '/home/doohbu/lightlab/runs/viewer-3d/www/img/'
c = Image.new('RGB', (1640, 1500), 'white')
for i, f in enumerate('pano align align-b relief relief-b status status-b lines p203 p203-b p205 p208'.split()):
    m = Image.open(f'{S}/p-{f}.png').convert('RGB')
    if not f.endswith('-b'): m.save(f'{O}p-{f}.webp', quality=82)
    m.thumbnail((540, 370)); c.paste(m, (i % 3 * 547, i // 3 * 375))
c.save(f'{S}/stages.png')
