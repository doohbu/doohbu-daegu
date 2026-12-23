"""수집 전부 (all-index.csv, 1,456곳) 의 파노라마 폴더를 한 폴더에 심볼릭 링크로 모은다 (원본은 읽기만).
사용: python3 link_panos_all.py <all-index.csv> <수집 상위 폴더> <만들 폴더>
도구들이 <panos>/<pano_id>/<면>.jpg 꼴을 기대해서다 (sfm_rig · range_ratio_sfm · naver_mesh_world)."""
import csv, os, sys
idx, root, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True); n = 0
for r in csv.DictReader(open(idx, encoding='utf-8')):
    dst = os.path.join(out, r['pano_id'])
    if not os.path.lexists(dst):
        os.symlink(os.path.abspath(os.path.join(root, r['폴더'])), dst); n += 1
print('링크', n, '모두', len(os.listdir(out)))
