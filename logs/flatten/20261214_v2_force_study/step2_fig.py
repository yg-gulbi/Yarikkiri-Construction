"""2단계 그림 (2026-12-14): A 출발 뒤 거리별 ΔFz, B 정지 위 거리별 ΔFz(stop_n 1.0), C 끊김 계단 분포. 실행: python3 step2_fig.py >> run.log"""
import csv, json, statistics as st, time
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager
fp = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; font_manager.fontManager.addfont(fp)
plt.rcParams['font.family'] = font_manager.FontProperties(fname=fp).get_name(); plt.rcParams['axes.unicode_minus'] = False
print('=== step2_fig start', time.strftime('%F %T'))
O = {(o['run'], str(o['pt'])): o for o in json.load(open('step2_points.json'))}
by = {}
for r in csv.DictReader(open('samples_all.csv')):
    if r['phase'] == 'down': by.setdefault((r['run'], r['pt']), []).append(r)
def band(pairs, edges):
    res = []
    for lo, hi in zip(edges, edges[1:]):
        v = sorted(y for x, y in pairs if lo <= x < hi)
        if len(v) >= 20: res.append(((lo + hi) / 2, v[len(v) // 10], v[len(v) // 2], v[9 * len(v) // 10]))
    return list(zip(*res))
A, B, dpre = [], [], []
for k, rs in by.items():
    o = O.get(k)
    if not o: continue
    zt = o['z_top']; ref = o['plateau'] is not None and None
    z = [float(r['z']) for r in rs]; f = [float(r['fz']) for r in rs]
    air = [fi for zi, fi in zip(z, f) if zt - 2.5 < zi <= zt - 0.5]; ref = st.mean(air)
    A += [(zt - zi, fi - ref) for zi, fi in zip(z, f) if zt - zi <= 6]
    if o['why'] == 'stop_n' and o['stop_n'] == 1.0:
        B += [(zi - o['z_end'], fi - ref) for zi, fi in zip(z, f) if zi - o['z_end'] <= 6]
        if o['pre_lv'] is not None and o['plateau'] is not None: dpre.append(o['pre_lv'] - o['plateau'])
fig, ax = plt.subplots(1, 3, figsize=(17, 4.8))
xa, p10, p50, p90 = band(A, [i * 0.1 for i in range(61)])
ax[0].fill_between(xa, p10, p90, color='#cfdcec', label='10~90% 범위'); ax[0].plot(xa, p50, color='#1f5fa8', label='중앙값')
ax[0].axvspan(0.5, 2.5, color='#f7e3c0', alpha=.6, label='지금 공중 기준 구간 (출발 0.5~2.5 mm)')
ax[0].axhline(0, color='#555', lw=.8); ax[0].set_xlabel('출발 뒤 내려간 거리 (mm)'); ax[0].set_ylabel('ΔFz − 공중 기준 (N)')
ax[0].set_title(f'A. 출발 직후 과도 구간 (251점)'); ax[0].legend(fontsize=8, frameon=False)
xb, q10, q50, q90 = band(B, [i * 0.1 for i in range(61)])
ax[1].fill_between(xb, q10, q90, color='#f3d2d2', label='10~90% 범위'); ax[1].plot(xb, q50, color='#b22', label='중앙값')
ax[1].axhline(1.0, color='#d33', ls='--', lw=1, label='정지 기준 1 N'); ax[1].axhline(0, color='#555', lw=.8)
ax[1].set_xlim(6, 0); ax[1].set_xlabel('정지 높이 위 거리 (mm)  ← 위      정지 →'); ax[1].set_ylabel('ΔFz − 공중 기준 (N)')
ax[1].set_title(f'B. 정지 전 6 mm 힘 (stop_n 1.0 으로 멈춘 {len({k for k in O if O[k]["why"]=="stop_n" and O[k]["stop_n"]==1.0})}점)'); ax[1].legend(fontsize=8, frameon=False)
S = [s['step'] for o in O.values() for s in o['steps']]
ax[2].hist(S, bins=[i * 0.05 - 1 for i in range(41)], color='#888'); ax[2].axvline(0, color='#555', lw=.8)
ax[2].set_xlabel('끊김 뒤 수준 변화 (N, 재출발 0.3~0.8 s 뒤 − 끊김 전 0.5 s)'); ax[2].set_ylabel('끊김 수')
ax[2].set_title(f'C. 끊김 재출발 계단 ({len(S)}번, |변화|≥0.2 N {sum(abs(s)>=0.2 for s in S)}번)')
fig.tight_layout(); fig.savefig('step2_signal.png', dpi=125)
print('B 중앙값: 정지 위 ' + ', '.join(f'{x:.1f}mm {y:+.2f}' for x, y in zip(xb, q50) if round(x * 10) % 10 == 5 or x < 1))
print('정지 직전 수준 − 평탄 수준 (stop_n 1.0) p10/50/90', [round(sorted(dpre)[int(p * (len(dpre) - 1))], 3) for p in (.1, .5, .9)], len(dpre))
print('saved step2_signal.png', '=== step2_fig end', time.strftime('%F %T'))
