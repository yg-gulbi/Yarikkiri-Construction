"""방법 비교 2단계: 모델이 틀릴 수 있다고 보고 여러 모델 평균으로 평가·탐색 (2026-12-13).

이유: methods.py 에서 탐색 방법들이 σ 0.00 (쓸기 2번) 을 냈지만, 같은 모델로 E17 실측 3번 쓸기를 돌리면 σ 0 예상 vs 실측 1.56.
     모델이 "지나가며 구멍을 다 채움" 으로 너무 낙관적 → 탐색이 모델 허점을 찾은 것. e17_fit.txt: δ 1, 채움 효율 η 0.2 가 가장 맞음 (근거 약함).
방법: 모델 묶음 ENS = δ {1, 1.5, 2, 2.5} × η {1, 0.5, 0.2} (12개). 계획 하나를 12개 모델 모두에서 돌린 평균 점수로 평가.
     methods.py 의 6개 계획 + 묶음 평균으로 다시 탐색한 local_강건, cem_강건.
실행: python3 robust.py  (methods.py 를 먼저 돌려 plans.json 이 있어야 함)
출력: robust_runs.csv, robust_summary.txt, fig_robust.png, run.log 에 시작·끝
"""
import csv
import json
import os
import random
import statistics as st
import time
from datetime import datetime

import methods as M0
import study
from paving_flatten.plan_sweep import WALL_X, load_cap, simulate

HERE = M0.HERE
ENS = [(d, e) for d in (1.0, 1.5, 2.0, 2.5) for e in (1.0, 0.5, 0.2)]
LO, HI = M0.LO, M0.HI


def run_model(g0, sw, Tw, d, eta):
    g = list(g0)
    real = [dict(s, cut=s['z'] - d, cap=load_cap(s['z'] - d, M0.C)) for s in sw]
    lost = simulate(g, real, Tw, fill_eff=eta)
    return M0.metrics(g, lost, sw), g


def robust(g0, sw, Tw, ens=ENS):
    ms = [run_model(g0, sw, Tw, d, e)[0] for d, e in ens]
    return {k: st.mean(m[k] for m in ms) for k in ('sd_grid', 'sd27', 'lost', 'J')} | {'worst_sd': max(m['sd_grid'] for m in ms), 'n': len(sw), 'time_s': ms[0]['time_s']}


def rscore(g0, sw, Tw):
    return robust(g0, sw, Tw)['J']


def local_r(g0, Tw, seeds, iters=1500, seed=0):
    rnd = random.Random(seed)
    cur = min(seeds, key=lambda sw: rscore(g0, sw, Tw))
    cur = [dict(s) for s in cur]
    cj = rscore(g0, cur, Tw)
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
        j = rscore(g0, sw, Tw)
        if j < cj:
            cur, cj = sw, j
    return cur


def cem_r(g0, Tw):
    saved = M0.score
    M0.score = rscore
    try:
        return M0.m_cem(g0, Tw, iters=10, n=100, elite=10)
    finally:
        M0.score = saved


def main():
    t0 = time.time()
    log = open(os.path.join(HERE, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} robust start, ENS {ENS}\n")
    plans = json.load(open(os.path.join(HERE, 'plans.json'), encoding='utf-8'))
    maps = study.maps()
    rows, out_plans = [], {}
    for name, g0 in maps.items():
        Tw = st.mean(g0)
        P = dict(plans[name])
        ts = time.time()
        P['local_강건'] = local_r(g0, Tw, list(P.values()))
        t_l = time.time() - ts
        ts = time.time()
        P['cem_강건'] = cem_r(g0, Tw)
        t_c = time.time() - ts
        out_plans[name] = {k: [{kk: vv for kk, vv in s.items() if not kk.startswith('_')} for s in v] for k, v in P.items()}
        for meth, sw in P.items():
            r = robust(g0, sw, Tw)
            ideal = run_model(g0, sw, Tw, 2.0, 1.0)[0]
            best_fit = run_model(g0, sw, Tw, 1.0, 0.2)[0]
            rows.append(dict(map=name, method=meth, sd0=st.pstdev(g0[LO:HI + 1]), ideal_sd=ideal['sd_grid'], fit_sd=best_fit['sd_grid'],
                             rob_sd=r['sd_grid'], rob_worst=r['worst_sd'], rob_lost=r['lost'], rob_J=r['J'], n=r['n'], time_s=r['time_s'],
                             plan_s=t_l if meth == 'local_강건' else t_c if meth == 'cem_강건' else None))
        log.write(f"  {name}: local_강건 {t_l:.1f}s cem_강건 {t_c:.1f}s\n")
        log.flush()
    keys = ['map', 'method', 'sd0', 'ideal_sd', 'fit_sd', 'rob_sd', 'rob_worst', 'rob_lost', 'rob_J', 'n', 'time_s', 'plan_s']
    with open(os.path.join(HERE, 'robust_runs.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    json.dump(out_plans, open(os.path.join(HERE, 'plans_robust.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    meths = list(dict.fromkeys(r['method'] for r in rows))
    L = [f'# 모델 묶음 평가 ({datetime.now().isoformat(timespec="seconds")})', '',
         '이상 = δ 2, η 1 (methods.py 모델). E17맞춤 = δ 1, η 0.2. 강건 = 12개 모델(δ 1~2.5 × η 1/0.5/0.2) 평균, 최악 = 12개 중 가장 나쁜 σ칸.', '',
         '| 방법 | 이상 σ칸 | E17맞춤 σ칸 | 강건 σ칸 | 강건 최악 | 강건 잃음 | 쓸기 수 | 시간 s |', '|---|---|---|---|---|---|---|---|']
    for m in meths:
        rs = [r for r in rows if r['method'] == m]
        a = lambda k: st.mean(r[k] for r in rs)  # noqa: E731
        L.append(f"| {m} | {a('ideal_sd'):.2f} | {a('fit_sd'):.2f} | {a('rob_sd'):.2f} | {a('rob_worst'):.2f} | {a('rob_lost'):.0f} | {a('n'):.1f} | {a('time_s'):.0f} |")
    L += ['', '## 지도별 강건 σ칸', '', '| 지도 | 처음 | ' + ' | '.join(meths) + ' |', '|---|---|' + '---|' * len(meths)]
    for n in maps:
        rs = {r['method']: r for r in rows if r['map'] == n}
        L.append(f"| {n} | {rs[meths[0]]['sd0']:.2f} | " + ' | '.join(f"{rs[m]['rob_sd']:.2f}" for m in meths) + ' |')
    open(os.path.join(HERE, 'robust_summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L))
    fig_(rows, meths)
    log.write(f"{datetime.now().isoformat(timespec='seconds')} robust end {time.time() - t0:.0f} s\n")


def fig_(rows, meths):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
    plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 9})
    fig, ax = plt.subplots(figsize=(10, 3.8))
    w = 0.27
    for k, (key, lab, col) in enumerate([('ideal_sd', '이상 모델 (δ2, η1)', '#9db7e8'), ('fit_sd', 'E17 맞춤 (δ1, η0.2)', '#e08a2c'), ('rob_sd', '12개 모델 평균', '#2f6fd6')]):
        v = [st.mean(r[key] for r in rows if r['method'] == m) for m in meths]
        ax.bar([i + (k - 1) * w for i in range(len(meths))], v, w, label=lab, color=col)
    ax.set_xticks(range(len(meths)))
    ax.set_xticklabels(meths, rotation=20, ha='right')
    ax.set_ylabel('쓴 뒤 σ (1 mm 칸, 12개 지도 평균)')
    ax.set_title('방법별: 이상 모델에서 좋던 계획이 모델이 틀리면 어떻게 되나', pad=24)
    ax.legend(fontsize=8, ncol=3, loc='lower center', bbox_to_anchor=(0.5, 1.0), frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, 'fig_robust.png'), dpi=130)
    plt.close(fig)


if __name__ == '__main__':
    main()
