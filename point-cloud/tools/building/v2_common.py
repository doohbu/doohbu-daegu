"""공통 각(맞춤 쪽 모서리) ↔ 사진별 각(층 줄) 을 세 번 번갈아 푼다. v2_common.py <동> <입력 자세> <출력 자세 (.npz)>"""
import subprocess; from v1_lean import *; import sba
def rot(P, k, deg):
    c, t, n = side(k, 'S'); v = np.array([t[0], t[1], 0]) * math.radians(deg); A = sba.rodr(v); return {p: (*q[:4], RW(q) @ A) for p, q in P.items()}
def save(f, P): np.savez(f, ids=np.array(list(P)), pose=np.array([P[p][:4] for p in P], float), R=np.stack([P[p][4] for p in P]))
def curv(k, js, P, d0):
    L = np.array(sorted(json.load(open(js))['lines'])); L = L[(L > 5) & (L < 39)]; i = np.round((L - L[0]) / 2.66); f = np.polyfit(i, L, 2); p = f[1] + 2 * f[0] * i.mean(); a = f[0] / p ** 2; r = L - np.polyval(np.polyfit(i, L, 1), i); return a, p, r
if __name__ == '__main__':
    k, pin, pout = sys.argv[1:4]; E = json.load(open(f'../work/vedges_{k}.json')); E0 = [e for i, e in enumerate(E) if i % 2 == 0]; P = load_poses(pin); P = {p: (*q[:4], RW(q)) for p, q in P.items()}; tot = 0
    with ProcessPoolExecutor(NW) as ex:
        sg = solve(measure(k, rot(P, k, .5), E0, ex))[0] - solve(measure(k, P, E0, ex))[0]; print(k, '공통 0.5° 를 돌리면 L 이 %+.2f° 바뀐다' % sg, flush=True)
        for it in range(3):
            L = solve(measure(k, P, E0, ex))[0]; d = -L / (sg / .5); tot += d; P = rot(P, k, d); tmp = pout.replace('.npz', '_in.npz'); save(tmp, P); print(it, '맞춤 쪽 L %+.2f° → 공통 %+.2f° (누적 %+.2f°)' % (L, d, tot), flush=True); r = subprocess.run([sys.executable, '-W', 'ignore', 'x1_tilt.py', k, tmp, pout], capture_output=True, text=True); assert r.returncode == 0, r.stderr[-800:]; print('   ', r.stdout.strip().splitlines()[-2][:170], flush=True); P = load_poses(pout)
        M = measure(k, P, E, ex)
    table([m for m in M if m[1] % 2 == 0], f'{k} 맞춤 쪽'); o = table([m for m in M if m[1] % 2 == 1], f'{k} 확인 쪽')
    c, t, n = side(k, 'S'); d0 = np.median([e[1] for e in E]); D = np.array([np.array(P[m[0]][1:3]) @ n - c @ n - d0 for m in M]); far = np.median(D[D > np.median(D)])
    for nm, js in (('보정 전', pin.replace('.npz', '.json')), ('보정 뒤', pout.replace('.npz', '.json'))):
        if os.path.exists(js): a, p, r = curv(k, js, P, d0); print(k, nm, '층 줄 휨 %.5f /m, 간격 %.3f → 먼 사진 거리 %.0f m 에서 각 %+.2f° (모서리 식의 부호: + 면 높게 잼)' % (a, p, far, math.degrees(a * far)), '직선에서', np.round(r, 2).tolist())
    json.dump(dict(total_common_deg=tot, check={a: [b[0], list(b[1])] for a, b in o.items()}), open(f'../work/common_{k}.json', 'w'))
