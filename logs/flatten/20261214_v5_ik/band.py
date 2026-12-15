"""옛 Fx 계단 구간(x 558~574, 옛 TCP)을 q3 범위로 바꾸고, V5 TCP 에서 같은 q3 범위의 x 를 구함. 2026-12-14"""
import json, time
import numpy as np
import ik_v5_lib as K
LOG = open('run.log', 'a')
def L(s): print(s); LOG.write(s + '\n'); LOG.flush()
L(f'start band {time.strftime("%F %T")}')
old = json.load(open('../20261213_112703_ikin_check/summary.json'))
for z in (21.2, 10.2):
    r = sorted([(o['x'], o['q'][2]) for o in old['res'] if o['z'] == z])
    xs, q3 = zip(*r)
    lo, hi = np.interp(574, xs, q3), np.interp(558, xs, q3)
    L(f'옛 TCP z {z}: x 574 → q3 {lo:.2f}, x 558 → q3 {hi:.2f}')
new = json.load(open('summary.json'))['out']
for z in (21.2, 10.2):
    r = sorted([(o['x'], o['q'][2]) for o in new if o['name'] == 'path' and o['z'] == z])
    xs, q3 = zip(*r)
    fine = np.arange(355, 665.01, 0.5); qq = np.interp(fine, xs, q3)
    for a, b in ((53.6, 57.9), (57.47, 57.75)):
        sel = fine[(qq >= a) & (qq <= b)]
        L(f'V5 z {z}: q3 {a}~{b} → x {sel.min():.1f}~{sel.max():.1f}')
L(f'end band {time.strftime("%F %T")}')
