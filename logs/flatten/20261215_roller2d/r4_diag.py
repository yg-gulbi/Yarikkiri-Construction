"""R4 실패 진단: 좌우 차 4 mm 지도에서 y 쓸기를 하나씩 적용하며 예상 좌우 차·평탄도·잃은 양을 출력"""
import sys; from datetime import datetime
sys.path.insert(0, sys.argv[1])
import numpy as np
import test_plan_y as T
from paving_flatten import plan_y as P, sweep_model2d as M
from paving_flatten.roller_plan import build_plan_roller, roller_surface, roller_to_xz
print('start', datetime.now().isoformat(timespec='seconds'))
c = dict(T.PARAMS, flat_robust_iters=100)
prof = [11 + 1.5 * np.sin(j / 40.0) for j in range(M.NX)]
m = M.measure([[v + 0.05 * (i - 40) for v in prof] for i in range(M.NY)])
sw, info = build_plan_roller(m['lanes'], m['points'], c)
print(info['y'])
_, _, inf = roller_to_xz(m['lanes'], m['points'])
G = P.ensemble(P.map_from_lanes({y: roller_surface(q) for y, q in m['lanes'].items()}, [(x, z - inf['offset']) for x, z in m['points'] if not M.ROLLER_X[0] <= x <= M.ROLLER_X[1]]))
T0 = float(G[0].mean())
def st(G):
    w = G.mean((0, 2))
    return f"좌우 단면 y-35/-15/0/15/35: {[round(float(w[P.iy(y)]), 2) for y in (-35, -15, 0, 15, 35)]}  좌우σ {P.cross(G).mean():.3f}  전체σ {P.flat2d(G).mean():.3f}"
print('목표', round(T0, 2)); print('처음', st(G))
ys = [s for s in sw if s['axis'] == 'y']
for s in ys:
    lost = P.apply(G, s, T0, c); print(s['label'], st(G), f"잃음 {lost.mean()/1000:.2f} cm3")
for drop in range(len(ys)):
    G = P.ensemble(P.map_from_lanes({y: roller_surface(q) for y, q in m['lanes'].items()}, [(x, z - inf['offset']) for x, z in m['points'] if not M.ROLLER_X[0] <= x <= M.ROLLER_X[1]]))
    for k, s in enumerate(ys):
        if k != drop: P.apply(G, s, T0, c)
    print('빼면', ys[drop]['label'], st(G))
print('end', datetime.now().isoformat(timespec='seconds'))
