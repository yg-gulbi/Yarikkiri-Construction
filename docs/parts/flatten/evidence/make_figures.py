"""평탄화 증거 그래프 생성: logs/flatten/ 의 실행 로그 → docs/parts/flatten/evidence/img/*.png

python3 docs/parts/flatten/evidence/make_figures.py   (저장소 루트에서)
실행 기록: logs/flatten/<시각>_evid_fig/
"""
import csv
import json
import math
import os
import re
import statistics as st
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
LOGS = os.path.join(ROOT, 'logs', 'flatten')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'img')
sys.path.insert(0, os.path.join(ROOT, 'ws_cobot1', 'src', 'paving_flatten'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paving_flatten.run_log import RunLog  # noqa: E402
from paving_flatten.stiffness_probe import fit_stiffness  # noqa: E402
from paving_flatten import core, drag_analysis  # noqa: E402

for f in ('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',):
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
                     'grid.color': '#e6e6e6', 'grid.linewidth': 0.8, 'axes.edgecolor': '#9c9c9c',
                     'axes.labelcolor': '#333', 'xtick.color': '#555', 'ytick.color': '#555',
                     'font.size': 10, 'axes.titlesize': 11, 'lines.linewidth': 1.6, 'figure.dpi': 150})
C1, C2, C3, C4 = '#257de0', '#f47230', '#00b894', '#f2a600'   # 범주 색 고정 순서
GRAY, SHADE = '#9c9c9c', '#f1f1f1'


def load(run):
    d = os.path.join(LOGS, run)
    with open(os.path.join(d, 'samples.csv'), encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    summ = json.load(open(os.path.join(d, 'summary.json'), encoding='utf-8'))
    info = json.load(open(os.path.join(d, 'run.json'), encoding='utf-8'))
    return rows, summ, info


def col(rows, k):
    return [float(r[k]) if r.get(k) not in (None, '') else None for r in rows]


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name), bbox_inches='tight')
    plt.close(fig)
    return name


def press_delta(rows, key, t_key='t_rel', base=(2.0, 5.0)):   # 4~5 s 에 응답 끊김이 있는 로그가 있어 3초 창
    t = col(rows, t_key)
    v = col(rows, key)
    b = [x for tt, x in zip(t, v) if x is not None and base[0] <= tt < base[1]]
    m = st.mean(b)
    return t, [None if x is None else x - m for x in v]


# ---------- E1 읽기 주기와 정지 잡음 ----------
def e1():
    rows, summ, _ = load('20261211_190106_s01_static')
    t = col(rows, 't_rel')
    dt = [b - a for a, b in zip(t, t[1:])]
    fx = col(rows, 'ext_tcp_fx')
    fig, ax = plt.subplots(2, 1, figsize=(7, 4.6), sharex=True)
    ax[0].plot(t[1:], [d * 1000 for d in dt], color=C1, lw=1.0)
    ax[0].axhline(st.median(dt) * 1000 * 2.5, color=GRAY, ls='--', lw=1)
    ax[0].text(t[-1], st.median(dt) * 1000 * 2.5, ' 중앙값×2.5', va='bottom', ha='right', color='#555', fontsize=8)
    ax[0].set_ylabel('읽기 간격 (ms)')
    ax[0].set_title(f"정지 상태 읽기 간격 — 중앙값 {st.median(dt) * 1000:.0f} ms, 최대 {max(dt) * 1000:.0f} ms")
    m = st.mean(x for x in fx if x is not None)
    ax[1].plot(t, [None if x is None else x - m for x in fx], color=C1, lw=1.0)
    ax[1].set_ylabel('ext Fx − 평균 (N)')
    ax[1].set_xlabel('시간 (s)')
    sd = st.pstdev(x for x in fx if x is not None)
    ax[1].set_title(f'정지 상태 Fx 잡음 — σ {sd:.3f} N')
    return save(fig, 'e1_rate_noise.png'), {'median_ms': st.median(dt) * 1000, 'max_ms': max(dt) * 1000, 'fx_sd': sd,
                                            'rate_hz': summ.get('rate_hz')}


# ---------- E2 힘 부호 ----------
def e2():
    cases = [('20261211_191305_s01_press', 'ext_tcp_fy', '1단계 "+Y" 밀기 → ext Fy'),
             ('20261211_191323_s01_press', 'ext_tcp_fz', '1단계 "+Z" 밀기 → ext Fz'),
             ('20261212_095623_s01_press', 'ext_tcp_fx', '3단계 +X(바깥쪽) 밀기 → ext Fx'),
             ('20261212_100314_s01_press', 'ext_tcp_fz', '3단계 아래로 누르기 → ext Fz')]
    fig, axs = plt.subplots(2, 2, figsize=(8, 5))
    res = {}
    for ax, (run, key, title) in zip(axs.flat, cases):
        rows, _, info = load(run)
        t, d = press_delta(rows, key)
        ax.axvspan(info['config'].get('press_start', 5), info['config'].get('press_end', 8), color=SHADE, zorder=0)
        ax.plot(t, d, color=C1)
        ax.axhline(0, color=GRAY, lw=0.8)
        pk = [x for tt, x in zip(t, d) if x is not None and 5.5 <= tt < 7.5]
        mean_p = st.mean(pk)
        res[run] = mean_p
        ax.set_title(f'{title}: {mean_p:+.1f} N', fontsize=10)
        ax.set_xlabel('시간 (s), 회색 = 누르는 구간')
        ax.set_ylabel('변화량 (N)')
    return save(fig, 'e2_force_sign.png'), res


# ---------- E3 날 끝 밀기: TCP 좌우와 y_c ----------
def e3():
    runs = [('20261212_095623_s01_press', '가운데', C1), ('20261212_095744_s01_press', '모서리 A (+Y)', C2),
            ('20261212_095759_s01_press', '모서리 B (−Y)', C3)]
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.6), gridspec_kw={'width_ratios': [3, 2]})
    yc = []
    ax[0].axvspan(5, 8, color=SHADE, zorder=0)
    for run, name, c in runs:
        rows, _, _ = load(run)
        t, dmz = press_delta(rows, 'ext_tcp_mz')
        _, dfx = press_delta(rows, 'ext_tcp_fx')
        ax[0].plot(t, dmz, color=c, label=name)
        m = [(f, mz) for tt, f, mz in zip(t, dfx, dmz) if f is not None and mz is not None and 5.5 <= tt < 7.5]
        F, M = st.mean(a for a, _ in m), st.mean(b for _, b in m)
        yc.append((name, -M / F * 1000, c, F, M))
    ax[0].axhline(0, color=GRAY, lw=0.8)
    ax[0].set_xlabel('시간 (s), 회색 = 누르는 구간')
    ax[0].set_ylabel('ext Mz 변화량 (N·m)')
    ax[0].set_title('날 끝 세 곳을 +X로 밀 때 회전 모멘트')
    ax[0].legend(frameon=False, fontsize=8)
    names = [y[0] for y in yc]
    vals = [y[1] for y in yc]
    ax[1].barh(names, vals, color=[y[2] for y in yc], height=0.5)
    for i, v in enumerate(vals):
        ax[1].text(v + (1 if v >= 0 else -1), i, f'{v:+.1f}', va='center', ha='left' if v >= 0 else 'right', fontsize=9)
    for x in (32.5, -32.5):
        ax[1].axvline(x, color=GRAY, ls='--', lw=1)
    ax[1].axvline(0, color='#555', lw=0.8)
    ax[1].set_xlim(-40, 40)
    ax[1].set_xlabel('y_c (mm, +는 왼쪽)  점선 = 모서리에서 5 mm 안쪽')
    ax[1].set_title('저항 중심 y_c = −Mz / Fx')
    ax[1].invert_yaxis()
    return save(fig, 'e3_edge_push_yc.png'), {n: {'y_c_mm': v, 'dFx': F, 'dMz': M} for n, v, _, F, M in yc}


# ---------- E4 같은 자세 반복 ----------
def e4():
    runs = [('20261212_094307_s01_static', '1회'), ('20261212_094538_s01_static', '2회'), ('20261212_095509_s01_static', '3회')]
    axes = ['tool_fx', 'tool_fy', 'tool_fz']
    fig, ax = plt.subplots(figsize=(6, 3.2))
    w = 0.25
    res = {}
    for i, (run, name) in enumerate(runs):
        rows, _, _ = load(run)
        v = [st.mean(x for x in col(rows, a) if x is not None) for a in axes]
        res[name] = v
        ax.bar([j + (i - 1) * w for j in range(3)], v, width=w - 0.03, color=[C1, C2, C3][i], label=name)
    ax.set_xticks(range(3), ['Fx', 'Fy', 'Fz'])
    ax.axhline(0, color='#555', lw=0.8)
    ax.set_ylabel('tool 힘 평균 (N)')
    ax.set_title('홈 자세 정지 측정 3회 (툴 Sk Weight, TCP FLAT PLATE)')
    ax.legend(frameon=False, ncol=3, fontsize=8)
    return save(fig, 'e4_static_repeat.png'), res


# ---------- E5 날 강성 ----------
def stiff(run):
    s = json.load(open(os.path.join(LOGS, run, 'summary.json'), encoding='utf-8'))
    return [(p['travel_actual'], p['force'], p['f'][2]) for p in s['points']], s


def e5():
    a, _ = stiff('20261212_101304_s03_stiff_x')
    b, _ = stiff('20261212_103021_s03_stiff_x')
    fa = fit_stiffness([{'travel': x, 'force': f} for x, f, _ in a if x >= 2.9], -99)
    fb = fit_stiffness([{'travel': x, 'force': f} for x, f, _ in b if x >= 7.9], -99)
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    for pts, fit, c, name, lo in ((a, fa, C1, '0.3 mm 걸침 (101304)', 2.9), (b, fb, C2, '5 mm 걸침 (103021)', 7.9)):
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        ax.plot(xs, ys, color=c, marker='o', ms=4, label=f"{name}: k {fit['k_n_per_mm']:.2f} N/mm")
        xf = [x for x in xs if x >= lo]
        my = st.mean(y for x, y in zip(xs, ys) if x >= lo)
        mx = st.mean(xf)
        ax.plot([min(xf), max(xf)], [my + fit['k_n_per_mm'] * (min(xf) - mx), my + fit['k_n_per_mm'] * (max(xf) - mx)],
                color='#333', lw=1, ls='--')
    ax.axhspan(0, 1.5, color=SHADE, zorder=0)
    ax.text(11, 0.12, '회색: 닿지 않아도 움직이면 생기는 변동 (~0.7 N) 범위', fontsize=8, color='#555', ha='right')
    ax.set_xlabel('고정물 쪽으로 이동한 거리 (mm)')
    ax.set_ylabel('이동을 막는 힘 (N)')
    ax.set_title('날 강성 측정 — 점선 = 직선 맞춤 구간')
    ax.legend(frameon=False, fontsize=8, loc='upper left', bbox_to_anchor=(0, 0.92))
    return save(fig, 'e5_stiffness.png'), {'101304': fa, '103021': fb}


# ---------- E6 무효 측정: 닿지 않음 / 끌림 ----------
def e6():
    n, _ = stiff('20261212_101206_s03_stiff_x')
    d, _ = stiff('20261212_102353_s03_stiff_x')
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    ax[0].plot([p[0] for p in n], [p[1] for p in n], color=C1, marker='o', ms=4, label='막는 힘')
    ax[0].plot([p[0] for p in n], [p[2] for p in n], color=C2, marker='s', ms=4, label='Fz (위로 받치는 힘)')
    ax[0].set_title('101206: 닿지 않음 — 힘이 평평')
    ax[1].plot([p[0] for p in d], [p[1] for p in d], color=C1, marker='o', ms=4, label='막는 힘')
    ax[1].plot([p[0] for p in d], [p[2] for p in d], color=C2, marker='s', ms=4, label='Fz (위로 받치는 힘)')
    ax[1].set_title('102353: 막는 힘이 오르내리고 Fz가 계속 오름')
    for a_ in ax:
        a_.set_xlabel('이동 거리 (mm)')
        a_.axhline(0, color='#555', lw=0.8)
    ax[0].set_ylabel('힘 (N)')
    ax[1].legend(frameon=False, fontsize=8)
    return save(fig, 'e6_invalid_runs.png'), {}


# ---------- E7 돌아온 뒤 기준값 이동 (날 밀림 의심) ----------
def e7():
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.6), gridspec_kw={'width_ratios': [3, 2]})
    rows, s, _ = load('20261212_103021_s03_stiff_x')
    t = col(rows, 't')
    base = [r for r in rows if r['phase'] == 'base']
    for key, c, name in (('ext_fx', C1, 'ext Fx'), ('ext_fz', C2, 'ext Fz')):
        b = st.mean(float(r[key]) for r in base)
        ax[0].plot(t, [float(r[key]) - b for r in rows], color=c, lw=1.0, label=name)
    ph = [r['phase'] for r in rows]
    t_ret = next(tt for tt, p in zip(t, ph) if p == 'return')
    ax[0].axvspan(t_ret, t[-1], color=SHADE, zorder=0)
    ax[0].text(t_ret, ax[0].get_ylim()[1], ' 시작 위치로 돌아온 뒤', va='top', fontsize=8, color='#555')
    ax[0].axhline(0, color='#555', lw=0.8)
    ax[0].set_xlabel('시간 (s)')
    ax[0].set_ylabel('시작 기준값 대비 (N)')
    ax[0].set_title('103021 전체 기록')
    ax[0].legend(frameon=False, fontsize=8, loc='lower left')
    labels = ['Fx', 'Fy', 'Fz']
    r1 = json.load(open(os.path.join(LOGS, '20261212_101304_s03_stiff_x', 'summary.json')))['return_offset']
    r2 = s['return_offset']
    w = 0.36
    ax[1].bar([i - w / 2 for i in range(3)], [r1['f' + k[1]] for k in labels], width=w - 0.03, color=C1, label='101304')
    ax[1].bar([i + w / 2 for i in range(3)], [r2['f' + k[1]] for k in labels], width=w - 0.03, color=C2, label='103021')
    ax[1].set_xticks(range(3), labels)
    ax[1].axhline(0, color='#555', lw=0.8)
    ax[1].set_ylabel('돌아온 뒤 − 시작 (N)')
    ax[1].set_title('돌아온 뒤 남은 힘')
    ax[1].legend(frameon=False, fontsize=8)
    return save(fig, 'e7_return_offset.png'), {'101304': r1, '103021': r2}


# ---------- E8 모의: 지도 방법 ----------
def e8():
    fig, ax = plt.subplots(figsize=(6, 3.2))
    names = ['전체 길이 당기기\n(첫 안)', '짧은 탐침 20 mm\n(모의 결함 수정 전)', '짧은 탐침 20 mm\n(수정 후)']
    mean = [None, 1.71, 0.41]
    mx = [None, 3.07, 4.28]
    xs = range(3)
    ax.bar([x - 0.18 for x in xs[1:]], mean[1:], width=0.33, color=C1, label='칸 평균 오차')
    ax.bar([x + 0.18 for x in xs[1:]], mx[1:], width=0.33, color=C2, label='칸 최대 오차')
    ax.text(0, 0.3, '3번째 높이에서\n힘 한계(30 N) 정지\n→ 지도 못 만듦', ha='center', fontsize=8, color='#333')
    ax.set_xticks(list(xs), names, fontsize=8)
    ax.set_ylabel('지도 오차 (mm)')
    ax.set_title('모의(가정 모델) 지도 오차, 10회')
    ax.axhline(3, color=GRAY, ls='--', lw=1)
    ax.text(2.45, 3.05, '허용 ±3', fontsize=8, color='#555', ha='right')
    ax.legend(frameon=False, fontsize=8)
    return save(fig, 'e8_sim_map.png'), {}


# ---------- E9 x 565 계단: 신호 A(컨트롤러) vs B(관절 토크 계산) ----------
def e9():
    fig, axs = plt.subplots(2, 2, figsize=(9.5, 6.4))
    lo, hi = drag_analysis.BOUNDARY
    rows, _, _ = load('20261212_123715_s04_drag')
    res = {}
    # (a) 공중 두 줄 Fx: 출발 전 정지 값 기준
    ax = axs[0][0]
    for k, ls in ((1, '-'), (2, '--')):
        s = [r for r in rows if r['stroke'] == str(k)]
        base = [r for r in s if r['phase'] == 'base']
        drag = [r for r in s if r['phase'] == 'drag']
        x = [float(r['tcp_x']) for r in drag]
        a0 = st.mean(float(r['ext_fx']) for r in base)
        b0 = st.mean(drag_analysis._wrench_b(r, 453.5)[0] for r in base)
        ax.plot(x, [float(r['ext_fx']) - a0 for r in drag], color=C1, ls=ls, lw=1.1, label=f'A 컨트롤러, 줄 {k}')
        ax.plot(x, [drag_analysis._wrench_b(r, 453.5)[0] - b0 for r in drag], color=C2, ls=ls, lw=1.1,
                label=f'B 관절 토크, 줄 {k}')
    ax.axvspan(lo, hi, color=SHADE, zorder=0)
    ax.invert_xaxis()
    ax.set_xlabel('tcp x (mm), 오른쪽으로 당김 · 회색 = A 제외 구간')
    ax.set_ylabel('Fx − 출발 전 값 (N)')
    ax.set_title('123715 공중 두 줄 Fx')
    ax.set_ylim(-4.5, 12.5)
    ax.legend(frameon=False, fontsize=7, ncol=2, loc='upper center')
    # (b) A 의 Mx·My: x≥565 에서 고정
    ax = axs[0][1]
    s = [r for r in rows if r['stroke'] == '1' and r['phase'] == 'drag']
    x = [float(r['tcp_x']) for r in s]
    for key, c, name in (('ext_mx', C1, 'A Mx'), ('ext_my', C3, 'A My')):
        ax.plot(x, [float(r[key]) for r in s], color=c, lw=1.1, label=name)
        hi_v = [float(r[key]) for r in s if float(r['tcp_x']) >= hi]
        lo_v = [float(r[key]) for r in s if float(r['tcp_x']) < lo]
        res[f'{key}_sd_x_hi'] = st.pstdev(hi_v)
        res[f'{key}_sd_x_lo'] = st.pstdev(lo_v) if len(lo_v) > 1 else None
    ax.axvspan(lo, hi, color=SHADE, zorder=0)
    ax.invert_xaxis()
    ax.set_xlabel('tcp x (mm)')
    ax.set_ylabel('모멘트 (N·m)')
    ax.set_title(f"A 모멘트 표준편차: x≥{hi:.0f} Mx {res['ext_mx_sd_x_hi']:.3f} · My {res['ext_my_sd_x_hi']:.3f}")
    ax.legend(frameon=False, fontsize=8)
    # (c) 위치별 정지 기준 Fx (손 밀기 전 2~5 s)
    ax = axs[1][0]
    cases = [('20261212_115855_s01_press', 'x 654.7 (1)'), ('20261212_120018_s01_press', 'x 654.7 (2)'),
             ('20261212_120227_s01_press', 'x 542.5')]
    va, vb = [], []
    for run, _ in cases:
        rr, _, _ = load(run)
        b = [r for r in rr if 2.0 <= float(r['t_rel']) < 5.0]
        va.append(st.mean(float(r['ext_tcp_fx']) for r in b))
        vb.append(st.mean(core.joint_wrench([float(r[f'q_j{i}']) for i in range(1, 7)],
                                            [float(r[f'tq_external_joint_j{i}']) for i in range(1, 7)], 453.5)[0]
                          for r in b))
    w = 0.36
    ax.bar([i - w / 2 for i in range(3)], va, width=w - 0.03, color=C1, label='A 컨트롤러')
    ax.bar([i + w / 2 for i in range(3)], vb, width=w - 0.03, color=C2, label='B 관절 토크')
    for i, (a_, b_) in enumerate(zip(va, vb)):
        a_t, b_t = (f'{v:+.1f}' if abs(v) >= 0.05 else '0.0' for v in (a_, b_))
        ax.text(i - w / 2, a_, a_t, ha='center', va='bottom' if a_ >= 0 else 'top', fontsize=8)
        ax.text(i + w / 2, b_, b_t, ha='center', va='bottom' if b_ >= 0 else 'top', fontsize=8)
    ax.set_xticks(range(3), [c[1] for c in cases])
    ax.axhline(0, color='#555', lw=0.8)
    ax.set_ylabel('정지 Fx (N)')
    ax.set_title('정지 상태 Fx 기준값 (손 밀기 전)')
    ax.legend(frameon=False, fontsize=8)
    res['press_static_fx'] = {c[1]: {'A': a_, 'B': b_} for c, a_, b_ in zip(cases, va, vb)}
    # (d) 7차 깊이별 저항 (공중 기준선 뺌, A 는 경계 제외)
    ax = axs[1][1]
    an = drag_analysis.analyze_dir(os.path.join(LOGS, '20261212_125945_s04_drag'))
    for name, c, mk in (('A', C1, 'o'), ('B', C2, 's')):
        per = sorted(an['signals'][name]['strokes'].values(), key=lambda v: v['z'], reverse=True)
        zs = [v['z'] for v in per]
        ax.errorbar(zs, [v['R_mean'] for v in per], yerr=[v['R_se'] for v in per], color=c, marker=mk, ms=6,
                    capsize=3, label=f"{'A 컨트롤러' if name == 'A' else 'B 관절 토크'} "
                                     f"({an['signals'][name]['gain_n_per_mm']:+.2f} N/mm)")
        res[f'7th_{name}'] = [(v['z'], v['R_mean'], v['R_se']) for v in per]
    ax.invert_xaxis()
    ax.set_xlabel('날 높이 z (mm), 오른쪽일수록 깊음 · 오차 막대 = 칸 표준오차')
    ax.set_ylabel('저항 − 공중 (N)')
    ax.set_title('125945 깊이별 저항 (깊이마다 1줄)')
    ax.legend(frameon=False, fontsize=8)
    return save(fig, 'e9_x565_step_ab.png'), res


def _stroke_profile(rows, k, get, bin_mm=10.0, x0=None, skip=20.0, end_skip=10.0, length=None):
    """줄 k: 출발 전 정지 값을 뺀 (R=Fx 부호 맞춤, Fz) 의 x 칸 평균."""
    s = [r for r in rows if r['stroke'] == str(k)]
    base = [r for r in s if r['phase'] == 'base']
    drag = [r for r in s if r['phase'] == 'drag']
    t = [st.mean(get(r)[i] for r in base) for i in range(6)]
    xs0 = st.mean(float(r['tcp_x']) for r in base) if x0 is None else x0
    xs1 = xs0 - length if length else float(drag[-1]['tcp_x'])
    b = {}
    for r in drag:
        x = float(r['tcp_x'])
        if abs(x - xs0) < skip or abs(x - xs1) < end_skip:
            continue
        w = get(r)
        b.setdefault(int(x // bin_mm * bin_mm + bin_mm / 2), []).append((w[0] - t[0], w[2] - t[2]))
    return {x: (st.mean(v[0] for v in vv), st.mean(v[1] for v in vv)) for x, vv in b.items()}


# ---------- E10 깊이 시험 (실측 윗면 기준, 깊이마다 3줄) ----------
def e10():
    run = '20261212_174230_s04_drag'
    an = drag_analysis.analyze_dir(os.path.join(LOGS, run))
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.8), gridspec_kw={'width_ratios': [2, 3]})
    res = {}
    for j, (name, c, mk) in enumerate((('A', C1, 'o'), ('B', C2, 's'))):
        per = an['signals'][name]['strokes']
        for d, xpos in ((10.2, 0), (11.2, 1)):
            v = [p_['R_mean'] for p_ in per.values() if p_['depth'] == d]
            xx = [xpos + (j - 0.5) * 0.3 + (i - 1) * 0.05 for i in range(len(v))]
            ax[0].scatter(xx, v, color=c, marker=mk, s=36, zorder=3,
                          label=('A 컨트롤러' if name == 'A' else 'B 관절 토크') if d == 10.2 else None)
            ax[0].hlines(st.mean(v), xpos + (j - 0.5) * 0.3 - 0.1, xpos + (j - 0.5) * 0.3 + 0.1, color=c, lw=2)
            res[f'{name}_{d}'] = v
    ax[0].set_xticks([0, 1], ['z 11.0\n(윗면 약 1 mm 아래)', 'z 10.0\n(약 2 mm 아래)'])
    ax[0].axhline(0, color='#555', lw=0.8)
    ax[0].set_ylabel('저항 − 공중 줄 (N)')
    gA = an['signals']['A']
    ax[0].set_title(f"줄별 저항 (가로선 = 평균) · A 기울기 {gA['gain_n_per_mm']:+.2f}±{gA['gain_se']:.2f} N/mm")
    ax[0].legend(frameon=False, fontsize=8, loc='upper left')
    rows, _, info = load(run)
    length = info['config'].get('length_mm')
    get = lambda r: [float(r[f'ext_{a}']) for a in drag_analysis.FT]  # noqa: E731
    air = _stroke_profile(rows, 1, get, bin_mm=5.0, length=length)
    lo, hi = drag_analysis.BOUNDARY
    for k in range(2, 8):
        pr = _stroke_profile(rows, k, get, bin_mm=5.0, length=length)
        xs = sorted(x for x in pr if x in air)
        d = an['strokes'][k]['depth']
        ys = [float('nan') if lo <= x < hi else pr[x][0] - air[x][0] for x in xs]   # 계단 구간은 선을 끊는다
        ax[1].plot(xs, ys, color=C1 if d == 10.2 else C3, marker='o', ms=3, lw=1.2,
                   label=('z 11.0' if d == 10.2 else 'z 10.0') if k in (2, 3) else None)
    ax[1].axvspan(lo, hi, color=SHADE, zorder=0)
    ax[1].invert_xaxis()
    ax[1].axhline(0, color='#555', lw=0.8)
    ax[1].set_xlabel('tcp x (mm), 오른쪽으로 당김 · 회색 = 계단 구간 제외')
    ax[1].set_ylabel('A 저항 − 공중 (N)')
    ax[1].set_title('A 신호, 5 mm 칸별 저항 (6줄) · 공중 줄 샘플이 x 536~603 만 있어 그 구간만')
    ax[1].legend(frameon=False, fontsize=8)
    return save(fig, 'e10_depth_test.png'), res


# ---------- E11 자갈 윗면 찍기 (surface_probe) ----------
def e11():
    run = '20261212_172924_s04_surf'
    d = os.path.join(LOGS, run)
    with open(os.path.join(d, 'samples.csv'), encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    summ = json.load(open(os.path.join(d, 'summary.json'), encoding='utf-8'))
    fig, axs = plt.subplots(1, 4, figsize=(10, 3.6), sharey=True)
    res = {}
    for ax, pt, c in zip(axs, summ['points'], (C1, C2, C3, C4)):
        k = str(pt['point'])
        dn = [r for r in rows if r['point'] == k and r['phase'] == 'down']
        z = [float(r['tcp_z']) for r in dn]
        fa = [float(r['ext_fz']) for r in dn]
        fb = [float(r['jw_fz']) for r in dn]
        zt = 21.2
        ia = [i for i, zz in enumerate(z) if zt - 2.5 < zz <= zt - 0.5]
        ra, rb = st.mean(fa[i] for i in ia), st.mean(fb[i] for i in ia)
        ax.plot([v - ra for v in fa], z, color=c, lw=1.2, label='A Fz')
        ax.plot([v - rb for v in fb], z, color='#555', lw=0.9, ls='--', label='B Fz')
        idx = [i for i, zz in enumerate(z) if zz <= zt - 2.5]
        from paving_flatten.surface_probe import find_contact
        zc = find_contact([z[i] for i in idx], [fa[i] - ra for i in idx], 0.5, 5)
        res[k] = {'x': pt['x'], 'z_contact_recomputed': zc, 'z_contact_logged': pt['z_contact']}
        ax.axvline(0.5, color=GRAY, ls=':', lw=1)
        gaps = [(z[i], z[i + 1]) for i in range(len(z) - 1) if z[i] - z[i + 1] > 0.5 and z[i + 1] < zt - 2.5]
        for g0, g1 in gaps:   # 응답 끊김으로 샘플이 없는 높이
            ax.axhspan(g1, g0, color='#ececec', zorder=0)
            ax.text(-0.9, (g0 + g1) / 2, f'샘플 없음\n{g0:.1f}~{g1:.1f}', fontsize=7, va='center', color='#555')
        res[k + '_gaps'] = gaps
        ax.axhspan(6.2, 7.2, color='#f6d5d5', zorder=0)
        if zc is not None:
            ax.axhline(zc, color=c, ls='--', lw=1)
            ax.text(2.4, zc + 0.3, f'z {zc:.1f}\n(스터드 위 {zc - 6.2:.1f})', fontsize=8, ha='right')
        else:
            ax.text(2.4, 15, '판정 없음\n(잡음 1샘플로\nz 18.2 에서 멈춤)', fontsize=8, ha='right')
        ax.set_title(f"x {pt['x']:.0f}", fontsize=10)
        ax.set_xlabel('ΔFz (N)')
        ax.set_xlim(-1, 2.6)
    axs[0].set_ylabel('날 높이 z (mm) · 빨간 띠 = 스터드~바닥 한계')
    axs[0].set_ylim(6, 22)
    axs[0].legend(frameon=False, fontsize=8, loc='upper right')
    fig.suptitle('내려가며 Fz 변화 (점선 0.5 N = 닿음 판정, 개선한 판정으로 재계산)', fontsize=11)
    return save(fig, 'e11_surface_probe.png'), res


# ---------- E12 공중 sweep x 655 → 520 ----------
def e12():
    run = '20261212_171228_s04_drag'
    rows, _, info = load(run)
    length = info['config'].get('length_mm')
    ga = lambda r: [float(r[f'ext_{a}']) for a in drag_analysis.FT]  # noqa: E731
    gb = lambda r: drag_analysis._wrench_b(r, 453.5)  # noqa: E731
    pa = _stroke_profile(rows, 1, ga, bin_mm=5.0, skip=0.0, end_skip=0.0, length=length)
    pb = _stroke_profile(rows, 1, gb, bin_mm=5.0, skip=0.0, end_skip=0.0, length=length)
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.4), sharex=True)
    xs = sorted(pa)
    for j, lab in ((0, 'Fx'), (1, 'Fz')):
        ax[j].plot(xs, [pa[x][j] for x in xs], color=C1, marker='o', ms=2.5, lw=1.2, label='A 컨트롤러')
        ax[j].plot(xs, [pb[x][j] for x in xs if x in pb], color=C2, marker='s', ms=2.5, lw=1.2, label='B 관절 토크')
        ax[j].axvspan(*drag_analysis.BOUNDARY, color=SHADE, zorder=0)
        ax[j].axhline(0, color='#555', lw=0.8)
        ax[j].set_ylabel(f'{lab} − 출발 전 (N)')
        ax[j].set_xlabel('tcp x (mm), 오른쪽으로 당김')
    ax[0].invert_xaxis()
    z = [float(r['tcp_z']) for r in rows if r['phase'] == 'drag']
    ax[0].set_title(f'공중 sweep Fx (z {min(z):.2f}~{max(z):.2f}, 자갈 위 약 2 mm)')
    ax[1].set_title('Fz — 두 신호에 함께 나타나는 국소 증가 없음')
    ax[0].legend(frameon=False, fontsize=8)
    return save(fig, 'e12_air_sweep.png'), {'z_min': min(z), 'z_max': max(z)}


def _q3_step(rs, thr=3.0, n=3, win=20):
    """Fx 가 직전 win 샘플 중앙값보다 thr N 이상 n 샘플 연속 높아지는 첫 지점 (x<600)"""
    fx = [float(r['ext_fx']) for r in rs]
    for i in range(win, len(rs) - n):
        if float(rs[i]['tcp_x']) >= 600:
            continue
        ref = st.median(fx[i - win:i])
        if all(fx[i + m] - ref > thr for m in range(n)):
            return i, ref
    return None, None


def e13():
    """A 신호 Fx 계단: x 가 아니라 관절3 각도에 묶여 있는지 (q 가 기록된 모든 당기기)"""
    import glob
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.6), sharey=True)
    pts = []
    for d in sorted(glob.glob(os.path.join(LOGS, '2026121*_s04_drag'))):
        f = os.path.join(d, 'samples.csv')
        if not os.path.exists(f):
            continue
        rows = list(csv.DictReader(open(f, encoding='utf-8')))
        if not rows or 'q3' not in rows[0]:
            continue
        for k in sorted({r['stroke'] for r in rows}, key=int):
            rs = [r for r in rows if r['stroke'] == k and r['phase'] == 'drag']
            if len(rs) < 40:
                continue
            i, ref = _q3_step(rs)
            if i is None:
                continue
            z = float(rs[0]['tcp_z'])
            pts.append({'run': os.path.basename(d)[:15], 'stroke': int(k), 'z': z, 'x': float(rs[i]['tcp_x']),
                        'q2': float(rs[i]['q2']), 'q3': float(rs[i]['q3']), 'q5': float(rs[i]['q5']),
                        'dfx': float(rs[i]['ext_fx']) - ref})
            c = C1 if z >= 15 else C2
            sel = rs[max(0, i - 60):i + 60]
            dfx = [float(r['ext_fx']) - ref for r in sel]
            ax[0].plot([float(r['tcp_x']) for r in sel], dfx, color=c, lw=0.8, alpha=0.6)
            ax[1].plot([float(r['q3']) for r in sel], dfx, color=c, lw=0.8, alpha=0.6)
    xs = [p['x'] for p in pts]
    qs = [p['q3'] for p in pts]
    ax[0].invert_xaxis()
    ax[0].set_xlabel('tcp x (mm), 오른쪽으로 당김')
    ax[1].set_xlabel('관절3 각도 q3 (°)')
    ax[0].set_ylabel('A Fx − 계단 직전 (N)')
    ax[0].set_title(f'x 기준: 계단 위치 {min(xs):.1f}~{max(xs):.1f} mm로 퍼짐')
    ax[1].set_title(f'q3 기준: {min(qs):.2f}~{max(qs):.2f}°에 모임')
    ax[0].plot([], [], color=C1, label='z ≥ 15 (공중·얕음)')
    ax[0].plot([], [], color=C2, label='z < 15 (자갈 안)')
    ax[0].legend(frameon=False, fontsize=8)
    fig.suptitle(f'당기기 {len(pts)}줄 (12-12 오전~오후, 시작 x 597~660, z 8~21)', fontsize=10)
    return save(fig, 'e13_fx_step_q3.png'), {'n': len(pts), 'x': [min(xs), max(xs)], 'q3': [min(qs), max(qs)],
                                              'q3_sd': st.pstdev(qs), 'x_sd': st.pstdev(xs), 'points': pts}


def _bins_A(rows, k, cfg, x0_len, bin_mm=5.0, skip=20.0, end_skip=10.0):
    """drag_analysis 와 같은 방식의 줄 k 칸별 (R, M) — A 신호"""
    rs = [r for r in rows if r['stroke'] == str(k)]
    base = [r for r in rs if r['phase'] == 'base']
    drag = [r for r in rs if r['phase'] == 'drag']
    get = lambda r: [float(r[f'ext_{a}']) for a in drag_analysis.FT]  # noqa: E731
    tare = [st.mean(get(r)[i] for r in base) for i in range(6)]
    x0 = st.mean(float(r['tcp_x']) for r in base)
    x1 = x0 - x0_len
    b = {}
    for r in drag:
        x = float(r['tcp_x'])
        if abs(x - x0) < skip or abs(x - x1) < end_skip:
            continue
        b.setdefault(math.floor(x / bin_mm) * bin_mm, []).append(core.resistance(cfg, get(r), tare, -1))
    return {x: (st.mean(v[0] for v in vv), st.mean(v[1] for v in vv)) for x, vv in b.items()}


def e14():
    """5단계 좌우 쏠림: 줄별 y_c 와 칸별 (R, M)"""
    run = '20261213_102624_s04_drag'
    rows, _, info = load(run)
    c = info['config']
    cfg = {'force': {'sign': c['force_sign']}, 'plate': {'tcp_offset_y': c['tcp_offset_y']}}
    an = json.load(open(os.path.join(LOGS, run, 'analysis.json'), encoding='utf-8'))['signals']['A']
    labels = c['labels']
    air = _bins_A(rows, 1, cfg, c['length_mm'])
    keep = lambda b: not (drag_analysis.BOUNDARY[0] <= b < drag_analysis.BOUNDARY[1])  # noqa: E731
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.6))
    col = {'left': C1, 'right': C2}
    half = 75.0 / 4
    for j, (lab, sgn) in enumerate((('left', 1), ('right', -1))):
        ax[0].axhspan(sgn * half - 10, sgn * half + 10, color=col[lab], alpha=0.10, lw=0)
        ax[0].axhline(sgn * half, color=col[lab], lw=0.8, ls='--')
        v = an['y_c_by_label'][lab]['values']
        ax[0].plot([j] * len(v), v, 'o', color=col[lab], ms=7, mec='white', mew=1.5)
        m = st.mean(v)
        ax[0].plot([j - 0.2, j + 0.2], [m, m], color='#333', lw=1.6)
        ax[0].annotate(f'평균 {m:+.1f}', (j + 0.22, m), va='center', fontsize=8, color='#333')
    ax[0].axhline(0, color='#555', lw=0.8)
    ax[0].set_xticks([0, 1], ['left (+Y 절반)', 'right (−Y 절반)'])
    ax[0].set_xlim(-0.5, 1.8)
    ax[0].set_ylabel('y_c (mm, +는 왼쪽)')
    ax[0].set_title('줄별 y_c (A). 점선 ±18.75, 띠 ±10 = 크기 기준')
    pts = {'left': [], 'right': []}
    for k in range(2, 8):
        lab = labels[k - 1]
        b = _bins_A(rows, k, cfg, c['length_mm'])
        for x in b:
            if x in air and keep(x):
                pts[lab].append((b[x][0] - air[x][0], b[x][1] - air[x][1]))
    fit = {}
    for lab, pp in pts.items():
        R = [p[0] for p in pp]
        M = [p[1] * 1000 for p in pp]
        ax[1].plot(R, M, 'o', color=col[lab], ms=4, alpha=0.75, label=lab)
        mr, mm = st.mean(R), st.mean(M)
        sl = sum((r - mr) * (m - mm) for r, m in zip(R, M)) / sum((r - mr) ** 2 for r in R)
        fit[lab] = {'n': len(R), 'slope_mm': -sl, 'intercept_nmm': mm - sl * mr, 'ratio_mm': -mm / mr}
    rr = [0, max(p[0] for pp in pts.values() for p in pp)]
    for lab, sgn in (('left', 1), ('right', -1)):
        ax[1].plot(rr, [-sgn * half * r for r in rr], color=col[lab], lw=1, ls='--')
    ax[1].axhline(0, color='#555', lw=0.8)
    ax[1].set_xlabel('R = 저항 Fx − 공중 (N)')
    ax[1].set_ylabel('M = Mz − 공중 (N·mm)')
    ax[1].set_title('5 mm 칸별 (R, M). 점선 = y_c ±18.75 기대선')
    ax[1].legend(frameon=False, fontsize=8)
    return save(fig, 'e14_left_right_yc.png'), {'fit': fit, 'y_c': {k: an['y_c_by_label'][k] for k in ('left', 'right')}}


def e15(run='20261213_105330_s04_drag', surf='20261213_104724_s04_surf', out_name='e15_level_map.png'):
    """7단계 높이 지도: 칸별 높이마다 저항, 추정 윗면 vs surface_probe"""
    an = drag_analysis.analyze_dir(os.path.join(LOGS, run))
    lm = an['level_map']
    truth = {}
    for ln in open(os.path.join(LOGS, surf, 'events.log'), encoding='utf-8'):
        if '[surf]' in ln and '닿은 z' in ln:
            x = float(ln.split(' x ')[1].split(':')[0])
            truth[x] = float(ln.split('닿은 z ')[1].split()[0])
    cells = {620.0: ('C1 (x 620→575)', [605.0, 590.0], C1), 555.0: ('C2 (x 555→510)', [540.0, 525.0], C2)}
    a = 0.20
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.6))
    out = {}
    for seg, (name, pts, c) in cells.items():
        cell = lm.get(seg) if seg in lm else lm.get(str(seg))
        lv = cell['levels']
        zs = [v['z'] for v in lv]
        ax[0].plot(zs, [v['R'] for v in lv], 'o-', color=c, ms=6, mec='white', mew=1.2, label=name)
        tz = st.mean(truth[x] for x in pts)
        zz = [min(zs) - 0.2, tz]
        ax[0].plot(zz, [a * (tz - z) for z in zz], color=c, lw=0.9, ls=':')
        out[name] = {'h': cell['h'], 'truth_mean': tz, 'truth_pts': [truth[x] for x in pts], 'err': cell['h'] - tz,
                     'thr': cell['thr_n'], 'R_on': cell['R_on'], 'z_on': cell['z_on']}
    ax[0].axhline(lm[620.0]['thr_n'] if 620.0 in lm else 0.2, color='#555', lw=0.8, ls='--')
    ax[0].annotate('문턱 0.2 N', (14.2, 0.24), fontsize=8, color='#555', ha='right')
    ax[0].invert_xaxis()
    ax[0].set_xlabel('당긴 높이 z (mm), 위 → 아래 순서')
    ax[0].set_ylabel('R = 저항 − 공중 (N)')
    ax[0].set_title('높이마다 저항 (점선: a 0.20 × 실측 윗면 아래 깊이)')
    ax[0].legend(frameon=False, fontsize=8)
    for i, (name, v) in enumerate(out.items()):
        c = C1 if i == 0 else C2
        ax[1].plot([i - 0.08] * 2, v['truth_pts'], 's', color=GRAY, ms=6, mfc='white')
        ax[1].plot([i - 0.08], [v['truth_mean']], 's', color=GRAY, ms=7)
        ax[1].plot([i + 0.08], [v['h']], 'o', color=c, ms=8, mec='white', mew=1.5)
        ax[1].annotate(f"추정 {v['h']:.2f}\n실측 평균 {v['truth_mean']:.2f}\n차이 {v['err']:+.2f} mm", (i + 0.15, v['h']),
                       fontsize=8, va='center', color='#333')
    ax[1].set_xticks([0, 1], list(out))
    ax[1].set_xlim(-0.4, 1.9)
    ax[1].set_ylabel('자갈 윗면 z (mm)')
    ax[1].set_title('추정 윗면(●) vs surface_probe(□ 점, ■ 평균)')
    return save(fig, out_name), out


def e16():
    """7단계 높이 지도 2차 (C1 을 높게, z 8.2 추가)"""
    return e15('20261213_110857_s04_drag', '20261213_110450_s04_surf', 'e16_level_map_2.png')


def _surf_pts(run, floor=6.2):
    """surface_probe → [(x, z, 상태)] 상태: ok / empty(하한까지 닿지 않음 → z 하한) / fail"""
    d = json.load(open(os.path.join(LOGS, run, 'summary.json'), encoding='utf-8'))
    out = []
    for q in d['points']:
        if q['z_contact'] is not None:
            out.append((q['x'], q['z_contact'], 'ok'))
        elif q['stop_reason'] == 'floor':
            out.append((q['x'], floor + 1.0, 'empty'))
        else:
            out.append((q['x'], None, 'fail'))
    return out


def e17(pre_run='20261213_113131_s04_surf', post_run='20261213_113721_s04_surf', passes=(14.31, 13.31, 12.31),
        strokes=((658, 372),), title='한쪽 쓸기 3번', out_name='e17_flatten_one_way.png'):
    """9a 간단 평탄화: 전후 윗면 (기본: 1차 한쪽 쓸기 658→372, 3번)"""
    pre, post = _surf_pts(pre_run), _surf_pts(post_run)
    fig, ax = plt.subplots(figsize=(9.5, 3.8))
    ax.axhspan(5.2, 6.2, color=SHADE, zorder=0)
    ax.annotate('스터드 윗면 6.2', (650, 5.6), fontsize=8, color='#555')
    for z in passes:
        for a_, b_ in strokes:
            ax.annotate('', xy=(b_, z), xytext=(a_, z), arrowprops=dict(arrowstyle='->', color=C4, lw=0.9), zorder=1)
    ax.annotate('쓸기 높이 ' + ' / '.join(f'{z:.1f}' for z in passes) + ' (' + ', '.join(f'{a_}→{b_}' for a_, b_ in strokes) + ')',
                (655, passes[0] + 0.3), fontsize=8, color='#8a6100')
    for pts, c, lab, mk in ((pre, GRAY, '전', 's'), (post, C1, '후', 'o')):
        xs = [p[0] for p in pts if p[2] != 'fail']
        zs = [p[1] for p in pts if p[2] != 'fail']
        ax.plot(xs, zs, color=c, lw=1.4, zorder=2, label=lab)
        for x, z, st_ in pts:
            if st_ == 'ok':
                ax.plot(x, z, mk, color=c, ms=7, mec='white', mew=1.2, zorder=3)
            elif st_ == 'empty':
                ax.plot(x, z, mk, color=c, ms=7, mfc='white', mew=1.5, zorder=3)
            else:
                ax.plot(x, 6.6, 'x', color=c, ms=7, zorder=3)
    ax.plot([], [], 's', color=GRAY, mfc='white', label='빈 곳 (하한 7.2까지 닿지 않음)')
    ax.plot([], [], 'x', color=GRAY, label='측정 실패')
    for xw in (362.1, 666.9):
        ax.axvline(xw, color='#555', lw=1.2)
    ax.invert_xaxis()
    ax.set_xlabel('x (mm) — 왼쪽이 먼 쪽 벽 666.9, 오른쪽이 가까운 쪽 벽 362.1 (작업맵)')
    ax.set_ylabel('자갈 윗면 z (mm)')
    def stat(pts):
        v = [p[1] for p in pts if p[2] != 'fail']
        m = st.mean(v)
        return m, st.pstdev(v), max(v) - min(v), len(v)
    a, b = stat(pre), stat(post)
    ax.set_title(f'{title}: σ {a[1]:.2f} → {b[1]:.2f} mm, 범위 {a[2]:.1f} → {b[2]:.1f} mm, 평균 {a[0]:.2f} → {b[0]:.2f} (빈 곳 = 7.2 포함)')
    ax.legend(frameon=False, fontsize=8, loc='upper right', ncol=4)
    return save(fig, out_name), {'pre': pre, 'post': post, 'pre_stat': a, 'post_stat': b}



def e18():
    """9a 간단 평탄화 2차: 양쪽에서 가운데로 (658→505 당기기, 365→525 밀기) × 3 높이"""
    return e17('20261213_114643_s04_surf', '20261213_115339_s04_surf', (14.02, 13.02, 12.02), ((658, 505), (365, 525)),
               '양쪽 쓸기 3번', 'e18_flatten_two_way.png')


# 12-13 평탄화 시도 (scraper_pick action:=flatten): (차, 상위 실행, 전 측정, 쓸기, 후 측정, 방식)
TRIALS = [
    (1, '113046', '113131', '113431', '113721', '한쪽 쓸기 658→372, 높이 평균+2/+1/0'),
    (2, '114457', '114643', '114947', '115339', '양쪽에서 가운데로, 평균+2/+1/0'),
    (3, '120451', '120531', '121033', '121430', '2차와 같음, 측정 14점'),
    (4, '122201', '122531', '123043', '123451', 'flat_rel [2, 0.5, 0], 끝 x 360'),
    (5, '125723', '125802', '130630', '131049', '3구간 당기기 + 가운데서 양쪽, 승인 화면'),
    (6, '132247', '132327', '132827', None, '측정 T 한 높이로 3번'),
    (7, '142322', '142419', '143150', '143720', '9b 계획 쓸기 T + 마무리 왕복 T+0.5'),
    (8, '144757', '144859', '145645', None, '9b 계획 T+0.5 + 마무리 같은 방향 T 2번'),
    (9, '165336', '165447', '170144', '170458', '8차와 같음, 측정 27점'),
    (10, '172306', '172456', '173150', '173514', '계획·마무리 T+2, flat_drag_mm 2'),
    (11, '174209', '174300', '174948', '175252', '10차 + flat_end_margin 20'),
]


def _trial_pts(run):
    """{x: z} — 빈 곳(하한까지 닿지 않음)은 7.2, 측정 실패는 뺌 (E17 과 같은 규칙)."""
    return {x: z for x, z, s in _surf_pts('20261213_' + run + '_s04_surf') if s != 'fail'}


def _res(run):
    return json.load(open(os.path.join(LOGS, run, 'run.json'), encoding='utf-8')).get('result')


def e21():
    """9a 평탄화 시도 1~11차 (12-13) 전후 윗면. 비교는 전·후 모두 잰 공통 x 만."""
    rows = []
    fig, axs = plt.subplots(4, 3, figsize=(13, 11), sharey=True)
    for ax, (n, par, pre, drg, post, how) in zip(axs.flat, TRIALS):
        a = _trial_pts(pre)
        b = _trial_pts(post) if post else {}
        dsum = json.load(open(os.path.join(LOGS, f'20261213_{drg}_s04_drag', 'summary.json'), encoding='utf-8'))
        rmax = max([s['stats']['R_max'] for s in dsum.get('strokes', []) if s.get('stats')] or [float('nan')])
        common = sorted(set(a) & set(b))
        r = {'n': n, 'parent': f'20261213_{par}_scr_flatten', 'pre': f'20261213_{pre}_s04_surf', 'drag': f'20261213_{drg}_s04_drag',
             'post': f'20261213_{post}_s04_surf' if post else None, 'how': how, 'pre_n': len(a), 'post_n': len(b),
             'common': len(common), 'strokes': len(dsum.get('strokes', [])), 'R_max': rmax,
             'drag_result': _res(f'20261213_{drg}_s04_drag'), 'post_result': _res(f'20261213_{post}_s04_surf') if post else '측정 안 함'}
        if len(common) >= 3:
            A, B = [a[x] for x in common], [b[x] for x in common]
            r.update(sd=(st.pstdev(A), st.pstdev(B)), rng=(max(A) - min(A), max(B) - min(B)), mean=(st.mean(A), st.mean(B)))
        rows.append(r)
        ax.axhspan(5.2, 7.2, color=SHADE, zorder=0)
        xs = sorted(a, reverse=True)
        ax.plot(xs, [a[x] for x in xs], 's-', color=GRAY, ms=3.5, lw=1, label='전')
        if b:
            xb = sorted(b, reverse=True)
            ax.plot(xb, [b[x] for x in xb], 'o-', color=C1, ms=3.5, lw=1.2, label='후')
        ax.invert_xaxis() if not ax.xaxis_inverted() else None
        t = f'{n}차 {par[:2]}:{par[2:4]} — {how}'
        if 'sd' in r:
            t += f'\nσ {r["sd"][0]:.2f} → {r["sd"][1]:.2f}, 범위 {r["rng"][0]:.1f} → {r["rng"][1]:.1f} (공통 {len(common)}점)'
        else:
            t += f'\n후 측정 {"없음" if not post else f"공통 {len(common)}점뿐"} ({str(r["post_result"] if post else r["drag_result"])[:28]})'
        ax.set_title(t, fontsize=8.5, loc='left')
        ax.set_xlim(665, 355)
    ax = axs.flat[11]
    ok = [r for r in rows if 'sd' in r]
    xi = range(len(ok))
    ax.bar([i - 0.2 for i in xi], [r['sd'][0] for r in ok], 0.4, color=GRAY, label='전 σ')
    ax.bar([i + 0.2 for i in xi], [r['sd'][1] for r in ok], 0.4, color=C1, label='후 σ')
    ax.set_xticks(list(xi), [f'{r["n"]}차' for r in ok])
    ax.set_title('공통 점 σ (mm) 전 → 후', fontsize=9, loc='left')
    ax.legend(frameon=False, fontsize=8)
    ax.tick_params(labelleft=True)
    axs.flat[0].legend(frameon=False, fontsize=8)
    for a_ in axs[:, 0]:
        a_.set_ylabel('윗면 z (mm)')
    fig.suptitle('12-13 평탄화 시도 1~11차: 전(회색)·후(파랑) 윗면, x 는 먼 쪽(왼쪽) → 가까운 쪽. 회색 띠: 하한 7.2 아래(빈 곳은 7.2)', fontsize=10)
    return save(fig, 'e21_flatten_trials.png'), rows


def e22():
    """12-11~12-13 로봇 실행의 결과 분류 (run_notes.classify)."""
    from run_notes import classify, read_events   # 같은 폴더
    runs = sorted(r for r in os.listdir(LOGS) if re.match(r'2026121[1-3]_\d{6}_', r) and '_evid_' not in r and os.path.exists(os.path.join(LOGS, r, 'run.json')))
    cats = {}
    for r in runs:
        info = json.load(open(os.path.join(LOGS, r, 'run.json'), encoding='utf-8'))
        res = info.get('result') or ('미종료' if not info.get('end') else '?')
        c = classify(res, read_events(os.path.join(LOGS, r)))[0]
        cats.setdefault(c, {}).setdefault(r[:8], []).append(r)
    order = sorted(cats, key=lambda c: -sum(len(v) for v in cats[c].values()))
    days = ['20261211', '20261212', '20261213']
    fig, ax = plt.subplots(figsize=(9.5, 6))
    left = [0] * len(order)
    for d_, c_ in zip(days, (C4, C2, C1)):
        v = [len(cats[c].get(d_, [])) for c in order]
        ax.barh(range(len(order)), v, left=left, color=c_, label=f'{d_[4:6]}-{d_[6:]}')
        left = [a + b for a, b in zip(left, v)]
    for i, tot in enumerate(left):
        ax.text(tot + 0.4, i, str(tot), va='center', fontsize=8)
    ax.set_yticks(range(len(order)), order)
    ax.invert_yaxis()
    ax.set_xlabel('실행 수')
    ax.set_title(f'12-11~12-13 로봇 실행 {len(runs)}개의 결과 분류 (run.json result + events.log ERROR 문구)', fontsize=10)
    ax.legend(frameon=False)
    return save(fig, 'e22_run_outcomes.png'), {c: {d_: v for d_, v in cats[c].items()} for c in order}


def main():
    os.makedirs(OUT, exist_ok=True)
    log = RunLog(LOGS, 'evid', 'fig', 'EVIDENCE', ' '.join(sys.argv), {'out': OUT}, repo=ROOT)
    out, result = {}, 'ok'
    fns = (e1, e2, e3, e4, e5, e6, e7, e8, e9, e10, e11, e12, e13, e14, e15, e16, e17, e18, e21, e22)
    pick = sys.argv[1:]   # 예: make_figures.py e21 e22 (없으면 전부)
    for fn in [f for f in fns if not pick or f.__name__ in pick]:
        try:
            name, data = fn()
            out[fn.__name__] = {'file': name, 'data': data}
            log.event('INFO', f'{fn.__name__} -> {name}')
            print(fn.__name__, name)
        except Exception as e:  # noqa: BLE001
            result = 'partial'
            log.event('ERROR', f'{fn.__name__}: {type(e).__name__}: {e}')
            print(fn.__name__, 'ERROR', e)
    log.finish(result, out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:3000])


if __name__ == '__main__':
    main()
