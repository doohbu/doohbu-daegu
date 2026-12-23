"""2단계: 후보에 거르기를 걸어 새 이긴 카메라 판을 만든다. 사용: python -I cq_apply.py <자세> <판> <사진> <cand 폴더> <out.npy> [--rules 123] [--rmax 18]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cq import *
def pick(z, rules='123', rmax=18.):
    bad = (z['cam'] < 0) | (z['dist'] > rmax); bad |= ((z['flag'] & 1) > 0) if '1' in rules else False; bad |= ((z['flag'] & 2) > 0) if '2' in rules else False
    j = (~bad).argmax(1); ok = ~bad.all(1); ok &= ~z['near'] if '3' in rules else True; return j, ok
if __name__ == '__main__':
    s = Site(*sys.argv[1:4]); z = np.load(sys.argv[4] + '/cand.npz'); z = {k: z[k] for k in z.files}; ins = s.h['inside'].ravel()[z['idx']]; n = np.arange(len(ins))
    for R in ('', '1', '12', '3', '123'):
        for rm in (18., 8.): j, ok = pick(z, R, rm); print(f'규칙 {R or "없음":4s} 범위 {rm:4.0f} m: 단지 안 땅 칸 남음 {ok[ins].mean():.3f} · 카메라 바뀜 {(ok & (j > 0))[ins].mean():.3f}')
    j, ok = pick(z, arg('--rules', '123'), arg('--rmax', 18.)); w = np.full(s.NY * s.NX, -1, np.int16); w[z['idx'][ok]] = z['cam'][n[ok], j[ok]]; np.save(sys.argv[5], w.reshape(s.NY, s.NX))
    for k in sys.argv[6:]:
        if k.endswith('_key.npz'):
            q = np.load(k); J = json.load(open(k.replace('_key.npz', '.json').replace('/s', '/judge_s'))); L = q['idx']; pos = np.searchsorted(z['idx'], L); lab = np.where(np.isin(np.arange(160), J['wrong']), 'W', np.where(np.isin(np.arange(160), J['ambiguous']), 'A', 'O'))
            for R in ('1', '12', '3', '123'): j, ok = pick(z, R); st = np.where(~ok[pos], '비움', np.where(j[pos] > 0, '바뀜', '그대로')); print(R, {a: {b: int(((lab == a) & (st == b)).sum()) for b in ('그대로', '바뀜', '비움')} for a in 'WAO'})
            j, ok = pick(z, arg('--rules', '123')); st = np.where(~ok[pos], 2, (j[pos] > 0) * 1); print('바뀐 번호', ','.join(map(str, np.flatnonzero(st == 1)))); print('비운 번호', np.flatnonzero(st == 2).tolist())
