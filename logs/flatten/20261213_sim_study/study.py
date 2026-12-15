"""평탄화 계획 시뮬레이션 연구 (2026-12-13, 사용자: "다양한 상황에서 시뮬레이션, 다 잘 정리").

실행: ROS 환경과 ws_cobot1/install 을 source 한 뒤  python3 study.py
출력(같은 폴더): runs.csv (모든 실행), summary.txt (표), fig_*.png, run.log (시작·끝·설정)

모델 (paving_flatten.plan_sweep, 실측으로 검증 안 됨):
  - 참 지도 = 1 mm 칸. 측정 = flat_xs 27점에서 참 높이 + 잡음 N(0, σn). 참 높이 < 바닥+1 이면 빈 곳(7.2).
  - 계획 = build_sweeps(측정, T_측정, 설정). 계획은 끌려 나오는 깊이를 flat_drag_mm 로 가정.
  - 실제 = 같은 쓸기를 참 지도에 simulate, 깎이는 높이 = 날 − δ_참. 한 번 상한(벽)도 δ_참 기준.
  - 평가 = 참 지도를 27점에서 본 σ (재측정과 같은 값), ±0.5 밖 점 수, 잃은 양, 쓸기 수, 걸리는 시간(날 이동/10 mm/s + 쓸기마다 20 s, 대략).
"""
import csv
import math
import os
import random
import statistics as st
import sys
import time
from datetime import datetime

from paving_flatten.plan_sweep import WALL_X, build_sweeps, grid, load_cap, simulate
from paving_flatten.scraper_pick import PARAMS
from paving_flatten.surface_report import analyze, trap_mean

OUT = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.dirname(OUT)
XS = [float(v) for v in PARAMS['flat_xs']]
GX = list(range(WALL_X[0], WALL_X[1] + 1))
FLOOR = PARAMS['floor_z']


def from_points(xs, zs):
    return grid(xs, zs)


def bump(x, c, h, w):
    return h * math.exp(-((x - c) / w) ** 2)


def smooth_random(seed, amp=2.5, base=11.0):
    r = random.Random(seed)
    knots = [(x, base + r.uniform(-amp, amp)) for x in range(355, 660, 30)]
    return grid([k[0] for k in knots], [k[1] for k in knots])


def maps():
    m = {}
    for name, d in [('실측_155043', '20261213_155043_s04_surf'), ('실측_161536_끝미측정', '20261213_161536_s04_surf')]:
        a = analyze(os.path.join(LOGS, d))
        m[name] = from_points([r['x'] for r in a['rows']], [r['z'] for r in a['rows']])
    m['가운데_더미'] = [10.0 + bump(x, 507, 5, 35) for x in GX]
    m['먼쪽_더미'] = [10.0 + bump(x, 625, 5, 30) for x in GX]
    m['가까운쪽_더미'] = [10.0 + bump(x, 390, 5, 30) for x in GX]
    m['더미2_골1'] = [10.5 + bump(x, 600, 4, 25) + bump(x, 420, 4, 25) - bump(x, 510, 3, 30) for x in GX]
    m['비탈_먼쪽높음'] = [8.0 + 6.0 * (x - 355) / 304 for x in GX]
    m['벽앞_빈곳'] = [11.5 - bump(x, 650, 4, 15) - bump(x, 365, 4, 15) for x in GX]
    m['한쪽에몰림'] = [13.5 if x > 507 else 8.5 for x in GX]
    for s in (1, 2, 3):
        m[f'무작위{s}'] = smooth_random(s)
    return m


def measure(g, sn, rnd):
    zs = []
    for x in XS:
        z = g[int(x) - WALL_X[0]] + (rnd.gauss(0, sn) if sn else 0.0)
        zs.append(FLOOR + 1.0 if z < FLOOR + 1.0 else z)
    return zs


def run(g_true, planner='ot', sn=0.3, seed=0, d_true=2.0, wall=(31.2, 3.0), **kw):
    rnd = random.Random(seed)
    zs = measure(g_true, sn, rnd)
    T = trap_mean(XS, zs)
    c = dict(PARAMS, flat_planner=planner, flat_wall_top_z=wall[0], flat_wall_margin=wall[1], **kw)
    sw, info = build_sweeps(XS, zs, T, c)
    real = [dict(s, cut=round(s['z'] - d_true, 3), cap=load_cap(s['z'] - d_true, c)) for s in sw]
    g = list(g_true)
    lost = simulate(g, real, T)
    after = [max(FLOOR + 1.0, g[int(x) - WALL_X[0]]) for x in XS]
    before = [max(FLOOR + 1.0, g_true[int(x) - WALL_X[0]]) for x in XS]
    m = st.mean(after)
    travel = sum(abs(s['x1'] - s['x0']) for s in sw)
    return dict(sd_before=st.pstdev(before), sd=st.pstdev(after), out=sum(abs(v - m) > 0.5 for v in after), worst=max(abs(v - m) for v in after),
                mean_shift=m - st.mean(before), lost=lost, overflow=sum(s.get('overflow', 0.0) for s in real), n=len(sw),
                n_plan=sum(not s['label'].startswith('finish') for s in sw), travel=travel, time_s=travel / 10.0 + 20.0 * len(sw),
                cap=info['load_cap'], after=after, before=before, T=T)


def main():
    t0 = time.time()
    log = open(os.path.join(OUT, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} start python {sys.version.split()[0]}, PARAMS flat_* = "
              f"{ {k: v for k, v in PARAMS.items() if k.startswith('flat_') and k != 'flat_xs'} }\n")
    M = maps()
    rows = []

    def add(exp, name, seeds=(0,), **kw):
        rs = [run(M[name], seed=s, **kw) for s in seeds]
        r = {k: st.mean(x[k] for x in rs) for k in ('sd_before', 'sd', 'out', 'worst', 'mean_shift', 'lost', 'overflow', 'n', 'n_plan', 'travel', 'time_s', 'cap')}
        r.update(exp=exp, map=name, **{k: (str(v) if isinstance(v, tuple) else v) for k, v in kw.items()})
        r['_ex'] = rs[0]
        rows.append(r)

    seeds = range(5)
    for name in M:   # A. 계획 방식, 잡음 0 / 0.3 (5번 평균)
        for pl in ('greedy', 'ot'):
            add('A_방식', name, planner=pl, sn=0.0)
            add('A_방식', name, seeds=seeds, planner=pl, sn=0.3)
    for name in M:   # B. 실제 끌림 δ (계획은 2 로 가정)
        for pl in ('greedy', 'ot'):
            for d in (0.0, 1.0, 2.0, 3.0):
                add('B_끌림', name, seeds=seeds, planner=pl, d_true=d)
    for name in M:   # C. 벽 윗면 (한 번 상한)
        for pl in ('greedy', 'ot'):
            for w in ((31.2, 3.0), (25.4, 3.0), (25.4, 0.0), (21.9, 0.0), (21.9, 3.0)):
                add('C_벽', name, seeds=seeds, planner=pl, wall=w)
    for name in M:   # D. 마무리 돌아오는 쓸기 +0 / +1
        for pl in ('greedy', 'ot'):
            for up in (0.0, 1.0):
                add('D_마무리', name, seeds=seeds, planner=pl, flat_finish_up=up)
    for name in M:   # E. 실제 δ 1 (E17 추정) 일 때 offset 을 1 / 2 로 맞추면
        for pl in ('greedy', 'ot'):
            for off in (1.0, 2.0):
                add('E_offset', name, seeds=seeds, planner=pl, d_true=1.0, flat_plan_dz=off, flat_finish_dz=off, flat_drag_mm=off)
    for name in M:   # F. 마무리 쓸기 없이 (계획 쓸기만)
        for pl in ('greedy', 'ot'):
            add('F_계획만', name, seeds=seeds, planner=pl, flat_finish_n=0)

    keys = ['exp', 'map', 'planner', 'sn', 'd_true', 'wall', 'flat_finish_up', 'flat_plan_dz', 'flat_finish_n', 'sd_before', 'sd', 'out', 'worst',
            'mean_shift', 'lost', 'overflow', 'n', 'n_plan', 'travel', 'time_s', 'cap']
    with open(os.path.join(OUT, 'runs.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k in keys})
    summarize(rows, M)
    figures(rows, M)
    log.write(f"{datetime.now().isoformat(timespec='seconds')} end {len(rows)} 조건, {time.time() - t0:.1f} s\n")
    print(f'{len(rows)} 조건, {time.time() - t0:.1f} s → {OUT}')


def pick(rows, exp, **kw):
    return [r for r in rows if r['exp'] == exp and all(r.get(k) == (str(v) if isinstance(v, tuple) else v) for k, v in kw.items())]


def summarize(rows, M):
    L = [f'# 시뮬레이션 연구 요약 ({datetime.now().isoformat(timespec="seconds")})', '',
         '값: 참 지도를 27점에서 본 쓴 뒤 σ (mm). 잡음 0.3 은 5번 평균. 계획은 δ 2 가정, 벽 31.2/여유 3 이 기본.', '']
    L += ['## A. 계획 방식 (잡음 0 / 0.3)', '', '| 지도 | 처음 σ | greedy | ot | greedy (잡음) | ot (잡음) | 쓸기 수 g/o | 시간 s g/o |', '|---|---|---|---|---|---|---|---|']
    for name in M:
        g0, o0 = pick(rows, 'A_방식', map=name, planner='greedy', sn=0.0)[0], pick(rows, 'A_방식', map=name, planner='ot', sn=0.0)[0]
        g3, o3 = pick(rows, 'A_방식', map=name, planner='greedy', sn=0.3)[0], pick(rows, 'A_방식', map=name, planner='ot', sn=0.3)[0]
        L.append(f"| {name} | {g0['sd_before']:.2f} | {g0['sd']:.2f} | {o0['sd']:.2f} | {g3['sd']:.2f} | {o3['sd']:.2f} | {g3['n']:.0f}/{o3['n']:.0f} | {g3['time_s']:.0f}/{o3['time_s']:.0f} |")
    for pl in ('greedy', 'ot'):
        a = pick(rows, 'A_방식', planner=pl, sn=0.3)
        L.append(f"| **평균 {pl}** | | | | {st.mean(r['sd'] for r in a):.2f} | | ±0.5 밖 {st.mean(r['out'] for r in a):.1f}점 | {st.mean(r['time_s'] for r in a):.0f} s |")

    def grid_tab(exp, var, vals, label):
        L.extend(['', f'## {label}', '', '| 계획 | ' + ' | '.join(str(v) for v in vals) + ' |', '|---|' + '---|' * len(vals)])
        for pl in ('greedy', 'ot'):
            cells = []
            for v in vals:
                rs = pick(rows, exp, planner=pl, **{var: v})
                cells.append(f"σ {st.mean(r['sd'] for r in rs):.2f}, 잃음 {st.mean(r['lost'] for r in rs):.0f}")
            L.append(f'| {pl} | ' + ' | '.join(cells) + ' |')
    grid_tab('B_끌림', 'd_true', (0.0, 1.0, 2.0, 3.0), 'B. 실제 끌림 δ (계획은 2 로 가정), 12개 지도 평균')
    grid_tab('C_벽', 'wall', ((31.2, 3.0), (25.4, 3.0), (25.4, 0.0), (21.9, 0.0), (21.9, 3.0)), 'C. 벽 윗면 / 여유 (한 번 상한), 12개 지도 평균')
    grid_tab('D_마무리', 'flat_finish_up', (0.0, 1.0), 'D. 마무리 돌아오는 쓸기 날 +0 / +1')
    grid_tab('E_offset', 'flat_plan_dz', (1.0, 2.0), 'E. 실제 δ 1 일 때 offset(=날 높이 T+, 계획 δ) 1 / 2')
    grid_tab('F_계획만', 'flat_finish_n', (0,), 'F. 마무리 없이 계획 쓸기만')
    L.extend(['', '## C 의 한 번 상한 (mm²)', ''])
    for w in ((31.2, 3.0), (25.4, 3.0), (25.4, 0.0), (21.9, 0.0), (21.9, 3.0)):
        rs = pick(rows, 'C_벽', planner='ot', wall=w)
        L.append(f"- 벽 {w[0]} 여유 {w[1]}: 상한 평균 {st.mean(r['cap'] for r in rs):.0f}, 넘침 평균 {st.mean(r['overflow'] for r in rs):.0f}")
    open(os.path.join(OUT, 'summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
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
    names = list(M)
    # 1. 지도별 σ (A, 잡음 0.3)
    fig, ax = plt.subplots(figsize=(10, 3.8))
    w = 0.27
    for k, (lab, key, col) in enumerate([('처음', None, '#c9a46a'), ('greedy', 'greedy', '#8a8a8a'), ('ot', 'ot', '#2f6fd6')]):
        v = [pick(rows, 'A_방식', map=n, planner='ot' if key is None else key, sn=0.3)[0]['sd_before' if key is None else 'sd'] for n in names]
        ax.bar([i + (k - 1) * w for i in range(len(names))], v, w, label=lab, color=col)
    ax.axhline(0.5, color='#b33', ls='--', lw=1)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names, rotation=30, ha='right')
    ax.set_ylabel('σ (mm, 27점)')
    ax.set_title('지도별 쓴 뒤 σ (측정 잡음 0.3 mm, 5번 평균, 계획 δ = 실제 δ = 2)')
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, 'fig_maps.png'), dpi=130)
    plt.close(fig)
    # 2. 예시 단면 4개
    fig, axs = plt.subplots(2, 2, figsize=(11, 6), sharex=True)
    for ax, n in zip(axs.flat, ['실측_155043', '실측_161536_끝미측정', '먼쪽_더미', '한쪽에몰림']):
        g = pick(rows, 'A_방식', map=n, planner='greedy', sn=0.0)[0]['_ex']
        o = pick(rows, 'A_방식', map=n, planner='ot', sn=0.0)[0]['_ex']
        ax.plot(GX, M[n], color='#c9a46a', lw=1, label='처음 (참)')
        ax.plot(XS, g['after'], 's-', ms=3, color='#8a8a8a', label=f"greedy σ {g['sd']:.2f}")
        ax.plot(XS, o['after'], 'o-', ms=3, color='#2f6fd6', label=f"ot σ {o['sd']:.2f}")
        ax.axhline(o['T'], color='#b33', ls='--', lw=1)
        ax.set_title(n)
        ax.invert_xaxis() if not ax.xaxis_inverted() else None
        ax.legend(fontsize=7)
    fig.supxlabel('x (mm, 왼쪽 = 먼 쪽 벽)')
    fig.supylabel('z (mm)')
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, 'fig_profiles.png'), dpi=130)
    plt.close(fig)
    # 3. δ, 벽
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.5))
    ds = (0.0, 1.0, 2.0, 3.0)
    for pl, col in (('greedy', '#8a8a8a'), ('ot', '#2f6fd6')):
        axs[0].plot(ds, [st.mean(r['sd'] for r in pick(rows, 'B_끌림', planner=pl, d_true=d)) for d in ds], 'o-', color=col, label=pl)
    axs[0].axvline(2.0, color='#999', ls=':')
    axs[0].set_xlabel('실제 끌림 δ (mm, 계획은 2)')
    axs[0].set_ylabel('쓴 뒤 σ 평균 (12개 지도)')
    axs[0].legend()
    ws = ((31.2, 3.0), (25.4, 3.0), (25.4, 0.0), (21.9, 0.0), (21.9, 3.0))
    for pl, col in (('greedy', '#8a8a8a'), ('ot', '#2f6fd6')):
        axs[1].plot(range(len(ws)), [st.mean(r['sd'] for r in pick(rows, 'C_벽', planner=pl, wall=w)) for w in ws], 'o-', color=col, label=pl)
    axs[1].set_xticks(range(len(ws)))
    axs[1].set_xticklabels([f'{a:g}/{b:g}' for a, b in ws])
    axs[1].set_xlabel('벽 윗면 z / 여유 (mm)')
    axs[1].legend()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, 'fig_delta_wall.png'), dpi=130)
    plt.close(fig)


if __name__ == '__main__':
    main()
