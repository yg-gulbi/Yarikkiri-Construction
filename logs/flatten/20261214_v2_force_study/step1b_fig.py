"""1-b 선별 그림 (2026-12-14): overview_grades.png(실행×x 등급 표) + sheets/<run>.png(실행별 모든 점 ΔFz–z). 실행: python3 step1b_fig.py >> run.log"""
import csv, json, math, statistics as st, time
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager
fp = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; font_manager.fontManager.addfont(fp)
plt.rcParams['font.family'] = font_manager.FontProperties(fname=fp).get_name(); plt.rcParams['axes.unicode_minus'] = False
print('=== step1b_fig start', time.strftime('%F %T'))
S = json.load(open('screen.json')); G = {(s['run'], s['pt']): s for s in S}
COL = {'A': '#2a8a3a', 'B': '#d08a00', 'C': '#c03030'}
runs = sorted({s['run'] for s in S}); xs = sorted({s['x'] for s in S}, reverse=True)
fig, ax = plt.subplots(figsize=(16, 9))
for i, ru in enumerate(runs):
    for s in [s for s in S if s['run'] == ru]:
        j = xs.index(s['x']); ax.add_patch(plt.Rectangle((j, i), 0.95, 0.9, color=COL[s['grade']]))
        ax.text(j + .47, i + .45, s['grade'], ha='center', va='center', color='white', fontsize=7)
ax.set_xlim(0, len(xs)); ax.set_ylim(len(runs), 0)
ax.set_xticks([j + .47 for j in range(len(xs))]); ax.set_xticklabels([f'{x:.0f}' for x in xs], rotation=90, fontsize=8)
ax.set_yticks([i + .45 for i in range(len(runs))]); ax.set_yticklabels(runs, fontsize=8); ax.set_xlabel('x (mm)')
from collections import Counter; c = Counter(s['grade'] for s in S)
ax.set_title(f"surf 251점 선별: A 깨끗 {c['A']} / B 주의 {c['B']} / C 제외 {c['C']}  (C: 정지 1 mm 위 안 끊김·stop_n 아닌 정지, B: 1~3 mm 위 끊김·stop_n 2.0·출발 과도·기준 치우침)")
ax.grid(False); fig.tight_layout(); fig.savefig('overview_grades.png', dpi=120); plt.close(fig)
by = {}
for r in csv.DictReader(open('samples_all.csv')): by.setdefault((r['run'], int(r['pt'])), []).append(r)
for ru in runs:
    pts = sorted(s['pt'] for s in S if s['run'] == ru); n = len(pts); nc = min(7, n); nr = math.ceil(n / nc)
    fig, axs = plt.subplots(nr, nc, figsize=(2.6 * nc, 2.2 * nr), squeeze=False)
    for a in axs.flat: a.axis('off')
    for a, k in zip(axs.flat, pts):
        a.axis('on'); rs = by[(ru, k)]; s = G[(ru, k)]
        b = [r for r in rs if r['phase'] == 'base']; d = [r for r in rs if r['phase'] == 'down']
        zt = float(b[0]['z']); z = [float(r['z']) for r in d]; f = [float(r['fz']) for r in d]; t = [float(r['t']) for r in d]
        air = [fi for zi, fi in zip(z, f) if zt - 2.5 < zi <= zt - 0.5] or [f[0]]; ref = st.mean(air)
        a.plot(z, [v - ref for v in f], color='#1f5fa8', lw=.7)
        for i in range(1, len(t)):
            if t[i] - t[i - 1] > 0.1: a.axvline(z[i], color='#bbb', lw=.5)
        a.axhline(1.0, color='#d33', ls='--', lw=.6); a.axhline(0, color='#555', lw=.4)
        a.set_xlim(zt, z[-1] - .2); a.set_ylim(-1.5, 2.5); a.tick_params(labelsize=6)
        a.set_title(f"점{k} x{s['x']:.0f} [{s['grade']}] 정지 {s['z_end']:.1f}", fontsize=7, color=COL[s['grade']])
        if s['reasons']: a.text(.02, .97, '\n'.join(s['reasons'][:2]), transform=a.transAxes, fontsize=5.5, va='top', color='#444')
    fig.suptitle(f'{ru} surf: ΔFz(공중 평균 기준, N) – 날 높이 z(mm, 왼쪽 위→오른쪽 아래), 회색선 = 끊김', fontsize=9)
    fig.tight_layout(); fig.savefig(f'sheets/{ru}.png', dpi=110); plt.close(fig)
print('saved overview_grades.png, sheets', len(runs), '=== step1b_fig end', time.strftime('%F %T'))
