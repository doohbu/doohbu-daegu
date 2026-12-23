"""회색 면 캐시: work/gray/<id>_<면>.npy (uint8 2048², 살짝 흐림). 메모리 맵으로 읽는다"""
from clib import *; import cv2; GD = WK + 'gray/'; os.makedirs(GD, exist_ok=True)
def make(p):
    for f in ('front', 'right', 'back', 'left', 'top'):
        q = f'{GD}{p}_{f}.npy'
        if not os.path.exists(q): np.save(q, cv2.GaussianBlur(cv2.imread(R + f'panos/{p}/{f}.jpg', 0), (0, 0), .8))
    return p
_M = {}
def get(p, f):
    if (p, f) not in _M: _M[p, f] = np.load(f'{GD}{p}_{f}.npy', mmap_mode='r') if f != 'bottom' else np.zeros((2048, 2048), np.uint8)
    return _M[p, f]
if __name__ == '__main__':
    import time; from concurrent.futures import ProcessPoolExecutor; t = time.time(); ids = [str(p) for p in np.load(sys.argv[1], allow_pickle=True)['ids']]
    with ProcessPoolExecutor(NW) as ex: n = len(list(ex.map(make, ids, chunksize=2)))
    print(n, '%.0f초' % (time.time() - t))
