"""9절: 2026-07-16 촬영 길 (91곳, 약 5 m 간격) 의 front 면을 시간 순 '영상' 으로 묶는다 (내부 전용).
- 화소를 다시 그리지 않는다: front.jpg (2048 px, 90°) 를 그대로 잇는다 (기호 연결). 두 모델이 너비 504 로 줄이고 가운데 280 줄을 자른다.
- manifest.json: 순서 · pano_id · 촬영 시각 · GPS (동 · 북 m, 첫 곳 기준) · 네이버 방향 · 자기 메시 유무.
"""
import csv, json, math, os, sys
R0 = '/home/doohbu/lightlab/runs/streetview-recon'
FACE = sys.argv[1] if len(sys.argv) > 1 else 'front'   # 10절: right · left 도 같은 순서로 잇는다
OUT = os.path.join(R0, f'work/spot_lab/stream/frames_0716_{FACE}')
os.makedirs(OUT, exist_ok=True)
rows = [r for r in csv.DictReader(open('/home/doohbu/lightlab/runs/streetview/all-index.csv', encoding='utf-8')) if r['촬영일시_네이버값'].startswith('2026-07-16')]
rows.sort(key=lambda r: r['촬영일시_네이버값'])
lat0, lon0 = float(rows[0]['위도']), float(rows[0]['경도'])
man = []
for i, r in enumerate(rows):
    pid = r['pano_id']; src = os.path.join(R0, 'work/panos_all', pid, FACE + '.jpg')
    dst = os.path.join(OUT, f'{i:06d}.jpg')
    if not os.path.lexists(dst):
        os.symlink(src, dst)
    la, lo = float(r['위도']), float(r['경도'])
    e = (lo - lon0) * 111320.0 * math.cos(math.radians(lat0)); n = (la - lat0) * 110940.0
    man.append(dict(i=i, pano=pid, time=r['촬영일시_네이버값'], east=round(e, 3), north=round(n, 3), heading=float(r['방향_deg']),
                    mesh=os.path.exists(os.path.join(R0, 'work/panos_all', pid, 'model.npz'))))
json.dump(dict(source='all-index.csv 2026-07-16, 시간 순', lat0=lat0, lon0=lon0, frames=man), open(os.path.join(R0, 'work/spot_lab/stream/manifest_0716.json'), 'w'), ensure_ascii=False, indent=1)
print(len(man), '곳, 메시', sum(m['mesh'] for m in man))
