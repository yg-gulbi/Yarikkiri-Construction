"""E18 그림 (2026-12-13): 왼쪽 = 기존 측정 로그의 샘플 간격(>0.1 s) 분포, 오른쪽 = 서비스 직접 측정 응답 시간."""
import csv, glob, sys, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
for f in fm.findSystemFonts():
    if 'NotoSansCJK' in f or 'NanumGothic' in f: fm.fontManager.addfont(f); plt.rcParams['font.family'] = fm.FontProperties(fname=f).get_name(); break
root, out = sys.argv[1], sys.argv[2]
gaps = []
for f in glob.glob(f'{root}/*_s04_surf/samples.csv') + glob.glob(f'{root}/*_s04_drag/samples.csv'):
    rows = list(csv.DictReader(open(f)))
    for a, b in zip(rows, rows[1:]):
        if (a.get('phase'), a.get('point', a.get('stroke'))) != (b.get('phase'), b.get('point', b.get('stroke'))): continue
        d = float(b['t']) - float(a['t'])
        if d > 0.1: gaps.append(d)
lat = [float(r['latency_s']) for r in csv.DictReader(open('rt_latency.csv'))]
fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
bins = [i * 0.1 for i in range(1, 37)]
ax[0].hist(gaps, bins=bins, color='#4c72b0')
for x, t, yf in ((0.5, '읽기 대기 0.5 s', 0.9), (1.0, '동작 확인 대기 1.0 s', 0.6)):
    ax[0].axvline(x, color='#c44e52', ls='--', lw=1); ax[0].text(x + 0.03, ax[0].get_ylim()[1] * yf, t, color='#c44e52', fontsize=8)
ax[0].set(title=f'기존 측정 로그 36회: 샘플 간격 > 0.1 s ({len(gaps)}번)', xlabel='끊긴 시간 (s)', ylabel='횟수')
ax[1].hist([x for x in lat if x > 0.1], bins=bins, color='#55a868')
ax[1].yaxis.get_major_locator().set_params(integer=True); ax[1].set(title=f'서비스 직접 측정 (정지, 대기 5 s, {len(lat)}회 중 > 0.1 s)', xlabel='응답 시간 (s)', ylabel='횟수')
ax[1].text(0.98, 0.95, f'응답 없음 0\n중앙 {sorted(lat)[len(lat)//2]*1000:.0f} ms\n최대 {max(lat):.2f} s', transform=ax[1].transAxes, ha='right', va='top', fontsize=9)
for a in ax: a.spines[['top', 'right']].set_visible(False); a.set_xlim(0, 3.6)
fig.tight_layout(); fig.savefig(out, dpi=130); print('saved', out)
