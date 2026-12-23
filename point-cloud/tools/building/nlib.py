"""뒷면 재기 공통 (환경 변수 K 동, FC 면, BADP 가려진 사진 머리). 판 = (이름, s0, s1, d). 잰 쪽 사진만 (held 는 확인용)"""
from e1_ortho import *
K = os.environ.get('K', '203'); FC = os.environ.get('FC', 'N'); BADP = tuple(x for x in os.environ.get('BADP', '').split(',') if x); P = load_poses(os.environ.get('PF') or f'../work/pose_{K if K != "203" else "203_t"}.npz'); c, t, n = side(K, FC); CAM = {p: (float((np.array(q[1:3]) - c) @ t), float((np.array(q[1:3]) - c) @ n)) for p, q in P.items()}
ok_ = lambda p: not (K == '205' and FC == 'N' and CAM[p][0] < -38) and not (K == '203' and FC == 'N' and (CAM[p][0] < -60 or p.startswith('zP45'))) and not (BADP and p.startswith(BADP))
def cams(s0, s1, d, who='fit', lim=2., dmin=8, dmax=float(os.environ.get('DMAX', '48'))):
    """판 가운데에서 본 비스듬함 한도 lim. → [(s, 거리, id)] s 차례"""
    m = (s0 + s1) / 2; br = K == '208' and FC == 'N' and m > 0 and not os.environ.get('NOBR')      # 208동 오른쪽 절반: 왼쪽 줄 사진은 나무, 오른쪽 먼 줄은 다른 벽 (figs/back208/g1 · e)
    return sorted((s, x - d, p) for p, (s, x) in CAM.items() if ok_(p) and not (br and p[:4] in ('cvrh', 'nGoz', 'MT35', 'Ick1', 'jU62', 'fQZX', 'WYd3', 'fwLY')) and held(p) == (who == 'held') and dmin < x - d < dmax and max(0, s0 - s, s - s1) < lim * (x - d) and abs(s - m) < 2.6 * (x - d) + (s1 - s0) / 2)
def vis(S, d, p, L, R_):
    """이웃 판 모서리 L=(s,d) · R_=(s,d) 에 가리지 않는 열"""
    s, x = CAM[p]; ok = np.ones(len(S), bool)
    if L and L[1] > d and s < L[0] and x > L[1]: ok &= S > L[0] + (L[0] - s) * (L[1] - d) / (x - L[1]) + .1
    if R_ and R_[1] > d and s > R_[0] and x > R_[1]: ok &= S < R_[0] - (s - R_[0]) * (R_[1] - d) / (x - R_[1]) - .1
    return ok
def plane(S, Z, d): W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; return W
