"""STL 부피 중심(균일 밀도 가정)과 바닥 기준 높이. 2026-12-14"""
import struct, sys, time
import numpy as np
def load(p):
    b = open(p, 'rb').read()
    n = struct.unpack('<I', b[80:84])[0]
    if 84 + n * 50 == len(b):
        a = np.frombuffer(b[84:], dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', 9), ('a', '<u2')]), count=n)
        return a['v'].reshape(-1, 3, 3).astype(float)
    v = [list(map(float, l.split()[1:4])) for l in b.decode().splitlines() if l.strip().startswith('vertex')]
    return np.array(v).reshape(-1, 3, 3)
print('start', time.strftime('%F %T'))
for p in sys.argv[1:]:
    t = load(p); a, b, c = t[:, 0], t[:, 1], t[:, 2]
    vol = np.einsum('ij,ij->i', a, np.cross(b, c)) / 6.0
    V = vol.sum(); C = ((a + b + c) / 4.0 * vol[:, None]).sum(0) / V
    lo, hi = t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)
    print(p); print(f'  vol {V/1000:.2f} cm3  bbox min {lo.round(2)} max {hi.round(2)}')
    print(f'  centroid {C.round(2)}  centroid-min {(C-lo).round(2)}  max-centroid {(hi-C).round(2)}')
print('end', time.strftime('%F %T'))
