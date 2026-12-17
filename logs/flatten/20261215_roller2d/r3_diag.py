"""R3 진단: 전 구간(xc 4곳)을 한 묶음으로 y 쓸기 했을 때의 효과 (단일 쓸기 탐색이 못 찾는지 / 효과가 없는지). 기록: r3_diag.log"""
import json, datetime
import numpy as np
import r3_yplan as R
from paving_flatten import plan_y as P, sweep_model2d as M
out = open('r3_diag.log', 'a'); 
def say(*a):
    print(*a); print(*a, file=out)
say('start', datetime.datetime.now().isoformat(timespec='seconds'))
maps = json.load(open('maps2d.json')); plans = json.load(open('r3_plans_test.json'))
XC = (396, 470, 544, 618)
def dec(G):
    A = G[:, :, 10:296]; b = A[:, 3:78]
    return f"전체σ {A.reshape(12,-1).std(1).mean():.2f} 날폭안 {b.reshape(12,-1).std(1).mean():.2f} 줄평균차 {P.cross(G).mean():.2f} 벽옆줄 {(A[:, [0,1,2,78,79,80]].mean((1,2))-b.mean((1,2))).mean():+.2f}"
for n in plans:
    if n.endswith('flat') or n.endswith('side'): continue
    H = maps[n]; T = float(np.mean(H)); E = P.ensemble(H)
    Gx = R.go(E.copy(), plans[n]['X'], T)
    say(n, '| 처음', dec(E), '| x 뒤', dec(Gx))
    for lab, G0, goal in (('x뒤', Gx, P.flat2d), ('y먼저', E, P.cross)):
        b0 = goal(G0).mean(); best = []
        for ab in [((-35, 25),), ((35, -25),), ((-35, 0), (35, 0)), ((0, -35), (0, 35)), ((-35, 25), (35, -25)), ((-5, 35), (5, -35))]:
            for dz in (-0.5, 0, 0.5, 1, 1.5, 2, 3, 4.5):
                G = G0.copy(); L = 0
                for a, b in ab:
                    for xc in XC: L = L + P.apply(G, dict(axis='y', xc=xc, y0=a, y1=b, z=T + dz), T, R.C)
                best.append((goal(G).mean() + .005 * L.mean() / 75, goal(G).mean(), L.mean() / 75, ab, dz))
        best.sort(key=lambda v: v[0])
        say('  ', lab, f'지금 {b0:.3f} → 묶음 최선', [(round(v[0], 3), round(v[1], 3), round(v[2], 1), v[3], v[4]) for v in best[:2]])
say('end', datetime.datetime.now().isoformat(timespec='seconds'))
