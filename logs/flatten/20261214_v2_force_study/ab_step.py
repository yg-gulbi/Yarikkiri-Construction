"""A(컨트롤러 Fz)와 B(관절 외력 토크→Fz, jw_fz) 점별 정지값·공중값 vs x (2026-12-14). 실행: python3 ab_step.py >> run.log → ab_step.png"""
import csv, statistics as st, time
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager
fp = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; font_manager.fontManager.addfont(fp)
plt.rcParams['font.family'] = font_manager.FontProperties(fname=fp).get_name(); plt.rcParams['axes.unicode_minus'] = False
print('=== ab_step start', time.strftime('%F %T'))
by = {}
for r in csv.DictReader(open('samples_all.csv')):
    if r['jw_fz'] != '': by.setdefault((r['run'], r['pt']), []).append(r)
P = []
for k, rs in by.items():
    b = [r for r in rs if r['phase'] == 'base']
    if len(b) < 5: continue
    zt = float(b[0]['z']); a = [r for r in rs if r['phase'] == 'down' and zt - 2.5 < float(r['z']) <= zt - 0.5]
    if len(a) < 5: continue
    P.append((float(b[0]['x']), st.mean(float(r['fz']) for r in b), st.mean(float(r['jw_fz']) for r in b),
              st.mean(float(r['fz']) for r in a), st.mean(float(r['jw_fz']) for r in a)))
fig, ax = plt.subplots(1, 2, figsize=(14, 4.8), sharey=True)
for i, (t, ia, ib) in enumerate((('① 멈춰 있을 때 (1초 평균)', 1, 2), ('② 내려가기 시작한 직후 공중 (2 mm 평균)', 3, 4))):
    ax[i].plot([p[0] for p in P], [p[ia] for p in P], 'o', ms=3.5, color='#1f5fa8', alpha=.6, label='A 컨트롤러 Fz (external_tcp_force)')
    ax[i].plot([p[0] for p in P], [p[ib] for p in P], 'o', ms=3.5, color='#e08a00', alpha=.6, label='B 관절 외력 토크로 직접 계산')
    ax[i].axvspan(555, 575, color='#eee'); ax[i].invert_xaxis(); ax[i].set_xlabel('x (mm)  (오른쪽으로 갈수록 관절3 각도 큼, 57.6° ≈ x 560~570)')
    ax[i].set_title(t); ax[i].axhline(0, color='#555', lw=.6)
ax[0].set_ylabel('Fz (N)'); ax[0].legend(frameon=False, fontsize=8)
fig.suptitle(f'surf {len(P)}점: x ≤ 550 에서는 A = B, x ≥ 580 에서만 A 가 B 에서 2~3 N 벗어남', fontsize=11)
fig.tight_layout(); fig.savefig('ab_step.png', dpi=125)
print('points', len(P), 'saved ab_step.png === ab_step end', time.strftime('%F %T'))
