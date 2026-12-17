"""R3b 진단: y 쓸기 횟수를 늘리면 좌우가 어디까지 평평해지나, 가정(δ, η)별 (2026-12-15). 기록 r3_limit.log
x 로 같은 면 하나(구간 1곳). 사람이 정한 왕복(높은 쪽→낮은 쪽, 되돌아오기) × 높이 격자, 횟수마다 가장 좋은 높이."""
import numpy as np, datetime, itertools, os
from paving_flatten import plan_y as P, sweep_model2d as M
from paving_flatten.params import PARAMS as C
from paving_flatten.plan_sweep import ROBUST_ENS
f = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'r3_limit.log'), 'a')
def say(*a): print(*a); print(*a, file=f)
say('start', datetime.datetime.now().isoformat(timespec='seconds'))
P.TILES = (396,)
for nm, fn in (('기울기3.2', lambda i: .04 * (i - 40)), ('볼록2', lambda i: 2 * (1 - ((i - 40) / 40) ** 2) - 4 / 3), ('오목2', lambda i: 4 / 3 - 2 * (1 - ((i - 40) / 40) ** 2))):
    G = P.ensemble([[11 + fn(i)] * M.NX for i in range(M.NY)])
    for n, mg in ((2, .0), (4, .0), (8, .0)):
        sw, info = P.plan_y_level(G, C, max_n=n, min_gain=mg)
        g = G.copy()
        for s in sw: P.apply(g, s, 99., C, y_wall=True)
        l = P.level(g[:, :, P.ix(396) - 5:P.ix(396) + 5].transpose(0, 2, 1))
        pe = {e: round(float(np.mean([v for v, (_, q) in zip(l, ROBUST_ENS) if q == e])), 2) for e in (1., .5, .2)}
        pd = {d: round(float(np.mean([v for v, (q, _) in zip(l, ROBUST_ENS) if q == d])), 2) for d in (-.5, 0., .5, 1.)}
        say(nm, f'최대 {n}번 → {len(sw)}번', info[0]['level0'], '→', info[0]['level'], 'η별', pe, 'δ별', pd, [(s['y0'], s['y1'], round(s['z'] - 11, 1)) for s in sw])
say('end', datetime.datetime.now().isoformat(timespec='seconds'))
