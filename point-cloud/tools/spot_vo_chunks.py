"""15-10절: 한 자리 둘레 파노라마 (여러 날짜) 를 VGGT-Ω 덩어리로 돌린다 — ffm_chunks.py 를 그대로 쓰고 덩어리 고르기만 바꾼다 (내부 전용).
사용자 "VGGT-omega로 자세 맞추고 DA3로 복원한 점을 정합해봐".
사용: venv-ff/bin/python -I tools/spot_vo_chunks.py <ffm_chunks.py 인자 그대로> [--min-sep 2.0]
덩어리 고르기 [규칙]
- 모든 파노라마가 한 번씩 씨앗이 된다 (ffm_chunks 의 씨앗 간격 고르기는 이 자리처럼 촘촘하면 파노라마 대부분이 덩어리 하나에만 든다).
- 씨앗에서 가까운 순서로 이웃을 넣되, 이미 넣은 파노라마와 --min-sep m 안이면 건너뛴다 (같은 자리 · 다른 날짜 사진만으로 덩어리가 차지 않게).
  그런 이웃이 모자라면 남은 가까운 순서로 채운다. 덩어리마다 --k 곳 (기본 4 = 48장, 전체 실행과 같다).
- 같은 덩어리는 한 번만 돌린다. 덩어리 목록은 ffm_chunks 와 같이 <out>/chunks.json 에 남는다.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

MINSEP = float(sys.argv[sys.argv.index('--min-sep') + 1]) if '--min-sep' in sys.argv else 2.0
if '--min-sep' in sys.argv:
    i = sys.argv.index('--min-sep'); del sys.argv[i:i + 2]
import ffm_chunks


def every_seed_chunks(sel, k, spacing):
    P = np.array([[s['x'], s['y']] for s in sel])
    out = []
    for i in range(len(sel)):
        d = np.linalg.norm(P - P[i], axis=1); order = np.argsort(d)
        mem = [i]
        for j in order:
            if len(mem) >= k:
                break
            if j in mem:
                continue
            if np.min(np.linalg.norm(P[mem] - P[j], axis=1)) >= MINSEP:
                mem.append(int(j))
        for j in order:
            if len(mem) >= k:
                break
            if j not in mem:
                mem.append(int(j))
        c = sorted(mem)
        if c not in out:
            out.append(c)
    print(f'덩어리 고르기: 모든 파노라마가 씨앗, 이웃 사이 최소 {MINSEP} m → 덩어리 {len(out)}개', flush=True)
    return out


ffm_chunks.make_chunks = every_seed_chunks
if __name__ == '__main__':
    ffm_chunks.main()
