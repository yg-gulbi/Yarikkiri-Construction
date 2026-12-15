"""local_강건 탐색 1500회를 그대로 재현하며 매 단계를 기록 (설명 페이지 local_explainer/ 용).

robust.local_r 와 같은 코드·seed·출발 계획(plans.json 의 6개). 끝 계획이 plans_robust.json 의 local_강건 과 같은지 확인.
출력: local_explainer/trace.json, run.log
실행: PYTHONPATH=../20261213_sim_study:.:$PYTHONPATH python3 trace_local.py
"""
import json
import os
import random
import statistics as st
import time
from datetime import datetime

import methods as M0
import robust as R

HERE = M0.HERE
MAPS = ['실측_155043', '더미2_골1', '한쪽에몰림']
STEP = 3
X0 = M0.WALL_X[0]


def ds(g):
    return [round(g[i], 2) for i in range(0, len(g), STEP)]


def evalp(g0, sw, Tw, prof=False):
    out = []
    for d, e in R.ENS:
        m, g = R.run_model(g0, sw, Tw, d, e)
        r = dict(sd=round(m['sd_grid'], 3), lost=round(m['lost'], 1), J=round(m['J'], 4))
        if prof:
            r['g'] = ds(g)
        out.append(r)
    return out


def short(sw):
    return [[s['x0'], s['x1'], round(s['cut'], 3)] for s in sw]


def trace(name, g0, seeds_d, iters=1500, seed=0):
    Tw = st.mean(g0)
    seeds = list(seeds_d.values())
    js = {k: round(R.rscore(g0, v, Tw), 4) for k, v in seeds_d.items()}
    rnd = random.Random(seed)
    cur = [dict(s) for s in min(seeds, key=lambda sw: R.rscore(g0, sw, Tw))]
    cj = R.rscore(g0, cur, Tw)
    start = min(js, key=js.get)
    acc = [dict(it=0, plan=short(cur), J=round(cj, 4), models=evalp(g0, cur, Tw, True))]
    steps = []
    for it in range(1, iters + 1):
        sw = [dict(s) for s in cur]
        op = rnd.random()
        rec = dict(it=it)
        if op < 0.5 and sw:
            i = rnd.randrange(len(sw))
            s = sw[i]
            key = rnd.choice(('x0', 'x1'))
            dv = rnd.choice((-20, -10, -5, 5, 10, 20))
            s[key] = float(min(max(s[key] + dv, M0.XN), M0.XF))
            rec.update(op='move', k=i, key=key, dv=dv)
            if abs(s['x1'] - s['x0']) < 20:
                rec['skip'] = 1
                steps.append(rec)
                continue
        elif op < 0.65 and sw:
            i = rnd.randrange(len(sw))
            s = sw[i]
            s.update(M0.sweep(s['x0'], s['x1'], Tw if s['cut'] > Tw + 0.5 else Tw + 1.0))
            rec.update(op='height', k=i)
        elif op < 0.8 and sw:
            i = rnd.randrange(len(sw))
            sw.pop(i)
            rec.update(op='remove', k=i)
        elif len(sw) < M0.MAX_N + 2:
            a, b = rnd.sample(M0.POS, 2)
            if abs(a - b) < 20:
                rec.update(op='add', skip=1)
                steps.append(rec)
                continue
            i = rnd.randrange(len(sw) + 1)
            sw.insert(i, M0.sweep(a, b, Tw + rnd.choice((0.0, 1.0))))
            rec.update(op='add', k=i)
        else:
            rec.update(op='full', skip=1)
            steps.append(rec)
            continue
        j = R.rscore(g0, sw, Tw)
        rec.update(J=round(j, 4), plan=short(sw))
        if j < cj:
            cur, cj = sw, j
            rec['ok'] = 1
            acc.append(dict(it=it, plan=short(cur), J=round(cj, 4), models=evalp(g0, cur, Tw, True)))
        steps.append(rec)
    loc = seeds_d['local']
    return dict(name=name, Tw=round(Tw, 3), g0=ds(g0), seedJ=js, start=start, acc=acc, steps=steps,
                local=dict(plan=short(loc), J=round(R.rscore(g0, loc, Tw), 4), models=evalp(g0, loc, Tw, True))), cur


def main():
    t0 = time.time()
    log = open(os.path.join(HERE, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} trace_local start, maps {MAPS}\n")
    try:
        plans = json.load(open(os.path.join(HERE, 'plans.json'), encoding='utf-8'))
        ref = json.load(open(os.path.join(HERE, 'plans_robust.json'), encoding='utf-8'))
        maps = M0.study.maps()
        out = dict(ens=R.ENS, x0=X0, step=STEP, floor=M0.study.FLOOR, wall=list(M0.WALL_X), lo=365, hi=650,
                   wJ=dict(lost=0.005, time=0.0005), maps=[])
        for n in MAPS:
            tr, cur = trace(n, maps[n], plans[n])
            same = short(cur) == short(ref[n]['local_강건'])
            log.write(f"  {n}: 채택 {len(tr['acc']) - 1}, J {tr['acc'][0]['J']} -> {tr['acc'][-1]['J']}, plans_robust 와 같음 {same}\n")
            print(n, len(tr['acc']), same)
            out['maps'].append(tr)
        d = os.path.join(HERE, 'local_explainer')
        os.makedirs(d, exist_ok=True)
        json.dump(out, open(os.path.join(d, 'trace.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} trace_local end {time.time() - t0:.0f}s\n")
        log.close()


if __name__ == '__main__':
    main()
