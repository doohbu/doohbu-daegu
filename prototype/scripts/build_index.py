#!/usr/bin/env python3
"""K-apt 단지 목록 (csv) → 단지 찾기의 이름 목록 index.json (docs/site-format.md 의 '이름 목록').

python3 scripts/build_index.py --kapt kapt-list.csv [--basic basic.csv ...] --out <단지 목록 폴더>/index.json

- kapt-list.csv 의 열: kaptCode, kaptName, as1 (시도), as2 (시군구), as3 (동), as4
- basic.csv 의 열: kaptCode, kaptDongCnt. 있으면 동 수를 채우고, 없는 단지는 비워 둔다
"""
import argparse
import csv
import json
from pathlib import Path


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--kapt', type=Path, required=True)
    a.add_argument('--basic', type=Path, action='append', default=[])
    a.add_argument('--out', type=Path, required=True)
    o = a.parse_args()
    dongs = {}
    for path in o.basic:
        for r in rows(path):
            if (r.get('kaptDongCnt') or '').strip().isdigit():
                dongs[r['kaptCode']] = int(r['kaptDongCnt'])
    out = [[r['kaptCode'], ' '.join(r['kaptName'].split()), ' '.join(x for x in (r['as1'], r['as2'], r['as3'], r['as4']) if x), dongs.get(r['kaptCode'])]
           for r in rows(o.kapt)]
    o.out.write_text(json.dumps({'format': 'light-index', 'version': 1, 'source': 'K-apt', 'rows': out}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{len(out):,}개 단지, 동 수를 아는 곳 {sum(r[3] is not None for r in out):,}개, {o.out.stat().st_size / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
