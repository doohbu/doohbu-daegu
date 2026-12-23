"""사용자에게 보일 그림: 왼쪽 원본 사진 (판을 만들 때 쓰지 않은 사진), 오른쪽 입힌 벽을 같은 자리에서 본 것. 사용: python -I fig_user.py <held 접두> <out.jpg>"""
import sys, cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
P, O = sys.argv[1:3]; a, b = [Image.fromarray(cv2.imread(P + s)[..., ::-1]) for s in ('_photo.png', '_wall.png')]; w, h = a.size; F = lambda s: ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', s, index=1); c = Image.new('RGB', (w * 2 + 90, h + 170), (255, 255, 255)); d = ImageDraw.Draw(c)
for i, (im, t) in enumerate(((a, '원본 사진'), (b, '사진을 입힌 벽'))): c.paste(im, (30 + i * (w + 30), 100)); d.text((30 + i * (w + 30) + w / 2, 50), t, font=F(46), fill=(30, 30, 30), anchor='mm')
d.text((c.width / 2, h + 135), '왼쪽 사진은 벽을 만들 때 쓰지 않았습니다. 회색은 나무에 가려 어느 사진에도 보이지 않는 곳입니다.', font=F(28), fill=(90, 90, 90), anchor='mm'); c.save(O, quality=93)
