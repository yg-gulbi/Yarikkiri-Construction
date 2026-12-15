"""점별 1초 정지값(base) 정리 (2026-12-14): samples.csv phase=base → 점마다 Fx·Fy·Fz 평균·σ·샘플 수, 공중 기준(하강 0.5~2.5 mm)과 차이.
실행: python3 base_values.py >> run.log  → base_values.csv, base_values.png"""
import csv, json, statistics as st, time
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager
fp = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; font_manager.fontManager.addfont(fp)
plt.rcParams['font.family'] = font_manager.FontProperties(fname=fp).get_name(); plt.rcParams['axes.unicode_minus'] = False
print('=== base_values start', time.strftime('%F %T'))
G = {(s['run'], s['pt']): s['grade'] for s in json.load(open('screen.json'))}
by = {}
for r in csv.DictReader(open('samples_all.csv')): by.setdefault((r['run'], int(r['pt'])), []).append(r)
out = []
for (ru, k), rs in sorted(by.items()):
    b = [r for r in rs if r['phase'] == 'base']; d = [r for r in rs if r['phase'] == 'down']
    if not b: continue
    zt = float(b[0]['z']); fz = [float(r['fz']) for r in b]; t = [float(r['t']) for r in b]
    air = [float(r['fz']) for r in d if zt - 2.5 < float(r['z']) <= zt - 0.5]
    out.append(dict(run=ru, pt=k, x=float(b[0]['x']), grade=G.get((ru, k), '-'), n=len(b), dur_s=round(t[-1] - t[0], 2),
                    fx=round(st.mean(float(r['fx']) for r in b), 3), fy=round(st.mean(float(r['fy']) for r in b), 3),
                    fz=round(st.mean(fz), 3), fz_sd=round(st.pstdev(fz), 3),
                    air_fz=round(st.mean(air), 3) if len(air) >= 3 else '', air_minus_base=round(st.mean(air) - st.mean(fz), 3) if len(air) >= 3 else ''))
with open('base_values.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
def q(v): v = sorted(v); return [round(v[int(p * (len(v) - 1))], 3) for p in (0, .1, .5, .9, 1)]
print('점', len(out), '실행', len({o['run'] for o in out}))
print('정지값 Fz 최소/p10/중앙/p90/최대', q([o['fz'] for o in out]))
print('정지 1초 σ', q([o['fz_sd'] for o in out]), ' 샘플 수', q([o['n'] for o in out]), ' 시간 s', q([o['dur_s'] for o in out]))
d = [o['air_minus_base'] for o in out if o['air_minus_base'] != '']
print('공중 기준 − 정지값', q(d), '|차이|≥0.3 N', sum(abs(x) >= .3 for x in d), '/', len(d))
runs = sorted({o['run'] for o in out})
for ru in runs:
    v = [o['fz'] for o in out if o['run'] == ru]
    print(f'  {ru}: 점 {len(v):2d} 정지값 Fz {min(v):+.2f} ~ {max(v):+.2f} (중앙 {st.median(v):+.2f})')
fig, ax = plt.subplots(1, 2, figsize=(14, 4.8))
cm = plt.get_cmap('viridis')
for i, ru in enumerate(runs):
    o = [x for x in out if x['run'] == ru]
    ax[0].plot([x['x'] for x in o], [x['fz'] for x in o], 'o-', ms=3, lw=.8, color=cm(i / max(1, len(runs) - 1)), label=ru[4:] if i % 4 == 0 or i == len(runs) - 1 else None)
ax[0].invert_xaxis(); ax[0].set_xlabel('x (mm)'); ax[0].set_ylabel('1초 정지값 Fz (N, 컨트롤러 값 그대로)')
ax[0].set_title(f'① 점별 정지값 Fz (실행 {len(runs)}회, 색 = 시간순 보라→노랑)'); ax[0].legend(fontsize=7, frameon=False, ncol=2)
ax[1].scatter([o['x'] for o in out if o['air_minus_base'] != ''], d, s=10, c=['#2a8a3a' if o['grade'] == 'A' else '#d08a00' if o['grade'] == 'B' else '#c03030' for o in out if o['air_minus_base'] != ''])
ax[1].axhline(0, color='#555', lw=.7); ax[1].invert_xaxis(); ax[1].set_xlabel('x (mm)'); ax[1].set_ylabel('공중 기준 − 정지값 (N)')
ax[1].set_title('② 내려가기 시작한 뒤 공중 기준과 정지값의 차이 (색 = 등급 A/B/C)')
fig.tight_layout(); fig.savefig('base_values.png', dpi=125)
print('saved base_values.csv base_values.png === base_values end', time.strftime('%F %T'))
