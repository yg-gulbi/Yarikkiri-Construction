"""모델 100개로 다시 비교.

- TEST 100개: δ ~ U(0.5, 3.0), η ~ U(0.1, 1.0), seed 202. 모든 방법은 이 모델들로만 평가 (탐색에 안 씀).
- TRAIN 100개: 같은 분포, seed 101. local_강건100 / cem_강건100 은 이 모델들 평균으로 탐색.
- 기존 계획 8개(plans_robust.json; local_강건·cem_강건 은 격자 12개로 탐색한 것)도 TEST 로 평가.
출력: robust100_runs.csv, robust100_permodel.csv, robust100_summary.txt, plans_robust100.json, fig_robust100.png
실행: PYTHONPATH=../20261213_sim_study:.:$PYTHONPATH python3 robust100.py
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

HERE = M0.HERE


def gen(seed, n=100):
    r = random.Random(seed)
    return [(round(r.uniform(0.5, 3.0), 3), round(r.uniform(0.1, 1.0), 3)) for _ in range(n)]


TRAIN, TEST = gen(101), gen(202)


def jscore(g0, sw, Tw, ens):
    return R.robust(g0, sw, Tw, ens)['J']


def local_e(g0, Tw, seeds, ens, iters=1500, seed=0):
    """robust.local_r 와 같은 탐색, 점수만 ens 평균."""
    rnd = random.Random(seed)
    cur = [dict(s) for s in min(seeds, key=lambda sw: jscore(g0, sw, Tw, ens))]
    cj = jscore(g0, cur, Tw, ens)
    for _ in range(iters):
        sw = [dict(s) for s in cur]
        op = rnd.random()
        if op < 0.5 and sw:
            s = rnd.choice(sw)
            key = rnd.choice(('x0', 'x1'))
            s[key] = float(min(max(s[key] + rnd.choice((-20, -10, -5, 5, 10, 20)), M0.XN), M0.XF))
            if abs(s['x1'] - s['x0']) < 20:
                continue
        elif op < 0.65 and sw:
            s = rnd.choice(sw)
            s.update(M0.sweep(s['x0'], s['x1'], Tw if s['cut'] > Tw + 0.5 else Tw + 1.0))
        elif op < 0.8 and sw:
            sw.pop(rnd.randrange(len(sw)))
        elif len(sw) < M0.MAX_N + 2:
            a, b = rnd.sample(M0.POS, 2)
            if abs(a - b) < 20:
                continue
            sw.insert(rnd.randrange(len(sw) + 1), M0.sweep(a, b, Tw + rnd.choice((0.0, 1.0))))
        else:
            continue
        j = jscore(g0, sw, Tw, ens)
        if j < cj:
            cur, cj = sw, j
    return cur


def cem_e(g0, Tw, ens):
    M0.score = lambda g, sw, T: jscore(g, sw, T, ens)
    return M0.m_cem(g0, Tw, iters=10, n=100, elite=10)


def work(args):
    name, g0, plans = args
    Tw = st.mean(g0)
    t = time.time()
    lp = local_e(g0, Tw, list(plans.values()), TRAIN)
    tl = time.time() - t
    t = time.time()
    cp = cem_e(g0, Tw, TRAIN)
    tc = time.time() - t
    return name, lp, cp, tl, tc


def clean(sw):
    return [{k: v for k, v in s.items() if not k.startswith('_')} for s in sw]


def main():
    t0 = time.time()
    log = open(os.path.join(HERE, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} robust100 start, TRAIN seed 101 / TEST seed 202, d U(0.5,3) eta U(0.1,1), n 100\n")
    log.flush()
    try:
        plans = json.load(open(os.path.join(HERE, 'plans_robust.json'), encoding='utf-8'))
        maps = M0.study.maps()
        with Pool(min(12, os.cpu_count())) as p:
            res = p.map(work, [(n, g, plans[n]) for n, g in maps.items()])
        ptime = {}
        for name, lp, cp, tl, tc in res:
            plans[name]['local_강건100'] = clean(lp)
            plans[name]['cem_강건100'] = clean(cp)
            ptime[name] = (tl, tc)
            log.write(f'  {name}: local_강건100 {tl:.1f}s cem_강건100 {tc:.1f}s\n')
        json.dump(plans, open(os.path.join(HERE, 'plans_robust100.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        meths = list(plans[next(iter(maps))].keys())
        rows, per = [], []
        for name, g0 in maps.items():
            Tw = st.mean(g0)
            for m in meths:
                sw = plans[name][m]
                ms = [R.run_model(g0, sw, Tw, d, e)[0] for d, e in TEST]
                sds = sorted(x['sd_grid'] for x in ms)
                rows.append(dict(map=name, method=m, test_sd=st.mean(sds), test_p90=sds[89], test_worst=sds[-1],
                                 test_lost=st.mean(x['lost'] for x in ms), test_J=st.mean(x['J'] for x in ms),
                                 n=len(sw), time_s=ms[0]['time_s'],
                                 plan_s=ptime[name][0] if m == 'local_강건100' else ptime[name][1] if m == 'cem_강건100' else None))
                for i, ((d, e), x) in enumerate(zip(TEST, ms)):
                    per.append(dict(map=name, method=m, model=i, d=d, eta=e, sd=x['sd_grid'], lost=x['lost']))
        w = csv.DictWriter(open(os.path.join(HERE, 'robust100_runs.csv'), 'w', encoding='utf-8', newline=''), fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
        w = csv.DictWriter(open(os.path.join(HERE, 'robust100_permodel.csv'), 'w', encoding='utf-8', newline=''), fieldnames=list(per[0]))
        w.writeheader()
        w.writerows(per)
        summarize(rows, per, meths, maps)
        figure(per, meths)
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} robust100 end {time.time() - t0:.0f}s\n")
        log.close()


def summarize(rows, per, meths, maps):
    L = [f"# 모델 100개 재평가 ({datetime.now().isoformat(timespec='seconds')})", '',
         'TEST 100개 δ~U(0.5,3) η~U(0.1,1) seed 202 (탐색에 안 씀). *_강건100 은 TRAIN 100개(seed 101)로 탐색, *_강건 은 격자 12개로 탐색.',
         'σ칸 평균 = 지도 12 × 모델 100 평균. p90 = 지도별 100개 중 90번째의 평균. 1등 모델 수 = 모델 하나마다 지도 12개 평균 σ칸이 가장 낮은 방법.', '',
         '| 방법 | σ칸 평균 | p90 | 최악 | 잃음 | 쓸기 수 | 시간 s | 1등 모델 수 | 계획 계산 s |', '|---|---|---|---|---|---|---|---|---|']
    avg = {}
    for i in range(100):
        for m in meths:
            avg[(i, m)] = st.mean(p['sd'] for p in per if p['model'] == i and p['method'] == m)
    wins = {m: 0 for m in meths}
    for i in range(100):
        wins[min(meths, key=lambda m: avg[(i, m)])] += 1
    for m in meths:
        r = [x for x in rows if x['method'] == m]
        ps = [x['plan_s'] for x in r if x['plan_s'] is not None]
        L.append(f"| {m} | {st.mean(x['test_sd'] for x in r):.2f} | {st.mean(x['test_p90'] for x in r):.2f} | {max(x['test_worst'] for x in r):.2f} | "
                 f"{st.mean(x['test_lost'] for x in r):.0f} | {st.mean(x['n'] for x in r):.1f} | {st.mean(x['time_s'] for x in r):.0f} | {wins[m]} | "
                 + (f'{st.mean(ps):.1f} |' if ps else '- |'))
    L += ['', '## 지도별 σ칸 평균 (TEST 100)', '', '| 지도 | ' + ' | '.join(meths) + ' |', '|---|' + '---|' * len(meths)]
    for name in maps:
        L.append(f'| {name} | ' + ' | '.join(f"{next(x['test_sd'] for x in rows if x['map'] == name and x['method'] == m):.2f}" for m in meths) + ' |')
    L += ['', '## δ·η 구간별 σ칸 (지도 12 평균, 구간 안 모델 평균)', '']
    bins = [('δ<1.5, η≥0.5', lambda d, e: d < 1.5 and e >= 0.5), ('δ<1.5, η<0.5', lambda d, e: d < 1.5 and e < 0.5),
            ('δ≥1.5, η≥0.5', lambda d, e: d >= 1.5 and e >= 0.5), ('δ≥1.5, η<0.5', lambda d, e: d >= 1.5 and e < 0.5)]
    L += ['| 구간 | 모델 수 | ' + ' | '.join(meths) + ' |', '|---|---|' + '---|' * len(meths)]
    for lab, f in bins:
        ids = [i for i, (d, e) in enumerate(TEST) if f(d, e)]
        L.append(f'| {lab} | {len(ids)} | ' + ' | '.join(f'{st.mean(avg[(i, m)] for i in ids):.2f}' for m in meths) + ' |')
    open(os.path.join(HERE, 'robust100_summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L))


def figure(per, meths):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    font_manager.fontManager.addfont(f)
    plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
    plt.rcParams['axes.unicode_minus'] = False
    avg = {}
    for p in per:
        avg.setdefault((p['model'], p['method']), []).append(p['sd'])
    avg = {k: st.mean(v) for k, v in avg.items()}
    fig, ax = plt.subplots(1, 2, figsize=(16, 6.5))
    data = [[avg[(i, m)] for i in range(100)] for m in meths]
    ax[0].boxplot(data, vert=False, tick_labels=meths)
    ax[0].invert_yaxis()
    ax[0].set_xlabel('σ칸 (지도 12개 평균, mm) — 점 하나 = TEST 모델 하나')
    ax[0].set_title('TEST 모델 100개에서 σ칸 분포')
    best = [min(meths, key=lambda m: avg[(i, m)]) for i in range(100)]
    cmap = plt.get_cmap('tab10')
    for j, m in enumerate(meths):
        pts = [TEST[i] for i in range(100) if best[i] == m]
        if pts:
            ax[1].scatter([p[0] for p in pts], [p[1] for p in pts], color=cmap(j), label=f'{m} ({len(pts)})', s=40)
    ax[1].set_xlabel('δ (mm, 날 아래로 끌림)')
    ax[1].set_ylabel('η (채움 효율)')
    ax[1].set_title('모델마다 가장 좋은 방법')
    ax[1].legend(fontsize=8, loc='upper left', bbox_to_anchor=(1.0, 1.0))
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, 'fig_robust100.png'), dpi=100)


if __name__ == '__main__':
    main()
