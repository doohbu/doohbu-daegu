"""모든 시험을 서로 독립된 묶음으로 나눠 동시에 돌린다 (CPU 코어 6개까지, 우선순위 낮춤).

python tests/run_all.py [--shots 폴더] [--site-dir 내부 자료 폴더]
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--shots')
    a.add_argument('--site-dir', help='site.json 이 든 폴더. 주면 그 자료로도 잰다')
    o = a.parse_args()
    os.nice(10)
    if hasattr(os, 'sched_setaffinity'):
        os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:6])
    jobs = [['test_requirements.py', '--part', p] for p in ('뚫림', '벽', '화면')] + [['test_site.py'], ['test_search.py'], ['test_collect.py'], ['test_public.py'], ['test_picture.py'], ['test_night.py'], ['test_ground.py'], ['test_around.py']]
    if o.site_dir:
        jobs += [['test_site.py', '--site-dir', o.site_dir, '--part', p] for p in ('모델', '설치', *(['그림'] if o.shots else []))]
    run = []
    for j in jobs:
        out = tempfile.TemporaryFile('w+', encoding='utf-8')
        run.append((j, out, subprocess.Popen([sys.executable, str(HERE / j[0]), *j[1:], *(['--shots', o.shots] if o.shots else [])],
                                             stdout=out, stderr=subprocess.STDOUT)))
    bad = 0
    for j, out, p in run:
        bad += p.wait() != 0
        out.seek(0)
        print('#', ' '.join(j))
        print(out.read())
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
