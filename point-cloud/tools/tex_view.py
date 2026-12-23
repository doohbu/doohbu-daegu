"""사진 입힌 덩어리 점검용 작은 뷰어 (127.0.0.1 전용, 내부 확인용). 메인 뷰어 8793 을 다시 띄우지 않고 시점을 시험한다.
사용: venv/bin/python -I tools/tex_view.py <glb> <views json> [--points <npz>] [--max-points 3000000] [--port 8795] [--env 1.0]
- views json: {"이름": [[카메라 x, y, z], [보는 곳 x, y, z]], …} (v5 지역 좌표 m). 이름마다 단추를 만든다.
- --points: P · C 를 담은 npz (예 work/viewer/mvs_all.npz). 땅 · 둘레를 함께 보려고 고르게 줄여 싣는다.
- --env: 환경 조명 세기 (viser 기본 1.0).
"""
import json, sys, time
import numpy as np
import viser

arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
glbp, vp = sys.argv[1], sys.argv[2]
port, env, mx = arg('--port', 8795), arg('--env', 1.0), arg('--max-points', 3000000)
views = json.load(open(vp))
srv = viser.ViserServer(host='127.0.0.1', port=port)
srv.scene.set_up_direction('+z')
srv.gui.configure_theme(dark_mode=False, show_logo=False, show_share_button=False)
srv.scene.configure_environment_map(environment_intensity=env)
srv.scene.add_glb('/mass', open(glbp, 'rb').read())
if '--points' in sys.argv:
    a = np.load(sys.argv[sys.argv.index('--points') + 1])
    k = np.sort(np.random.default_rng(0).choice(len(a['P']), min(mx, len(a['P'])), replace=False))
    srv.scene.add_point_cloud('/pts', a['P'][k], a['C'][k], point_size=0.06, precision='float32')


def goto(client, pos, look):
    client.camera.position = tuple(pos); client.camera.look_at = tuple(look); client.camera.up_direction = (0.0, 0.0, 1.0)


@srv.on_client_connect
def _(client):
    for nm, (pos, look) in views.items():
        client.gui.add_button(nm).on_click(lambda _, pos=pos, look=look: goto(client, pos, look))
    goto(client, *next(iter(views.values())))


print(f'점검 뷰어 준비: http://127.0.0.1:{port}', flush=True)
while True:
    time.sleep(3600)
