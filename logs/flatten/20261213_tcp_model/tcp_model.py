"""RG2 URDF/메시로 장착면→손끝 깊이(폭별)와 스크래퍼 V5·롤러 V6 TCP 계산. 로봇 명령 없음."""
import struct, sys, datetime
from pathlib import Path
import numpy as np
def read_stl(p):
    d = Path(p).read_bytes()
    n = struct.unpack('<I', d[80:84])[0]
    a = np.frombuffer(d[84:84 + n * 50], dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]))
    return a['v'].reshape(-1, 3, 3).astype(float)
print('START', datetime.datetime.now().isoformat(timespec='seconds'))
root = Path.home() / 'ws_cobot_pjt/ws_dsr/src/onrobot-ros2/onrobot_rg_description/meshes/rg2/visual'
f = read_stl(root / 'inner_finger.stl') * 1000
yf, zt = f[:, :, 1].max(), f[:, :, 2].max()
b = read_stl(root / 'base_link.stl') * 1000
print('base_link z range (mount face = 0)', round(b[:, :, 2].min(), 3), round(b[:, :, 2].max(), 2))
L = np.hypot(39.592, 38.177)   # inner_finger_joint 오프셋 (xacro)
def depth(w):                  # RG2 장착면 → 손끝(손가락 최하단), 폭 w [mm]
    s = w / 2 + yf - 17.178
    return 125.797 + zt + np.sqrt(L * L - s * s)
for w in (0, 10, 19.6, 25, 30, 50, 80, 100):
    print(f'w {w:5.1f}  tip depth {depth(w):7.2f}')
d0, dg = depth(0), depth(19.6)
for name, b_tip in (('scraper V5', 35.0), ('roller V6', 75.0)):
    print(f'{name}: TCP Z = M + {dg + b_tip:.2f}  (= closed-tip + {dg + b_tip - d0:.2f})')
print('END', datetime.datetime.now().isoformat(timespec='seconds'))
