#!/usr/bin/env python3
"""시뮬레이터를 이 컴퓨터에서만 연다 (127.0.0.1).

python3 scripts/serve.py                                     대구역 1km
python3 scripts/serve.py --site-dir ~/어딘가/단지 [--port 8000]   저장소 밖의 건물 자료 폴더 (site.json) 도 함께 연다
"""
import argparse
import functools
import http.server
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'site'


class Handler(http.server.SimpleHTTPRequestHandler):
    folder = None

    def translate_path(self, path):
        clean = super().translate_path(path)                   # 상위 폴더로 나가는 경로는 여기서 걸러진다
        rel = os.path.relpath(clean, self.directory)
        if self.folder and (rel == 'extra' or rel.startswith('extra' + os.sep)):
            return str(self.folder / os.path.relpath(rel, 'extra'))
        return clean

    def log_message(self, fmt, *args):
        if len(args) > 1 and str(args[1])[:1] in '45':
            super().log_message(fmt, *args)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--site-dir', type=Path)
    a.add_argument('--port', type=int, default=8000)
    o = a.parse_args()
    if o.site_dir and not (o.site_dir / 'site.json').is_file():
        a.error(f'{o.site_dir} 에 site.json 이 없다')
    handler = type('H', (Handler,), {'folder': o.site_dir and o.site_dir.resolve()})
    with http.server.ThreadingHTTPServer(('127.0.0.1', o.port), functools.partial(handler, directory=str(ROOT))) as srv:
        url = f'http://127.0.0.1:{srv.server_port}/'
        print('대구역 1km   ', url)
        print('예제         ', url + '?site=data/example/site.json')
        if o.site_dir:
            print('고른 자료    ', url + '?site=extra/site.json')
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
