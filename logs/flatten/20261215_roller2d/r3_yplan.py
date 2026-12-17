"""R3: y 축 계획(plan_y) + x 축 계획(plan_robust) 순서 비교 (2026-12-15).

지도 maps2d.json 448개. 입력은 모두 롤러 3줄 + 끝점 (R2 의 B). 중간 재측정 없음: 뒤 단계 입력은 앞 단계의 예상 지도.
  X   : x 만 (R2 의 B 와 같은 계획 → 값이 R2 와 같아야 함)
  YX  : y → x  (y 목표 = 줄마다 x 평균 높이를 같게)
  XY  : x → y  (y 목표 = 면 전체 σ)
  XYX : x → y → x
평가: 참 2D 지도, 12가지 가정 평균 (R2 evaluate 와 같은 정의).
출력: r3_runs.csv, r3_summary.txt, r3.log. 실행: python3 r3_yplan.py [지도수]
"""
import csv
import json
import os
import statistics as st
import sys
import time
from datetime import datetime
from multiprocessing import Pool

os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np   # noqa: E402
from paving_flatten import plan_y as P   # noqa: E402
from paving_flatten import sweep_model2d as M   # noqa: E402
from paving_flatten.params import PARAMS   # noqa: E402
from paving_flatten.plan_sweep import build_sweeps   # noqa: E402
from paving_flatten.roller_plan import roller_surface, roller_to_xz   # noqa: E402
from paving_flatten.surface_report import trap_mean   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
C = dict(PARAMS)
X1 = [float(x) for x in range(M.WALL_X[0], M.WALL_X[1] + 1)]
VARS = ('X', 'YX', 'XY', 'XYX')


def xplan(xs, zs):
    sw, _ = build_sweeps(xs, zs, trap_mean(xs, zs), dict(C, flat_planner='robust'))
    return [dict(axis='x', x0=s['x0'], x1=s['x1'], z=s['z']) for s in sw]


def xplan_from(G):
    b = P.band(0.0)
    return xplan(X1, [float(v) for v in G[:, P.iy(b[0]):P.iy(b[-1]) + 1].mean((0, 1))])


def go(G, sw, T):
    for s in sw:
        P.apply(G, s, T, C)
    return G


def evaluate(H, sw):
    G, T = P.ensemble(H), float(np.mean(H))
    m0 = G[0, :, 10:296].mean()
    lost = sum((P.apply(G, s, T, C) for s in sw), np.zeros(len(P.D)))
    sd = P.flat2d(G)
    cut = G[:, :, 10:296]
    return dict(sd2d=sd.mean(), worst=sd.max(), cross=P.cross(G).mean(), lost=lost.mean() / M.BLADE_W, dmean=cut.mean() - m0,
                nx=sum(s['axis'] == 'x' for s in sw), ny=sum(s['axis'] == 'y' for s in sw))


def one(a):
    name, H = a
    m = M.measure(H)
    pts = [(x, max(7.2, z)) for x, z in m['points']]
    xs, zs, info = roller_to_xz(m['lanes'], pts)
    ends = [(x, z - info['offset']) for x, z in pts if not M.ROLLER_X[0] <= x <= M.ROLLER_X[1]]
    E = P.ensemble(P.map_from_lanes({y: roller_surface(c) for y, c in m['lanes'].items()}, ends))
    T = float(E[0].mean())
    t = [time.time()]
    x = xplan(xs, zs)
    t.append(time.time())
    y1, G1, _ = P.plan_y(E, T, C, P.cross)
    yx = y1 + xplan_from(G1) if y1 else x
    t.append(time.time())
    Gx = go(E.copy(), x, T)
    y2, G2, _ = P.plan_y(Gx, T, C, P.flat2d)
    t.append(time.time())
    xyx = x + y2 + (xplan_from(G2) if y2 else [])
    t.append(time.time())
    dt = [b - a for a, b in zip(t, t[1:])]
    sec = dict(X=dt[0], YX=dt[1], XY=dt[0] + dt[2], XYX=dt[0] + dt[2] + dt[3])
    nm, kd = name.split('|')
    return [dict(map=nm, kind=kd, var=v, plan_s=sec[v], **evaluate(H, sw)) for v, sw in zip(VARS, (x, yx, x + y2, xyx))], \
        {name: dict(zip(VARS, (x, yx, x + y2, xyx)))}


def main():
    nmap = int(sys.argv[1]) if len(sys.argv) > 1 else None
    sfx, t0 = '_test' if nmap else '', time.time()
    log = open(os.path.join(HERE, 'r3.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} r3 start nmap {nmap}, ens {P.ROBUST_ENS}, drag {C['flat_drag_mm']}, "
              f"Y_REACH {P.Y_REACH}, XC {P.XC_RANGE}, lanes {M.LANES}\n")
    log.flush()
    try:
        maps = list(json.load(open(os.path.join(HERE, 'maps2d.json'), encoding='utf-8')).items())
        if nmap:
            q = max(1, nmap // 4)
            keep = {i * (len(maps) // 4) // q for i in range(q)}
            maps = [v for i, v in enumerate(maps) if i // 4 in keep]
        rows, plans = [], {}
        with Pool(14) as p:
            for i, (r, pl) in enumerate(p.imap_unordered(one, maps), 1):
                rows += r
                plans.update(pl)
                if i % 20 == 0 or i == len(maps):
                    log.write(f"  {datetime.now():%H:%M:%S} {i}/{len(maps)}\n")
                    log.flush()
        json.dump(plans, open(os.path.join(HERE, f'r3_plans{sfx}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        with open(os.path.join(HERE, f'r3_runs{sfx}.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows({k: (round(float(v), 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
        base = {(r['map'], r['kind']): r['sd2d'] for r in rows if r['var'] == 'X'}
        L = [f"# R3 y 축 계획 ({datetime.now().isoformat(timespec='seconds')}), 지도 {len(maps)}개", '',
             '| 변형 | 순서 | σ 2D | 최악 | 줄 평균 차 σ | 잃음 | 평균 높이 변화 | x 쓸기 | y 쓸기 | 계획 s | x 만보다 나쁜 지도 |', '|' + '---|' * 11]
        for kd in ('flat', 'tilt', 'side', 'ridge', '전체'):
            for v in VARS:
                r = [x for x in rows if x['var'] == v and kd in (x['kind'], '전체')]
                a = {k: st.mean(float(x[k]) for x in r) for k in ('sd2d', 'worst', 'cross', 'lost', 'dmean', 'nx', 'ny', 'plan_s')}
                bad = sum(x['sd2d'] > base[(x['map'], x['kind'])] + 1e-6 for x in r)
                L.append(f"| {kd} | {v} | {a['sd2d']:.3f} | {a['worst']:.3f} | {a['cross']:.3f} | {a['lost']:.1f} | {a['dmean']:+.3f} | "
                         f"{a['nx']:.1f} | {a['ny']:.1f} | {a['plan_s']:.1f} | {bad}/{len(r)} |")
        txt = '\n'.join(L) + '\n'
        open(os.path.join(HERE, f'r3_summary{sfx}.txt'), 'w', encoding='utf-8').write(txt)
        print(txt)
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} r3 end {time.time() - t0:.0f}s\n")
        log.close()


if __name__ == '__main__':
    main()
