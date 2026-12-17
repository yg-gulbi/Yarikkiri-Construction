"""R3b 진단 2: (1) δ 를 알 때 y 정리 한계 (2) 낮은 쪽까지 x 쓸기로 모두 걷어 내는 방법 (2026-12-15). 기록 r3_limit2.log"""
import numpy as np, datetime, os
from paving_flatten import plan_y as P, sweep_model2d as M
from paving_flatten.params import PARAMS as C
f = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'r3_limit2.log'), 'a')
def say(*a): print(*a); print(*a, file=f)
say('start', datetime.datetime.now().isoformat(timespec='seconds'))
P.TILES = (396,); D0, E0 = P.D, P.ETA
sh = (('기울기3.2', lambda i: .04 * (i - 40)), ('기울기1.6', lambda i: .02 * (i - 40)), ('볼록2', lambda i: 2 * (1 - ((i - 40) / 40) ** 2) - 4 / 3), ('오목2', lambda i: 4 / 3 - 2 * (1 - ((i - 40) / 40) ** 2)))
for nm, fn in sh:
    H = [[11 + fn(i)] * M.NX for i in range(M.NY)]
    for lab, dd in (('지금 -0.5~1', (-.5, 0, .5, 1.)), ('±0.25', (-.25, 0, 0, .25)), ('정확히 앎', (0, 0, 0, 0))):
        P.D = np.repeat(np.array(dd, float), 3)
        sw, info = P.plan_y_level(P.ensemble(H), C, max_n=4, min_gain=.03)
        say(nm, 'δ', lab, info[0]['level0'], '→', info[0]['level'], [(s['y0'], s['y1'], round(s['z'] - 11, 1)) for s in sw])
    P.D = D0
    lo = min(r[0] for r in H[3:78])
    G = P.ensemble(H); v0 = G.mean((1, 2)); lost = 0
    for z in (lo + 1.5, lo + .7, lo, lo):
        lost = lost + P.apply(G, dict(axis='x', x0=361., x1=654., z=z), 99., C)
    b = G[:, 3:78, 30:260]
    say(nm, 'x 로 모두 걷기 4번: 폭 σ', round(float(b.std(1).mean()), 2), 'δ별', [round(float(b[k * 3:k * 3 + 3].std(1).mean()), 2) for k in range(4)], '평균 높이', round(float(b.mean() - np.mean(H)), 2), 'mm, 밖으로', round(float(lost.mean()) / 1000), 'cm3')
say('end', datetime.datetime.now().isoformat(timespec='seconds'))
