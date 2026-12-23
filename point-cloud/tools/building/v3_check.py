from v1_lean import *
if __name__ == '__main__':
    for k in ('205', '203', '208'):
        E = json.load(open(f'../work/vedges_{k}.json')); P = load_poses(f'../work/pose_{k}_v.npz')
        with ProcessPoolExecutor(NW) as ex: M = [m for m in measure(k, P, E, ex) if m[1] % 2]
        for sd in (300, 4000): r = solve(M, 4, sd); print(k, '확인 쪽 L %.4f° 95%% %.4f … %.4f (뽑기 %d)' % (r[0], *r[1], sd), flush=True)
