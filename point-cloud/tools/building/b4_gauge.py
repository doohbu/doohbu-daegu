"""두 자세의 차: 닮음(방위 · 축척 · 이동) 과 남는 것. b4_gauge.py <기준> <대상> [고친 출력]  (고친 출력 = 대상을 기준 틀로 강체로 되돌린 것, 축척은 안 바꿈)"""
from clib import *
A, Bp = load_poses(sys.argv[1]), load_poses(sys.argv[2]); I = [p for p in Bp if p in A]; F_ = [p for p in I if not held(p)]
def fit(I):
    a, b = np.array([A[p][1:4] for p in I]), np.array([Bp[p][1:4] for p in I]); w = np.ones(len(I))
    for _ in range(20):
        ma, mb = (a * w[:, None]).sum(0) / w.sum(), (b * w[:, None]).sum(0) / w.sum(); x, y = (b - mb)[:, :2], (a - ma)[:, :2]; th = math.atan2((w * (x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0])).sum(), (w * (x * y).sum(1)).sum()); Q = np.array([[math.cos(th), -math.sin(th), 0], [math.sin(th), math.cos(th), 0], [0, 0, 1]]); s = (w * ((x @ Q[:2, :2].T) * y).sum(1)).sum() / (w * (x ** 2).sum(1)).sum(); e = (b - mb) @ Q.T + ma - a; w = 1 / (1 + (np.linalg.norm(e[:, :2], axis=1) / .15) ** 2)
    return th, s, Q, ma, mb, e
th, s, Q, ma, mb, e = fit(F_); print('잰 쪽', len(F_), '대상→기준: 방위 %.3f° 축척 %.4f 이동 %s' % (math.degrees(th), s, (ma - mb).round(2)), '남는 자리 중앙 %.3f m 90%% %.2f · 높이 %.3f' % (np.median(np.linalg.norm(e[:, :2], axis=1)), np.percentile(np.linalg.norm(e[:, :2], axis=1), 90), np.median(abs(e[:, 2]))))
d = [(Bp[p][0] - math.degrees(th) - A[p][0] + 180) % 360 - 180 for p in F_]; print('방위 남는 차 중앙 %.3f° |중앙| %.3f°' % (np.median(d), np.median(np.abs(d - np.median(d)))))
if len(sys.argv) > 3:
    ids = list(Bp); C = np.array([(np.array(Bp[p][1:4]) - mb) @ Q.T + ma for p in ids]); Rn = np.stack([RW(Bp[p]) @ Q.T for p in ids]); np.savez(sys.argv[3], ids=np.array(ids), pose=np.c_[[math.degrees(math.atan2(r[1, 0], r[1, 1])) for r in Rn], C], R=Rn)
