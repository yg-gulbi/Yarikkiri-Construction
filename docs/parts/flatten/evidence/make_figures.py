"""평탄화 증거 그래프 생성: logs/flatten/ 의 실행 로그 → docs/parts/flatten/evidence/img/*.png

python3 docs/parts/flatten/evidence/make_figures.py   (저장소 루트에서)
실행 기록: logs/flatten/<시각>_evid_fig/
"""
import csv
import json
import os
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


def main():
    os.makedirs(OUT, exist_ok=True)
    log = RunLog(LOGS, 'evid', 'fig', 'EVIDENCE', ' '.join(sys.argv), {'out': OUT}, repo=ROOT)
    out, result = {}, 'ok'
    for fn in (e1, e2, e3, e4, e5, e6, e7, e8, e9):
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
