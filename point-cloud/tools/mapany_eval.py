"""MapAnything 시험 평가: 덩어리 결과 폴더마다 같은 잣대로 잰다 (VGGT 기준 폴더도 함께).

사용: ~/apt-recon/venv/bin/python -I mapany_eval.py <out.json> <폴더:이름> [<폴더:이름> ...]
1. 폴더에 align_raw.json · fused_raw.npz 가 없으면 vggt_align.py 를 같은 파이썬으로 부른다 (기본값: conf-q 0.5 · stride 3 · max-depth 120).
   vggt_align 은 덩어리마다 GPS · 중력 · 땅으로 맞춘다. 모든 판을 같은 맞춤으로 잰다.
2. 덩어리 지표 (summ_align.py 와 같은 정의): GPS 차 · 한 파노라마 뷰 중심 퍼짐 · 뷰 회전 오차 · 좋은 덩어리 (GPS 차 < 2 m, 회전 최대 < 15°) ·
   덩어리 사이 같은 파노라마 중심 차 · 축척 (m/단위, 미터 출력이면 1 가까이) · 예측 화각 (참값 90°) · 덩어리당 시간 · 최대 GPU.
   자세 사전값을 넣은 판은 GPS 차 · 회전 오차가 입력을 따라가므로 독립 지표가 아니다.
3. MVS 대조 (10절 MVS, work/mvs_test/mvs_for_check.npz, 80만 점, COLMAP 자세): 점을 MVS 상자 (±1 m) 로 자른 뒤
   정확도 = 우리 점 → 가장 가까운 MVS 점 거리 (중앙값, 0.5 · 1 m 안 비율), 완전도 = MVS 점 → 가장 가까운 우리 점 (0.5 · 1 m 안 비율).
4. 벽: facade_check.py 로 벽마다 입면 자리 (V-World 윤곽 기준) → MVS 벽 (figs/test_mvs_facade.json) 과 같은 벽끼리 |차| 중앙값 · 1 m 안 비율.
결과: <out.json> 과 표준 출력의 마크다운 표.
"""
import json, os, subprocess, sys
import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable
V5 = os.path.join(ROOT, 'work', 'v5_scene.npz')
MVS = os.path.join(ROOT, 'work', 'mvs_test', 'mvs_for_check.npz')
WALL_REF = os.path.join(ROOT, 'figs', 'test_mvs_facade.json')
OUTL = os.path.join(ROOT, 'work', 'vworld_outlines.json')
SCENE = os.path.expanduser('~/lightlab/runs/apt-recon/cheongnim-hyundai/v5/work/scene.json')
MAXP = 2_000_000


def chunk_stats(d):
    a = json.load(open(os.path.join(d, 'align_raw.json'))); ch = a['chunks']
    med = lambda k, s='median': float(np.median([c[k][s] for c in ch]))
    good = sum(1 for c in ch if c['gps_res_m']['median'] < 2 and c['rig_rot_err_deg']['max'] < 15)
    sc = np.array([c['scale_m_per_unit'] for c in ch], float)
    fov = [c['fov_pred_deg']['median'] if isinstance(c['fov_pred_deg'], dict) else c['fov_pred_deg'] for c in ch]
    return {'chunks': len(ch), 'good_chunks': good,
            'gps_res_median_m': round(med('gps_res_m'), 2),
            'rig_center_spread_m': round(med('rig_center_spread_m'), 2),
            'rig_rot_err_median_deg': round(med('rig_rot_err_deg'), 2),
            'rig_rot_err_max_deg': round(float(max(c['rig_rot_err_deg']['max'] for c in ch)), 1),
            'between_chunks_center_diff_m': a.get('between_chunks_center_diff_m'),
            'scale_m_per_unit_median': round(float(np.median(sc)), 3),
            'scale_iqr': [round(float(x), 3) for x in np.percentile(sc, [25, 75])],
            'fov_pred_median_deg': round(float(np.median(fov)), 1),
            'seconds_per_chunk': round(float(np.median([c['seconds'] for c in ch])), 1),
            'peak_gib': round(float(max(c['peak_gib'] for c in ch)), 2)}


def mvs_compare(P, M):
    lo = M.min(0) - 1; hi = M.max(0) + 1
    P = P[np.all((P >= lo) & (P <= hi), axis=1)]
    rng = np.random.default_rng(0)
    if len(P) > MAXP:
        P = P[rng.choice(len(P), MAXP, replace=False)]
    if len(P) == 0:
        return {'points_in_box': 0}
    d_acc, _ = cKDTree(M).query(P, k=1, workers=8)
    d_cmp, _ = cKDTree(P).query(M, k=1, workers=8)
    near = d_acc[d_acc < 3.0]       # MVS 가 덮은 면 가까이의 점만 (MVS 가 비운 땅 · 나무 · 먼 곳 점은 뺀다)
    return {'points_in_box': int(len(P)),
            'acc_median_m': round(float(np.median(d_acc)), 3),
            'acc_near3m_median_m': round(float(np.median(near)), 3) if len(near) else None, 'near3m_share': round(float(len(near) / len(d_acc)), 3),
            'acc_within_0.5m': round(float((d_acc <= 0.5).mean()), 3), 'acc_within_1m': round(float((d_acc <= 1.0).mean()), 3),
            'cmp_within_0.5m': round(float((d_cmp <= 0.5).mean()), 3), 'cmp_within_1m': round(float((d_cmp <= 1.0).mean()), 3)}


def walls(fused, name, outdir):
    pre = os.path.join(outdir, f'{name}_facade')
    if not os.path.exists(pre + '.json'):
        subprocess.run([PY, '-I', os.path.join(HERE, 'facade_check.py'), fused, OUTL, SCENE, pre, '--title', name,
                        '--max-points', '4000000'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    A = json.load(open(pre + '.json')); B = json.load(open(WALL_REF))
    ib = {(s['tower'], tuple(s['mid'])): s for s in B['segments']}
    pairs = [(s['offset_m'], ib[(s['tower'], tuple(s['mid']))]['offset_m']) for s in A['segments']
             if (s['tower'], tuple(s['mid'])) in ib and not s['tower'].startswith('S')]
    if not pairs:
        return {'common_walls': 0}
    d = np.array([p[0] - p[1] for p in pairs])
    return {'common_walls': len(pairs), 'abs_diff_median_m': round(float(np.median(np.abs(d))), 2),
            'within_1m': round(float((np.abs(d) <= 1).mean()), 3), 'signed_median_m': round(float(np.median(d)), 2)}


def main():
    out = sys.argv[1]
    runs = [x.rsplit(':', 1) for x in sys.argv[2:]]
    outdir = os.path.join(os.path.dirname(os.path.abspath(out)), 'eval')
    os.makedirs(outdir, exist_ok=True)
    M = np.load(MVS)['P'].astype(np.float64)
    res = {}
    for d, name in runs:
        if not os.path.exists(os.path.join(d, 'align_raw.json')):
            r = subprocess.run([PY, '-I', os.path.join(HERE, 'vggt_align.py'), d, V5], capture_output=True, text=True)
            open(os.path.join(d, 'align.out'), 'w').write(r.stdout + r.stderr)
            if r.returncode != 0:
                res[name] = {'error': 'vggt_align 실패', 'tail': (r.stdout + r.stderr)[-500:]}
                print(name, '맞춤 실패', flush=True); continue
        fused = os.path.join(d, 'fused_raw.npz')
        P = np.load(fused)['P'].astype(np.float64)
        res[name] = {'folder': d, 'points': int(len(P)), **chunk_stats(d), 'mvs': mvs_compare(P, M), 'walls': walls(fused, name, outdir)}
        print(name, json.dumps(res[name], ensure_ascii=False), flush=True)
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
    cols = [('좋은 덩어리', lambda r: f"{r['good_chunks']}/{r['chunks']}"), ('GPS 차 m', lambda r: r['gps_res_median_m']),
            ('중심 퍼짐 m', lambda r: r['rig_center_spread_m']), ('회전 오차 °', lambda r: f"{r['rig_rot_err_median_deg']} (최대 {r['rig_rot_err_max_deg']})"),
            ('덩어리 사이 m', lambda r: f"{r['between_chunks_center_diff_m'].get('median')} (최대 {r['between_chunks_center_diff_m'].get('max')})"),
            ('축척 m/단위', lambda r: r['scale_m_per_unit_median']), ('화각 °', lambda r: r['fov_pred_median_deg']),
            ('MVS 정확도 중앙 m', lambda r: r['mvs'].get('acc_median_m')), ('MVS 3 m 안 중앙 m', lambda r: r['mvs'].get('acc_near3m_median_m')),
            ('MVS 1 m 안', lambda r: r['mvs'].get('acc_within_1m')),
            ('MVS 완전도 1 m', lambda r: r['mvs'].get('cmp_within_1m')),
            ('벽 |차| m (벽 수)', lambda r: f"{r['walls'].get('abs_diff_median_m')} ({r['walls'].get('common_walls')})"),
            ('덩어리당 초', lambda r: r['seconds_per_chunk']), ('최대 GPU GiB', lambda r: r['peak_gib'])]
    print('\n| 판 | ' + ' | '.join(c for c, _ in cols) + ' |')
    print('|---|' + '---|' * len(cols))
    for name, r in res.items():
        if 'error' in r:
            print(f'| {name} | 실패 |'); continue
        print(f'| {name} | ' + ' | '.join(str(f(r)) for _, f in cols) + ' |')


if __name__ == '__main__':
    main()
