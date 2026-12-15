"""설명용 그림 (2026-12-14): 계단 뒤 A 점 하나의 Fz 원값–시간. 정지 평균 vs 하강 공중 평균, 각 +1 N 선. 실행: python3 explain_ref.py <run> <pt>"""
import csv, statistics as st, sys, time
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager
fp = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; font_manager.fontManager.addfont(fp)
plt.rcParams['font.family'] = font_manager.FontProperties(fname=fp).get_name(); plt.rcParams['axes.unicode_minus'] = False
run, pt = sys.argv[1], sys.argv[2]; print('explain start', time.strftime('%F %T'), run, pt)
rs = [r for r in csv.DictReader(open('samples_all.csv')) if r['run'] == run and r['pt'] == pt]
b = [r for r in rs if r['phase'] == 'base']; d = [r for r in rs if r['phase'] == 'down']
t0 = float(b[0]['t']); zt = float(b[0]['z'])
tb = [float(r['t']) - t0 for r in b]; fb = [float(r['fz']) for r in b]
td = [float(r['t']) - t0 for r in d]; fd = [float(r['fz']) for r in d]; zd = [float(r['z']) for r in d]
still = st.mean(fb); airi = [i for i, z in enumerate(zd) if zt - 2.5 < z <= zt - 0.5]; air = st.mean(fd[i] for i in airi)
# 정지값+1 N 을 처음 3샘플 연속 넘는 시점
c, cross = 0, None
for i, v in enumerate(fd):
    c = c + 1 if v - still >= 1 else 0
    if c >= 3: cross = i; break
fig, ax = plt.subplots(figsize=(13, 5.2))
ax.plot(tb, fb, color='#888', lw=.8); ax.plot(td, fd, color='#1f5fa8', lw=.8)
ax.axvspan(tb[0], tb[-1], color='#eee'); ax.text(tb[0] + .05, max(fd) + .15, '① 멈춰서 1초\n(정지값)', fontsize=10)
ax.axvspan(td[airi[0]], td[airi[-1]], color='#cfe3f7'); ax.text(td[airi[0]] + .1, max(fd) + .15, '② 내려가기 시작한 직후 2 mm\n(공중 구간)', fontsize=10)
ax.hlines(still, 0, td[-1], color='#888', ls='-', lw=1.2); ax.text(td[-1], still, f'  정지 평균 {still:+.2f}', va='center', color='#666')
ax.hlines(still + 1, 0, td[-1], color='#888', ls=':', lw=1.4); ax.text(td[-1], still + 1 - (0.15 if abs(still + 1 - air) < 0.15 else 0), f'  정지 평균+1 N = {still + 1:+.2f}  ← 이걸 기준으로 했다면', va='center', color='#666')
ax.hlines(air, 0, td[-1], color='#1f5fa8', lw=1.2); ax.text(td[-1], air + (0.08 if abs(still + 1 - air) < 0.15 else 0), f'  공중 평균 {air:+.2f}', va='center', color='#1f5fa8')
ax.hlines(air + 1, 0, td[-1], color='#d33', ls='--', lw=1.6); ax.text(td[-1], air + 1, f'  공중 평균+1 N = {air + 1:+.2f}  ← 실제 멈춤 기준', va='center', color='#d33')
ax.plot(td[-1], fd[-1], 'o', color='#d33', ms=8); ax.text(td[-1], fd[-1] + .1, '③ 여기서 멈춤 (닿음)', ha='right', color='#d33')
if cross is not None and cross < len(fd) - 5:
    ax.plot(td[cross], fd[cross], 'x', color='#333', ms=10, mew=2)
    ax.text(td[cross], fd[cross] + .15, f'정지 평균 기준이었다면 여기서 멈춤\n(z {zd[cross]:.1f} mm, 닿기 {zd[cross] - zd[-1]:.1f} mm 전)', fontsize=9, ha='left')
ax.set_xlabel('시간 (s)  — 왼쪽: 멈춰 있음 / 오른쪽: 1 mm/s로 내려감'); ax.set_ylabel('컨트롤러 Fz 원값 (N)')
ax.set_title(f'{run} 점{pt} x {d[0]["x"]}: 시작 z {zt:.1f} → 멈춤 z {zd[-1]:.2f} mm')
ax.set_xlim(-.2, td[-1] * 1.35); fig.tight_layout(); out = f'explain_ref_{run}_p{pt}.png'; fig.savefig(out, dpi=125)
print('still', round(still, 3), 'air', round(air, 3), 'cross', cross, 'saved', out, 'end', time.strftime('%F %T'))
