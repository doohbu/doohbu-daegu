"""203동 북쪽 다시 재기 공통. 판 = (이름, s0, s1, d). 잰 쪽 사진만 (held 는 확인용)"""
from e1_ortho import *
P = load_poses('../work/pose_203_t.npz'); c, t, n = side('203', 'N'); CAM = {p: (float((np.array(q[1:3]) - c) @ t), float((np.array(q[1:3]) - c) @ n)) for p, q in P.items()}
def cams(s0, s1, d, who='fit', lim=2., dmin=8, dmax=48):
    """판 가운데에서 본 비스듬함 한도 lim. → [(s, 거리, id)] s 차례"""
    m = (s0 + s1) / 2; return sorted((s, x - d, p) for p, (s, x) in CAM.items() if held(p) == (who == 'held') and dmin < x - d < dmax and max(0, s0 - s, s - s1) < lim * (x - d) and abs(s - m) < 2.6 * (x - d) + (s1 - s0) / 2)
def vis(S, d, p, L, R_):
    """이웃 판 모서리 L=(s,d) · R_=(s,d) 에 가리지 않는 열"""
    s, x = CAM[p]; ok = np.ones(len(S), bool)
    if L and L[1] > d and s < L[0] and x > L[1]: ok &= S > L[0] + (L[0] - s) * (L[1] - d) / (x - L[1]) + .1
    if R_ and R_[1] > d and s > R_[0] and x > R_[1]: ok &= S < R_[0] - (s - R_[0]) * (R_[1] - d) / (x - R_[1]) - .1
    return ok
def plane(S, Z, d): W = np.zeros((len(Z), len(S), 3)); W[..., :2] = c + t * S[None, :, None] + n * d; W[..., 2] = Z[:, None]; return W
