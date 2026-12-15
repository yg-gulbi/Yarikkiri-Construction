"""쓸기 계획 방법 비교: 지도 고정, 방법만 바꿈 (2026-12-13, 사용자: "전체를 한 번에 계획하는 알고리즘 … 다양한 메서드로 비교해서 정리").

실행: ROS 환경과 ws_cobot1/install 을 source 한 뒤  python3 methods.py
출력(같은 폴더): runs.csv, summary.txt, fig_*.png, run.log, plans.json (방법별 쓸기 목록)

공통 모델·평가 (paving_flatten.plan_sweep.simulate, 실측 검증 안 됨):
  - 지도 12개 = ../20261213_sim_study/study.py 의 maps() (참 지도, 측정 잡음 0).
  - 채움 기준 Tw = 그 지도의 벽~벽(355~659) 평균. 모든 방법이 같은 Tw 로 시뮬레이션 (물리량이라 방법과 무관).
  - 실제 깎이는 높이 = 날 − δ. 계획은 δ 2 가정, 강건성은 δ 1.5 / 2.5 로 같은 쓸기를 다시 돌림.
  - 한 번 상한 = load_cap (벽 31.2, 여유 3), 넘는 몫은 옆 벽 너머로 잃음. 벽 끝을 넘어 쏟은 몫도 잃음.
  - 점수 J = σ_칸 (1 mm 칸 365~650) + 0.005 × 잃은 양(mm²) + 0.0005 × 시간(s). 시간 = 날 이동/10 mm/s + 쓸기마다 20 s.
    σ_27 (재측정 27점) 은 보고만 함 (탐색이 점 사이를 속이지 못하게 점수는 칸 σ).
방법:
  greedy_점T, ot_점T, ot_벽T : 지금 코드 (build_sweeps, 마무리 왕복 포함)
  beam      : 빔 탐색 (폭 4, 깊이 ≤ 8). 쓸기 후보 = x 10 mm 격자 (360~658) 의 모든 출발·도착 쌍 × 깎는 높이 {Tw, Tw+1}
  cem       : 쓸기 8개 목록 전체를 한꺼번에 무작위 최적화 (Cross-Entropy Method, 200 표본 × 20 회)
  local     : greedy·ot 결과 중 좋은 것에서 출발, 쓸기 하나씩 바꾸기·넣기·빼기 (언덕 오르기 2000 회)
"""
import csv
import json
import os
import random
import statistics as st
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), '20261213_sim_study'))
import study  # noqa: E402
from paving_flatten.plan_sweep import WALL_X, build_sweeps, load_cap, simulate  # noqa: E402
from paving_flatten.scraper_pick import PARAMS  # noqa: E402
from paving_flatten.surface_report import trap_mean  # noqa: E402

C = dict(PARAMS)
DRAG = C['flat_drag_mm']
XN, XF = C['flat_end_x'], C['flat_far_x']
XS = study.XS
LO, HI = 365 - WALL_X[0], 650 - WALL_X[0]
POS = [float(x) for x in range(360, 659, 10)] + [XF]
MAX_N = 8


def sweep(x0, x1, cut):
    z = cut + DRAG
    return dict(x0=float(x0), x1=float(x1), z=round(z, 3), cut=round(cut, 3), cap=load_cap(cut, C), label=f'{x0:.0f}to{x1:.0f}_c{cut:.2f}')


def execute(g0, sw, Tw, d=DRAG):
    g = list(g0)
    real = [dict(s, cut=s['z'] - d, cap=load_cap(s['z'] - d, C)) for s in sw]
    lost = simulate(g, real, Tw)
    return g, lost


def metrics(g, lost, sw):
    sd_grid = st.pstdev(g[LO:HI + 1])
    after = [max(7.2, g[int(x) - WALL_X[0]]) for x in XS]
    travel = sum(abs(s['x1'] - s['x0']) for s in sw)
    t = travel / 10.0 + 20.0 * len(sw)
    return dict(sd_grid=sd_grid, sd27=st.pstdev(after), lost=lost, n=len(sw), time_s=t, J=sd_grid + 0.005 * lost + 0.0005 * t)


def score(g0, sw, Tw):
    g, lost = execute(g0, sw, Tw)
    return metrics(g, lost, sw)['J']


def m_build(g0, Tw, planner, tmode):
    zs = study.measure(g0, 0.0, None)
    T = trap_mean(XS, zs) if tmode == 'points' else Tw
    sw, _ = build_sweeps(XS, zs, T, dict(C, flat_planner=planner))
    return [dict(s) for s in sw]


def candidates(cuts):
    out = []
    for a in POS:
        for b in POS:
            if abs(a - b) >= 20:
                for c in cuts:
                    out.append((a, b, c))
    return out


def m_beam(g0, Tw, width=4):
    cand = candidates((Tw, Tw + 1.0))
    beam = [(score(g0, [], Tw), [], list(g0))]
    best = beam[0]
    for _ in range(MAX_N):
        nxt = []
        for _, sw, g in beam:
            for a, b, c in cand:
                s = sweep(a, b, c)
                g2 = list(g)
                lost = simulate(g2, [dict(s, cut=s['z'] - DRAG)], Tw)
                sw2 = sw + [s]
                nxt.append((None, sw2, g2, lost))
        scored = []
        for _, sw2, g2, lost in nxt:
            scored.append((metrics_from_state(g2, sw2, lost), sw2, g2))
        scored.sort(key=lambda t: t[0])
        # 같은 결과 지도 중복 제거
        uniq, seen = [], set()
        for t in scored:
            k = tuple(round(v, 1) for v in t[2][LO:HI + 1:5])
            if k not in seen:
                seen.add(k)
                uniq.append(t)
            if len(uniq) >= width:
                break
        beam = [(j, sw2, g2) for j, sw2, g2 in uniq]
        if beam[0][0] < best[0]:
            best = beam[0]
    return best[1]



def metrics_from_state(g, sw, lost_last):
    # 잃은 양 근사: 마지막 쓸기에서 잃은 양 + 앞 쓸기들 (정확한 값은 마지막에 execute 로 다시 잼)
    tot = lost_last + sum(s.get('_lost', 0.0) for s in sw[:-1])
    sw[-1]['_lost'] = lost_last
    sd_grid = st.pstdev(g[LO:HI + 1])
    travel = sum(abs(s['x1'] - s['x0']) for s in sw)
    return sd_grid + 0.005 * tot + 0.0005 * (travel / 10.0 + 20.0 * len(sw))


def m_cem(g0, Tw, iters=20, n=200, elite=20, seed=0):
    rnd = random.Random(seed)
    k = MAX_N
    mu = [[(XN + XF) / 2, (XN + XF) / 2, 0.5, 0.7] for _ in range(k)]
    sg = [[120.0, 120.0, 0.5, 0.4] for _ in range(k)]
    best = (score(g0, [], Tw), [])

    def decode(v):
        sw = []
        for x0, x1, h, on in v:
            if on < 0.5:
                continue
            x0, x1 = min(max(x0, XN), XF), min(max(x1, XN), XF)
            if abs(x1 - x0) < 20:
                continue
            sw.append(sweep(round(x0), round(x1), Tw + (1.0 if h > 0.5 else 0.0)))
        return sw
    for _ in range(iters):
        pop = []
        for _ in range(n):
            v = [[rnd.gauss(mu[i][j], sg[i][j]) for j in range(4)] for i in range(k)]
            sw = decode(v)
            pop.append((score(g0, sw, Tw), v, sw))
        pop.sort(key=lambda t: t[0])
        if pop[0][0] < best[0]:
            best = (pop[0][0], pop[0][2])
        el = [p[1] for p in pop[:elite]]
        for i in range(k):
            for j in range(4):
                vals = [e[i][j] for e in el]
                mu[i][j] = st.mean(vals)
                sg[i][j] = max(st.pstdev(vals), (5.0 if j < 2 else 0.05))
    return best[1]


def m_local(g0, Tw, seeds, iters=2000, seed=0):
    rnd = random.Random(seed)
    cur = min(seeds, key=lambda sw: score(g0, sw, Tw))
    cur = [dict(s) for s in cur]
    cj = score(g0, cur, Tw)
    for _ in range(iters):
        sw = [dict(s) for s in cur]
        op = rnd.random()
        if op < 0.5 and sw:          # 끝점 하나 옮기기
            s = rnd.choice(sw)
            key = rnd.choice(('x0', 'x1'))
            s[key] = float(min(max(s[key] + rnd.choice((-20, -10, -5, 5, 10, 20)), XN), XF))
            if abs(s['x1'] - s['x0']) < 20:
                continue
        elif op < 0.65 and sw:       # 깎는 높이 바꾸기
            s = rnd.choice(sw)
            cut = Tw if s['cut'] > Tw + 0.5 else Tw + 1.0
            s.update(sweep(s['x0'], s['x1'], cut))
        elif op < 0.8 and sw:        # 하나 빼기
            sw.pop(rnd.randrange(len(sw)))
        elif len(sw) < MAX_N + 2:    # 하나 넣기
            a, b = rnd.sample(POS, 2)
            if abs(a - b) < 20:
                continue
            sw.insert(rnd.randrange(len(sw) + 1), sweep(a, b, Tw + rnd.choice((0.0, 1.0))))
        else:
            continue
        j = score(g0, sw, Tw)
        if j < cj:
            cur, cj = sw, j
    return cur


def main():
    t0 = time.time()
    log = open(os.path.join(HERE, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} start, 벽 31.2/3, 계획 δ {DRAG}, MAX_N {MAX_N}\n")
    M = study.maps()
    rows, plans = [], {}
    for name, g0 in M.items():
        Tw = st.mean(g0)
        base = {}
        for meth in ('greedy_점T', 'ot_점T', 'ot_벽T', 'beam', 'cem', 'local'):
            ts = time.time()
            if meth == 'greedy_점T':
                sw = m_build(g0, Tw, 'greedy', 'points')
            elif meth == 'ot_점T':
                sw = m_build(g0, Tw, 'ot', 'points')
            elif meth == 'ot_벽T':
                sw = m_build(g0, Tw, 'ot', 'walls')
            elif meth == 'beam':
                sw = m_beam(g0, Tw)
            elif meth == 'cem':
                sw = m_cem(g0, Tw)
            else:
                sw = m_local(g0, Tw, list(base.values()))
            dt = time.time() - ts
            sw = [{k: v for k, v in s.items() if not k.startswith('_')} for s in sw]
            base[meth] = sw
            g, lost = execute(g0, sw, Tw)
            m = metrics(g, lost, sw)
            rob = {}
            for d in (1.5, 2.5):
                g2, l2 = execute(g0, sw, Tw, d)
                rob[d] = metrics(g2, l2, sw)
            rows.append(dict(map=name, method=meth, sd0=st.pstdev(g0[LO:HI + 1]), **m, plan_s=dt,
                             sd_grid_d15=rob[1.5]['sd_grid'], sd_grid_d25=rob[2.5]['sd_grid'], lost_d25=rob[2.5]['lost'], _g=g))
            plans.setdefault(name, {})[meth] = sw
            log.write(f"  {name} {meth}: σ칸 {m['sd_grid']:.2f} σ27 {m['sd27']:.2f} 잃음 {lost:.0f} 쓸기 {len(sw)} 계획 {dt:.1f}s\n")
            log.flush()
    keys = ['map', 'method', 'sd0', 'sd_grid', 'sd27', 'lost', 'n', 'time_s', 'J', 'plan_s', 'sd_grid_d15', 'sd_grid_d25', 'lost_d25']
    with open(os.path.join(HERE, 'runs.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k in keys})
    json.dump(plans, open(os.path.join(HERE, 'plans.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    summarize(rows, M)
    figures(rows, M)
    log.write(f"{datetime.now().isoformat(timespec='seconds')} end {time.time() - t0:.0f} s\n")


METHODS = ('greedy_점T', 'ot_점T', 'ot_벽T', 'beam', 'cem', 'local')


def summarize(rows, M):
    L = [f'# 쓸기 계획 방법 비교 ({datetime.now().isoformat(timespec="seconds")})', '',
         'σ칸 = 1 mm 칸(365~650) σ, σ27 = 재측정 27점 σ, 잡음 0, 계획 δ = 실제 δ = 2, 벽 31.2/3. 강건 = 실제 δ 1.5 / 2.5 일 때 σ칸.', '',
         '## 지도별 σ칸', '', '| 지도 | 처음 | ' + ' | '.join(METHODS) + ' |', '|---|---|' + '---|' * len(METHODS)]
    for n in M:
        rs = {r['method']: r for r in rows if r['map'] == n}
        L.append(f"| {n} | {rs['beam']['sd0']:.2f} | " + ' | '.join(f"{rs[m]['sd_grid']:.2f}" for m in METHODS) + ' |')
    L += ['', '## 평균 (12개 지도)', '', '| 방법 | σ칸 | σ27 | 잃음 mm² | 쓸기 수 | 시간 s | 강건 δ1.5 | 강건 δ2.5 (잃음) | 계획 계산 s |', '|---|---|---|---|---|---|---|---|---|']
    for m in METHODS:
        rs = [r for r in rows if r['method'] == m]
        a = lambda k: st.mean(r[k] for r in rs)  # noqa: E731
        L.append(f"| {m} | {a('sd_grid'):.2f} | {a('sd27'):.2f} | {a('lost'):.0f} | {a('n'):.1f} | {a('time_s'):.0f} | {a('sd_grid_d15'):.2f} | "
                 f"{a('sd_grid_d25'):.2f} ({a('lost_d25'):.0f}) | {a('plan_s'):.1f} |")
    L += ['', '## 지도별 1등 (σ칸)', '']
    for n in M:
        rs = sorted((r for r in rows if r['map'] == n), key=lambda r: r['sd_grid'])
        L.append(f"- {n}: {rs[0]['method']} {rs[0]['sd_grid']:.2f} (2등 {rs[1]['method']} {rs[1]['sd_grid']:.2f})")
    open(os.path.join(HERE, 'summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L))


def figures(rows, M):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
    plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 9})
    cols = {'greedy_점T': '#8a8a8a', 'ot_점T': '#9db7e8', 'ot_벽T': '#2f6fd6', 'beam': '#e08a2c', 'cem': '#7a3ab0', 'local': '#127a3a'}
    names = list(M)
    fig, ax = plt.subplots(figsize=(11, 3.8))
    w = 0.13
    for k, m in enumerate(METHODS):
        v = [next(r['sd_grid'] for r in rows if r['map'] == n and r['method'] == m) for n in names]
        ax.bar([i + (k - 2.5) * w for i in range(len(names))], v, w, label=m, color=cols[m])
    ax.axhline(0.5, color='#b33', ls='--', lw=1)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names, rotation=30, ha='right')
    ax.set_ylabel('쓴 뒤 σ (1 mm 칸)')
    ax.set_title('지도별 방법 비교 (잡음 0, δ 계획 = 실제 = 2)')
    ax.legend(ncol=6, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, 'fig_methods_maps.png'), dpi=130)
    plt.close(fig)
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.6))
    for m in METHODS:
        rs = [r for r in rows if r['method'] == m]
        axs[0].scatter(st.mean(r['time_s'] for r in rs), st.mean(r['sd_grid'] for r in rs), s=60, color=cols[m], label=m)
        axs[1].plot([1.5, 2.0, 2.5], [st.mean(r['sd_grid_d15'] for r in rs), st.mean(r['sd_grid'] for r in rs), st.mean(r['sd_grid_d25'] for r in rs)],
                    'o-', color=cols[m], label=m)
    axs[0].set_xlabel('걸리는 시간 평균 (s)')
    axs[0].set_ylabel('σ칸 평균')
    axs[0].set_title('정확도와 시간')
    axs[0].legend(fontsize=7)
    axs[1].set_xlabel('실제 δ (계획은 2)')
    axs[1].set_ylabel('σ칸 평균')
    axs[1].set_title('모델이 틀렸을 때 (강건성)')
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, 'fig_methods_tradeoff.png'), dpi=130)
    plt.close(fig)
    fig, axs = plt.subplots(2, 2, figsize=(11, 6), sharex=True)
    for ax, n in zip(axs.flat, ['실측_155043', '실측_161536_끝미측정', '벽앞_빈곳', '한쪽에몰림']):
        gx = list(range(WALL_X[0], WALL_X[1] + 1))
        ax.plot(gx, M[n], color='#c9a46a', lw=1, label='처음')
        for m in ('greedy_점T', 'ot_벽T', 'beam', 'local'):
            r = next(r for r in rows if r['map'] == n and r['method'] == m)
            ax.plot(gx, r['_g'], color=cols[m], lw=1.2, label=f"{m} {r['sd_grid']:.2f}")
        ax.set_title(n)
        if not ax.xaxis_inverted():
            ax.invert_xaxis()
        ax.legend(fontsize=7)
    fig.supxlabel('x (mm, 왼쪽 = 먼 쪽 벽)')
    fig.supylabel('z (mm)')
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, 'fig_methods_profiles.png'), dpi=130)
    plt.close(fig)


if __name__ == '__main__':
    main()
