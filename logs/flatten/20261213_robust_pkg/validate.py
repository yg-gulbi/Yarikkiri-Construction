"""패키지 robust 계획(plan_sweep.plan_robust) 검증 — 실기와 같은 입력(27점 측정)으로.

지도: 연구 지도 12개 + 시나리오 100개 (20261213_method_cmp/scen100_maps.json).
계획: 27점 측정(잡음 0 과 0.3 mm) → build_sweeps(flat_planner robust / ot). 비교: 연구 local_강건 (참 1 mm 지도로 계획, plans_robust.json / scen100_plans.json).
평가: 참 지도에서 12가지 가정(δ×η) 평균 σ칸·최악·잃음 (method_cmp/robust.py run_model 과 같음).
시간: 처음 3개 지도는 혼자(병렬 없이) 계획 시간을 잼.
출력: runs.csv, summary.txt, run.log
실행: PYTHONPATH=../20261213_sim_study:../20261213_method_cmp:$PYTHONPATH python3 validate.py
"""
import csv
import json
import os
import random
import statistics as st
import time
from datetime import datetime
from multiprocessing import Pool

import methods as M0
import robust as R
import study
from paving_flatten.plan_sweep import build_sweeps
from paving_flatten.scraper_pick import PARAMS
from paving_flatten.surface_report import trap_mean

HERE = os.path.dirname(os.path.abspath(__file__))
MC = os.path.join(os.path.dirname(HERE), '20261213_method_cmp')
C = dict(PARAMS)


def evalp(g0, sw):
    Tw = st.mean(g0)
    ms = [R.run_model(g0, [dict(s) for s in sw], Tw, d, e)[0] for d, e in R.ENS]
    return dict(rob=st.mean(m['sd_grid'] for m in ms), worst=max(m['sd_grid'] for m in ms), lost=st.mean(m['lost'] for m in ms), n=len(sw))


def one(args):
    name, g0, ref = args
    out = []
    for sn in (0.0, 0.3):
        zs = study.measure(g0, sn, random.Random(7))
        for pl in ('robust', 'ot'):
            t = time.time()
            sw, _ = build_sweeps(study.XS, zs, trap_mean(study.XS, zs), dict(C, flat_planner=pl))
            dt = time.time() - t
            out.append(dict(map=name, method=f'pkg_{pl}', noise=sn, plan_s=round(dt, 2), **evalp(g0, sw)))
    out.append(dict(map=name, method='연구_local_강건(참지도)', noise=0.0, plan_s=None, **evalp(g0, ref)))
    return out


def main():
    t0 = time.time()
    log = open(os.path.join(HERE, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} validate start, robust iters {C['flat_robust_iters']} seed {C['flat_robust_seed']}, drag {C['flat_drag_mm']}\n")
    log.flush()
    try:
        maps = study.maps()
        refs = json.load(open(os.path.join(MC, 'plans_robust.json'), encoding='utf-8'))
        jobs = [(n, g, refs[n]['local_강건']) for n, g in maps.items()]
        sm = json.load(open(os.path.join(MC, 'scen100_maps.json'), encoding='utf-8'))
        sp = json.load(open(os.path.join(MC, 'scen100_plans.json'), encoding='utf-8'))
        jobs += [(n, g, sp[n]['local_강건']) for n, g in sm.items()]
        rows = []
        for j in jobs[:3]:   # 혼자 실행 시간
            r = one(j)
            rows += r
            log.write(f"  solo {j[0]}: " + ', '.join(f"{x['method']} n{x['noise']} {x['plan_s']}s" for x in r if x['plan_s'] is not None) + '\n')
            log.flush()
        with Pool(14) as p:
            for r in p.imap_unordered(one, jobs[3:]):
                rows += r
        keys = list(rows[0])
        with open(os.path.join(HERE, 'runs.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
        L = [f"# 패키지 robust 검증 ({datetime.now().isoformat(timespec='seconds')})", '',
             f'지도 {len(jobs)}개 (연구 12 + 시나리오 100). 계획 입력 = 27점 측정, 평가 = 참 지도 12가지 가정 평균. σ칸 mm.', '',
             '| 방법 | 측정 잡음 | 강건 σ 평균 | 최악 평균 | 잃음 | 쓸기 수 | 계획 s (혼자 3개) |', '|---|---|---|---|---|---|---|']
        for m, sn in [('pkg_robust', 0.0), ('pkg_robust', 0.3), ('pkg_ot', 0.0), ('pkg_ot', 0.3), ('연구_local_강건(참지도)', 0.0)]:
            r = [x for x in rows if x['method'] == m and x['noise'] == sn]
            solo = [x['plan_s'] for x in rows[:15] if x['method'] == m and x['noise'] == sn and x['plan_s'] is not None]
            L.append(f"| {m} | {sn} | {st.mean(x['rob'] for x in r):.2f} | {st.mean(x['worst'] for x in r):.2f} | {st.mean(x['lost'] for x in r):.0f} | "
                     f"{st.mean(x['n'] for x in r):.1f} | {st.mean(solo):.1f} |" if solo else
                     f"| {m} | {sn} | {st.mean(x['rob'] for x in r):.2f} | {st.mean(x['worst'] for x in r):.2f} | {st.mean(x['lost'] for x in r):.0f} | "
                     f"{st.mean(x['n'] for x in r):.1f} | - |")
        L += ['']
        for sn in (0.0, 0.3):
            d = []
            for n, _, _ in jobs:
                a = next(x['rob'] for x in rows if x['map'] == n and x['method'] == 'pkg_robust' and x['noise'] == sn)
                b = next(x['rob'] for x in rows if x['map'] == n and x['method'] == 'pkg_ot' and x['noise'] == sn)
                d.append(b - a)
            L.append(f"- 잡음 {sn}: pkg_ot − pkg_robust 평균 {st.mean(d):.2f}, 최소 {min(d):.2f}, 최대 {max(d):.2f}, robust 가 나쁜 지도 {sum(v < 0 for v in d)}개 / {len(d)}")
        open(os.path.join(HERE, 'summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
        print('\n'.join(L))
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} validate end {time.time() - t0:.0f}s\n")
        log.close()


if __name__ == '__main__':
    main()
