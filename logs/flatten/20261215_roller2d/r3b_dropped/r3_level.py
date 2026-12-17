"""R3b: y 는 좌우 평평하게만 (plan_y_level) (2026-12-15, 사용자 "y는 평평하게만 하는 목적, 낮더라도").
지도: r3_scale 과 같은 크기 1·2·3배 × tilt/side/ridge. set=dev 는 x 단면 8개(i%16==0), set=new 는 안 써 본 28개(i%4==1).
방식 X / OLD(plan_y 이전 목표 → x) / NEW(plan_y_level → x). 평가는 모두 옆벽이 모래를 막는 모델(y 쓸기만).
lr = 롤러 줄 ±25 추정 차, side0/side1/side2 = 참 지도 좌우(±25 ±5 mm) 평균 차: 처음/y 뒤/끝. crossy = y 뒤 x 마다 폭 방향 σ 평균.
출력 r3_level_<set>.csv, _summary.txt, r3_level.log. 실행 python3 r3_level.py dev|new"""
import csv, json, os, statistics as st, sys, time
from datetime import datetime
from multiprocessing import Pool
import r3_scale as S, r3_yplan as R
import numpy as np
from paving_flatten import plan_y as P, sweep_model2d as M
from paving_flatten.roller_plan import roller_surface, roller_to_xz
HERE = R.HERE
side = lambda G: abs(float((G[:, P.iy(20):P.iy(30) + 1, 30:276].mean() - G[:, P.iy(-30):P.iy(-20) + 1, 30:276].mean())))
cr = lambda G: float(G[:, 3:78, 10:296].std(1).mean())


def one(a):
    name, H0, k = a
    H = S.scaled(H0, k)
    m = M.measure(H.tolist())
    pts = [(x, max(7.2, z)) for x, z in m['points']]
    xs, zs, info = roller_to_xz(m['lanes'], pts)
    s = {y: np.array([z for _, z in roller_surface(c)]) for y, c in m['lanes'].items()}
    E = P.ensemble(P.map_from_lanes({y: roller_surface(c) for y, c in m['lanes'].items()}, [(x, z - info['offset']) for x, z in pts if not 385 <= x <= 630]))
    T = float(E[0].mean())
    x = R.xplan(xs, zs)
    old = P.plan_y(E, T, R.C, P.cross)[0]
    t = time.time(); new = P.plan_y_level(E, R.C)[0]; ty = time.time() - t
    out = []
    for v, ys in (('X', []), ('OLD', old), ('NEW', new)):
        Ge = E.copy()
        for q in ys: P.apply(Ge, q, 99.0, R.C, y_wall=True)
        xp = R.xplan_from(Ge) if ys else x
        G, Tt = P.ensemble(H), float(H.mean()); m0 = G[0, :, 10:296].mean(); s0, c0 = side(G), cr(G)
        ly = sum((P.apply(G, q, 99.0, R.C, y_wall=True) for q in ys), np.zeros(12)).mean() / 75
        s1, c1, my = side(G), cr(G), G[:, :, 10:296].mean() - m0
        lx = sum((P.apply(G, q, Tt, R.C) for q in xp), np.zeros(12)).mean() / 75
        out.append(dict(map=name.split('|')[0], kind=name.split('|')[1], k=k, var=v, lr=abs(float((s[25.0] - s[-25.0]).mean())), sd2d=P.flat2d(G).mean(), worst=P.flat2d(G).max(),
                        side0=s0, side1=s1, side2=side(G), cross0=c0, crossy=c1, crossend=cr(G), lost_y=ly, lost_x=lx, dmean=G[:, :, 10:296].mean() - m0, ny=len(ys), nx=len(xp), plan_y_s=ty))
    return out


if __name__ == '__main__':
    which, t0 = sys.argv[1], time.time()
    log = open(os.path.join(HERE, 'r3_level.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} start {which} ens {P.ROBUST_ENS}\n"); log.flush()
    try:
        maps = list(json.load(open(os.path.join(HERE, 'maps2d.json'))).items())
        use = (lambda i: i % 16 == 0) if which == 'dev' else (lambda i: i % 4 == 1)
        jobs = [(n, H, k) for i, (n, H) in enumerate(maps) if use(i // 4) and not n.endswith('flat') for k in (1, 2, 3)]
        rows = []
        with Pool(14) as p:
            for i, r in enumerate(p.imap_unordered(one, jobs), 1):
                rows += r
                if i % 20 == 0 or i == len(jobs): log.write(f"  {datetime.now():%H:%M:%S} {i}/{len(jobs)}\n"); log.flush()
        with open(os.path.join(HERE, f'r3_level_{which}.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader()
            w.writerows({k: round(float(v), 4) if isinstance(v, float) else v for k, v in r.items()} for r in rows)
        K = ('sd2d', 'worst', 'side0', 'side1', 'side2', 'cross0', 'crossy', 'crossend', 'lost_y', 'lost_x', 'dmean', 'ny', 'nx', 'plan_y_s')
        L = [f'# R3b {which} {len(jobs)}개', '| 묶음 | 방식 | n | ' + ' | '.join(K) + ' | X보다 나은 |', '|' + '---|' * (len(K) + 4)]
        base = {(r['map'], r['kind'], r['k']): r['sd2d'] for r in rows if r['var'] == 'X'}
        groups = [('전체', lambda r: True)] + [(kd, lambda r, kd=kd: r['kind'] == kd) for kd in ('tilt', 'side', 'ridge')] + \
                 [(f'lr {a}~{b}', lambda r, a=a, b=b: a <= r['lr'] < b) for a, b in ((0, .5), (.5, 1), (1, 1.5), (1.5, 2.5), (2.5, 9))]
        for g, f in groups:
            for v in ('X', 'OLD', 'NEW'):
                q = [r for r in rows if r['var'] == v and f(r)]
                if q: L.append(f"| {g} | {v} | {len(q)} | " + ' | '.join(f"{st.mean(float(r[k]) for r in q):.2f}" for k in K) + f" | {sum(r['sd2d'] < base[(r['map'], r['kind'], r['k'])] - 1e-9 for r in q)} |")
        open(os.path.join(HERE, f'r3_level_{which}_summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n'); print('\n'.join(L))
    except Exception as e:
        log.write(f'  ERROR {e!r}\n'); raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} end {time.time() - t0:.0f}s\n"); log.close()
