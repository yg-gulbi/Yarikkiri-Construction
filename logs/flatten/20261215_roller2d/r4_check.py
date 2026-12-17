"""R4 검증: build_plan_roller 를 R3 에서 안 쓴 x 단면 28개(i%4==1) × tilt/side/ridge × 크기 1·2·3 + flat 28개 = 280개에서 x 만과 비교 (2026-12-15).
추가: R3 지도 12개에서 R3 YX 와 값이 같은지. 출력 r4_runs.csv, r4_summary.txt, r4.log"""
import csv, json, os, statistics as st, time
from datetime import datetime
from multiprocessing import Pool
import r3_scale as S, r3_yplan as R
from paving_flatten import sweep_model2d as M
from paving_flatten.roller_plan import build_plan_roller, roller_to_xz
HERE = R.HERE


def one(a):
    tag, name, H0, k = a
    H = (S.scaled(H0, k) if k else H0); H = H.tolist() if hasattr(H, 'tolist') else H
    m = M.measure(H)
    t = time.time(); sw, info = build_plan_roller(m['lanes'], m['points'], R.C); dt = time.time() - t
    xs, zs, _ = roller_to_xz(m['lanes'], [(x, max(7.2, z)) for x, z in m['points']])
    out = []
    for v, q in (('X', R.xplan(xs, zs)), ('R4', sw)):
        e = R.evaluate(H, q)
        out.append(dict(tag=tag, map=name.split('|')[0], kind=name.split('|')[1], k=k, var=v, plan_s=dt, J=S.J(e, q), **e))
    return out


if __name__ == '__main__':
    t0 = time.time(); log = open(os.path.join(HERE, 'r4.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} start ens {S.P.ROBUST_ENS} drag {R.C['flat_drag_mm']}\n"); log.flush()
    try:
        maps = list(json.load(open(os.path.join(HERE, 'maps2d.json'))).items())
        jobs = [('new', n, H, k) for i, (n, H) in enumerate(maps) if (i // 4) % 4 == 1 for k in ((0,) if n.endswith('flat') else (1, 2, 3))]
        jobs += [('same', n, H, 2) for i, (n, H) in enumerate(maps) if (i // 4) % 28 == 0 and not n.endswith('flat')]
        rows = []
        with Pool(14) as p:
            for i, r in enumerate(p.imap_unordered(one, jobs), 1):
                rows += r
                if i % 20 == 0 or i == len(jobs): log.write(f"  {datetime.now():%H:%M:%S} {i}/{len(jobs)}\n"); log.flush()
        with open(os.path.join(HERE, 'r4_runs.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader()
            w.writerows({k: round(float(v), 4) if isinstance(v, float) else v for k, v in r.items()} for r in rows)
        old = {(r['map'], r['kind'], int(r['k'])): float(r['sd2d']) for r in csv.DictReader(open(os.path.join(HERE, 'r3_scale.csv'))) if r['var'] == 'YX'}
        d = [abs(float(r['sd2d']) - old[(r['map'], r['kind'], r['k'])]) for r in rows if r['tag'] == 'same' and r['var'] == 'R4']
        L = [f'# R4 검증', f'R3 YX 와 같은지: {len(d)}개, 최대 차 {max(d):.5f}', '', '| 묶음 | n | σ x만 | σ R4 | 개선 | 표준오차(단면별) | 잃음 x만 | 잃음 R4 | y 쓴 지도 | 그중 나은 | y 쓸기(쓴 지도) | x 쓸기 | 계획 s |', '|' + '---|' * 13]
        N = [r for r in rows if r['tag'] == 'new']
        g = {}
        for r in N: g.setdefault((r['map'], r['kind'], r['k']), {})[r['var']] = r
        for lab, f in [('전체', lambda k: True), ('flat', lambda k: k[1] == 'flat')] + [(f'{kd} ×{q}', lambda k, kd=kd, q=q: k[1:] == (kd, q)) for kd in ('tilt', 'side', 'ridge') for q in (1, 2, 3)]:
            v = {k: x for k, x in g.items() if f(k)}
            by = {}
            for k, x in v.items(): by.setdefault(k[0], []).append(x['X']['sd2d'] - x['R4']['sd2d'])
            m = [st.mean(x) for x in by.values()]; u = [x for x in v.values() if x['R4']['ny']]
            a = lambda q, w: st.mean(float(x[w][q]) for x in v.values())
            L.append(f"| {lab} | {len(v)} | {a('sd2d','X'):.3f} | {a('sd2d','R4'):.3f} | {st.mean(m):+.3f} | {st.stdev(m)/len(m)**.5:.3f} | {a('lost','X'):.1f} | {a('lost','R4'):.1f} | {len(u)} | "
                     f"{sum(x['R4']['sd2d'] < x['X']['sd2d'] for x in u)} | {st.mean(x['R4']['ny'] for x in u) if u else 0:.1f} | {a('nx','R4'):.1f} | {a('plan_s','R4'):.1f} |")
        open(os.path.join(HERE, 'r4_summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n'); print('\n'.join(L))
    except Exception as e:
        log.write(f'  ERROR {e!r}\n'); raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} end {time.time() - t0:.0f}s\n"); log.close()
