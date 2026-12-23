"""큰 SfM 조각을 MVS 구역으로 나눈다 (2026-11-09, 수집 전부 판).
왜: COLMAP PatchMatch 는 1단계 (photometric) 지도를 모두 쓴 뒤 2단계 (geometric) 지도를 쓴다. 1600 px 에서 기준 1장당 약 82 MB 가 쌓여
    조각 하나에 기준 약 5천 장이면 약 460 GB 다 (디스크 여유 약 490 GB). 구역마다 작업 폴더를 따로 두면 구역이 끝날 때 1단계 지도를 지운다.
- 나누기: 등록된 파노라마의 GPS xy 를 긴 축의 중앙값에서 되풀이해 반으로 나눈다. 구역마다 파노라마는 --max 곳 이하이고, 구역끼리 겹치지 않는다.
- 한계: 원본 짝은 같은 작업 폴더 안에서만 고르므로, 구역 경계 가까운 기준 영상은 건너편 파노라마를 원본으로 못 쓴다.
- 순서: 구역 가운데가 v5 원점 (단지 가운데) 에 가까운 구역부터.
사용: venv-mvs/bin/python -I tools/mvs_tiles.py <SfM 폴더> <조각 id> <MVS 폴더> [--max 260]  → <MVS 폴더>/tiles_<조각 id>.json
      그다음 mvs_full.py 에 '<조각 id>t0,<조각 id>t1,…' 를 준다.
"""
import json, os, sys
import numpy as np
import pycolmap

sfm, mid, out = sys.argv[1:4]
MAXN = int(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv else 260
SIDES = ('front', 'right', 'back', 'left')
sel = {s['pid']: s for s in json.load(open(os.path.join(sfm, 'stats.json')))['sel']}
rec = pycolmap.Reconstruction(os.path.join(sfm, 'sparse', mid))
pids = sorted({im.name.split('/')[1][:-4] for im in rec.images.values() if im.has_pose and im.name.split('/')[0] in SIDES})
xy = np.array([[sel[p]['x'], sel[p]['y']] for p in pids])


def split(idx):
    if len(idx) <= MAXN:
        return [idx]
    a = int(np.argmax(np.ptp(xy[idx], 0))); o = idx[np.argsort(xy[idx, a], kind='stable')]; h = len(o) // 2
    return split(o[:h]) + split(o[h:])


tiles = sorted(split(np.arange(len(pids))), key=lambda t: float(np.linalg.norm(xy[t].mean(0))))
res = {'sfm': sfm, 'model': mid, 'max_panos': MAXN, 'panos': len(pids),
       'tiles': [{'tile': k, 'n': len(t), 'center_xy': xy[t].mean(0).round(1).tolist(),
                  'bbox_xy': [xy[t].min(0).round(1).tolist(), xy[t].max(0).round(1).tolist()],
                  'bundles': {b: int(sum(sel[pids[i]].get('bundle') == b for i in t)) for b in ('naver', 'naver-more', 'naver-hist', 'naver-air')},
                  'pids': [pids[i] for i in t]} for k, t in enumerate(tiles)]}
os.makedirs(out, exist_ok=True)
json.dump(res, open(os.path.join(out, f'tiles_{mid}.json'), 'w'), ensure_ascii=False, indent=1)
print(f'파노라마 {len(pids)}곳 → 구역 {len(tiles)}개 (구역당 최대 {MAXN})')
for t in res['tiles']:
    print(' ', t['tile'], t['n'], '가운데', t['center_xy'], '상자', t['bbox_xy'], t['bundles'])
print(','.join(f'{mid}t{t["tile"]}' for t in res['tiles']))
