#!/usr/bin/env python3
"""시뮬레이터를 이 컴퓨터에서만 연다 (127.0.0.1).

python3 scripts/serve.py                                     단지 찾기 (저장소에 든 단지만)
python3 scripts/serve.py --sites-dir ~/어딘가/단지들            저장소 밖의 단지 목록 폴더 (catalog.json) 도 함께 찾는다
python3 scripts/serve.py --site-dir ~/어딘가/단지 [--port 8000]   저장소 밖의 건물 자료 폴더 (site.json) 도 함께 연다
"""
import argparse
import functools
import http.server
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'site'


class Handler(http.server.SimpleHTTPRequestHandler):
    mounts = {}                                                # {주소의 첫 폴더: 저장소 밖의 폴더}

    def translate_path(self, path):
        clean = super().translate_path(path)                   # 상위 폴더로 나가는 경로는 여기서 걸러진다
        rel = os.path.relpath(clean, self.directory)
        top, _, rest = rel.partition(os.sep)
        return str(self.mounts[top] / rest) if top in self.mounts else clean

    def list_directory(self, path):
        self.send_error(404)

    def log_message(self, fmt, *args):
        if len(args) > 1 and str(args[1])[:1] in '45':
            super().log_message(fmt, *args)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--site-dir', type=Path)
    a.add_argument('--sites-dir', type=Path)
    a.add_argument('--port', type=int, default=8000)
    o = a.parse_args()
    if o.site_dir and not (o.site_dir / 'site.json').is_file():
        a.error(f'{o.site_dir} 에 site.json 이 없다')
    if o.sites_dir and not (o.sites_dir / 'catalog.json').is_file():
        a.error(f'{o.sites_dir} 에 catalog.json 이 없다')
    mounts = {k: d.resolve() for k, d in (('extra', o.site_dir), ('sites', o.sites_dir)) if d}
    handler = type('H', (Handler,), {'mounts': mounts})
    with http.server.ThreadingHTTPServer(('127.0.0.1', o.port), functools.partial(handler, directory=str(ROOT))) as srv:
        url = f'http://127.0.0.1:{srv.server_port}/'
        print('단지 찾기    ', url)
        if o.site_dir:
            print('고른 자료    ', url + '?site=extra/site.json')
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
