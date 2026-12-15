"""시나리오(지도) 100개로 계획 방법 비교 (사용자 2026-12-13: "시나리오 100개 만들어서").

지도 5종 × 20개 (seed 고정, gen_maps):
  무작위   : 30 mm 간격 매듭 무작위 높이 (진폭 1.5~3.5, 기준 10~12)
  더미     : 기준 9.5~11 위에 더미 1~3개 (위치 380~640, 높이 2~6, 폭 15~40)
  더미골   : 더미 1~2개 + 골 1~2개
  비탈계단 : 반은 비탈(양끝 차 3~7, 방향 무작위), 반은 계단(위치 420~600, 차 2~5)
  실측변형 : 실측 155043 / 161536 지도 × 높이 배율 0.6~1.3 + 매끈한 무작위 ±1 + 벽앞 빈곳(반)
  모든 칸은 바닥 6.2 아래로 안 내려감.
방법 8개: greedy_점T, ot_점T, ot_벽T, beam, cem, local, local_강건, cem_강건 (methods.py / robust.py 와 같은 코드).
평가: 이상(δ2 η1), E17맞춤(δ1 η0.2), 강건 = 모델 12개(δ1~2.5 × η1/0.5/0.2) 평균·최악.
출력: scen100_maps.json, scen100_plans.json, scen100_runs.csv, scen100_summary.txt, fig_scen100_*.png, run.log
실행: PYTHONPATH=../20261213_sim_study:.:$PYTHONPATH python3 scen100.py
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

HERE = M0.HERE
GX = study.GX
FLOOR = study.FLOOR
METHODS = ['greedy_점T', 'ot_점T', 'ot_벽T', 'beam', 'cem', 'local', 'local_강건', 'cem_강건']
FAM = ['무작위', '더미', '더미골', '비탈계단', '실측변형']


def gen_maps():
    real = study.maps()
    reals = [real['실측_155043'], real['실측_161536_끝미측정']]
    out = {}
    for fi, fam in enumerate(FAM):
        for k in range(20):
            r = random.Random(1000 * fi + k)
            if fam == '무작위':
                g = study.smooth_random(5000 + 100 * fi + k, amp=r.uniform(1.5, 3.5), base=r.uniform(10, 12))
            elif fam == '더미':
                b = r.uniform(9.5, 11)
                ps = [(r.uniform(380, 640), r.uniform(2, 6), r.uniform(15, 40)) for _ in range(r.randint(1, 3))]
                g = [b + sum(study.bump(x, *p) for p in ps) for x in GX]
            elif fam == '더미골':
                b = r.uniform(10, 11.5)
                ps = [(r.uniform(380, 640), r.uniform(2, 5), r.uniform(15, 35)) for _ in range(r.randint(1, 2))]
                qs = [(r.uniform(380, 640), r.uniform(1.5, 3.5), r.uniform(15, 30)) for _ in range(r.randint(1, 2))]
                g = [b + sum(study.bump(x, *p) for p in ps) - sum(study.bump(x, *q) for q in qs) for x in GX]
            elif fam == '비탈계단':
                b = r.uniform(9, 11)
                if k % 2 == 0:
                    d = r.uniform(3, 7) * r.choice((-1, 1))
                    g = [b + d * ((x - 355) / 304 - 0.5) for x in GX]
                else:
                    xs, d = r.uniform(420, 600), r.uniform(2, 5) * r.choice((-1, 1))
                    g = [b + (d / 2 if x > xs else -d / 2) for x in GX]
            else:
                src = reals[k % 2]
                m = st.mean(src)
                sc = r.uniform(0.6, 1.3)
                noise = study.smooth_random(9000 + k, amp=1.0, base=0.0)
                g = [m + sc * (z - m) + n for z, n in zip(src, noise)]
                if k >= 10:
                    w = r.uniform(10, 20)
                    h = r.uniform(2, 4)
                    g = [z - study.bump(x, 650, h, w) - study.bump(x, 365, h, w) for x, z in zip(GX, g)]
            out[f'{fam}_{k:02d}'] = [max(FLOOR, z) for z in g]
    return out


def clean(sw):
    return [{k: v for k, v in s.items() if not k.startswith('_')} for s in sw]


def plan_all(args):
    name, g0 = args
    Tw = st.mean(g0)
    P, T = {}, {}
    for m in METHODS:
        t = time.time()
        if m == 'greedy_점T':
            sw = M0.m_build(g0, Tw, 'greedy', 'points')
        elif m == 'ot_점T':
            sw = M0.m_build(g0, Tw, 'ot', 'points')
        elif m == 'ot_벽T':
            sw = M0.m_build(g0, Tw, 'ot', 'walls')
        elif m == 'beam':
            sw = M0.m_beam(g0, Tw)
        elif m == 'cem':
            sw = M0.m_cem(g0, Tw)
        elif m == 'local':
            sw = M0.m_local(g0, Tw, list(P.values()))
        elif m == 'local_강건':
            sw = R.local_r(g0, Tw, list(P.values()))
        else:
            sw = R.cem_r(g0, Tw)
        T[m] = time.time() - t
        P[m] = clean(sw)
    rows = []
    for m, sw in P.items():
        ms = [R.run_model(g0, sw, Tw, d, e)[0] for d, e in R.ENS]
        ideal = R.run_model(g0, sw, Tw, 2.0, 1.0)[0]
        fit = R.run_model(g0, sw, Tw, 1.0, 0.2)[0]
        rows.append(dict(map=name, family=name.rsplit('_', 1)[0], method=m, sd0=st.pstdev(g0[M0.LO:M0.HI + 1]),
                         ideal_sd=ideal['sd_grid'], fit_sd=fit['sd_grid'],
                         rob_sd=st.mean(x['sd_grid'] for x in ms), rob_worst=max(x['sd_grid'] for x in ms),
                         rob_lost=st.mean(x['lost'] for x in ms), n=len(sw), time_s=ideal['time_s'], plan_s=T[m]))
    return name, P, rows


def main():
    t0 = time.time()
    log = open(os.path.join(HERE, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} scen100 start, maps 5x20, methods {METHODS}, ENS {R.ENS}\n")
    log.flush()
    try:
        maps = gen_maps()
        json.dump(maps, open(os.path.join(HERE, 'scen100_maps.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        plans, rows = {}, []
        with Pool(min(14, os.cpu_count())) as p:
            for name, P, rr in p.imap_unordered(plan_all, maps.items()):
                plans[name] = P
                rows += rr
                best = min(rr, key=lambda x: x['rob_sd'])
                log.write(f"  {name}: 강건 1등 {best['method']} {best['rob_sd']:.2f}, 계획 " +
                          ' '.join(f"{x['method']} {x['plan_s']:.1f}s" for x in rr if x['plan_s'] > 0.5) + '\n')
                log.flush()
        rows.sort(key=lambda x: (x['map'], METHODS.index(x['method'])))
        json.dump(plans, open(os.path.join(HERE, 'scen100_plans.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        with open(os.path.join(HERE, 'scen100_runs.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
        summarize(rows)
        figures(rows, maps)
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} scen100 end {time.time() - t0:.0f}s\n")
        log.close()


def wins(rows, key, maps_):
    c = {m: 0 for m in METHODS}
    for mp in maps_:
        r = [x for x in rows if x['map'] == mp]
        c[min(r, key=lambda x: x[key])['method']] += 1
    return c


def summarize(rows):
    maps_ = sorted({x['map'] for x in rows})
    wi, wr = wins(rows, 'ideal_sd', maps_), wins(rows, 'rob_sd', maps_)
    L = [f"# 시나리오 100개 비교 ({datetime.now().isoformat(timespec='seconds')})", '',
         '지도 5종 × 20 (scen100.py gen_maps). σ칸 mm. 강건 = 모델 12개 평균. 1등 지도 수 = 지도 하나마다 σ칸이 가장 낮은 방법.', '',
         '| 방법 | 이상 σ칸 | E17맞춤 | 강건 평균 | 강건 중앙 | 강건 최악 평균 | 강건 잃음 | 쓸기 수 | 시간 s | 계획 계산 s | 1등 지도(이상) | 1등 지도(강건) |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for m in METHODS:
        r = [x for x in rows if x['method'] == m]
        L.append(f"| {m} | {st.mean(x['ideal_sd'] for x in r):.2f} | {st.mean(x['fit_sd'] for x in r):.2f} | {st.mean(x['rob_sd'] for x in r):.2f} | "
                 f"{st.median(x['rob_sd'] for x in r):.2f} | {st.mean(x['rob_worst'] for x in r):.2f} | {st.mean(x['rob_lost'] for x in r):.0f} | "
                 f"{st.mean(x['n'] for x in r):.1f} | {st.mean(x['time_s'] for x in r):.0f} | {st.mean(x['plan_s'] for x in r):.1f} | {wi[m]} | {wr[m]} |")
    L += ['', '## 종류별 강건 σ칸 평균 (괄호 = 그 종류 1등 지도 수, 강건 기준)', '', '| 종류 | 처음 σ | ' + ' | '.join(METHODS) + ' |', '|---|---|' + '---|' * len(METHODS)]
    for fam in FAM:
        fm = [mp for mp in maps_ if mp.startswith(fam + '_')]
        wf = wins(rows, 'rob_sd', fm)
        sd0 = st.mean(x['sd0'] for x in rows if x['map'] in fm and x['method'] == METHODS[0])
        L.append(f'| {fam} | {sd0:.2f} | ' + ' | '.join(f"{st.mean(x['rob_sd'] for x in rows if x['map'] in fm and x['method'] == m):.2f} ({wf[m]})" for m in METHODS) + ' |')
    L += ['', '## local_강건 vs 현재 기본 ot_점T (강건 σ칸, 지도별 차이)', '']
    diff = []
    for mp in maps_:
        a = next(x['rob_sd'] for x in rows if x['map'] == mp and x['method'] == 'local_강건')
        b = next(x['rob_sd'] for x in rows if x['map'] == mp and x['method'] == 'ot_점T')
        diff.append(b - a)
    diff.sort()
    L.append(f'- ot_점T − local_강건: 평균 {st.mean(diff):.2f}, 중앙 {st.median(diff):.2f}, 최소 {diff[0]:.2f}, 최대 {diff[-1]:.2f}, local_강건 이 나쁜 지도 {sum(d < 0 for d in diff)}개')
    open(os.path.join(HERE, 'scen100_summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L))


def figures(rows, maps):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    font_manager.fontManager.addfont(f)
    plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
    plt.rcParams['axes.unicode_minus'] = False
    # 지도 예시: 종류마다 4개
    fig, axs = plt.subplots(5, 4, figsize=(16, 13), sharex=True)
    for i, fam in enumerate(FAM):
        for j in range(4):
            g = maps[f'{fam}_{j:02d}']
            axs[i, j].fill_between(GX, FLOOR, g, color='#d9c9a3')
            axs[i, j].axhline(st.mean(g), color='k', ls=':', lw=0.8)
            axs[i, j].set_title(f'{fam}_{j:02d}', fontsize=9)
            axs[i, j].set_ylim(6, 20)
    fig.suptitle('시나리오 예시 (종류마다 처음 4개, 점선 = 벽~벽 평균)')
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, 'fig_scen100_maps.png'), dpi=80)
    plt.close(fig)
    # 방법별 분포 + 종류별 평균
    fig, ax = plt.subplots(1, 3, figsize=(20, 6.5))
    for k, (key, ttl) in enumerate([('ideal_sd', '이상 모델 (δ2 η1)'), ('rob_sd', '강건 (모델 12개 평균)')]):
        data = [[x[key] for x in rows if x['method'] == m] for m in METHODS]
        ax[k].boxplot(data, orientation='horizontal', tick_labels=METHODS)
        ax[k].invert_yaxis()
        ax[k].set_xlabel('σ칸 (mm), 점 하나 = 지도 하나')
        ax[k].set_title(f'지도 100개 — {ttl}')
    cmap = plt.get_cmap('tab10')
    w = 0.1
    for j, m in enumerate(METHODS):
        v = [st.mean(x['rob_sd'] for x in rows if x['family'] == fam and x['method'] == m) for fam in FAM]
        ax[2].bar([i + (j - 3.5) * w for i in range(len(FAM))], v, w, color=cmap(j), label=m)
    ax[2].set_xticks(range(len(FAM)), FAM)
    ax[2].set_ylabel('강건 σ칸 평균 (mm)')
    ax[2].set_title('종류별')
    ax[2].legend(fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, 'fig_scen100.png'), dpi=95)
    plt.close(fig)


if __name__ == '__main__':
    main()
