"""공중 기준 곡선이 쓸모 있는지 (2026-12-14): 닿기 전 공중 구간(정지 4 mm 위까지)의 ΔFz 가 z·x 에 따라 반복되는 모양이 있는지.
① 바닥까지 닿지 않고 내려간 점(floor, 순수 공중 하강)의 ΔFz–z ② A·B 점의 정지 4 mm 위 구간 ΔFz–절대 z, x 별
③ 같은 x 에서 실행 사이 모양 재현성. 실행: python3 air_shape.py >> run.log"""
import csv, json, statistics as st, time
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager
fp = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; font_manager.fontManager.addfont(fp)
plt.rcParams['font.family'] = font_manager.FontProperties(fname=fp).get_name(); plt.rcParams['axes.unicode_minus'] = False
print('=== air_shape start', time.strftime('%F %T'))
S = {(s['run'], s['pt']): s for s in json.load(open('screen.json'))}
O = {(o['run'], o['pt']): o for o in json.load(open('step2_points.json'))}
by = {}
for r in csv.DictReader(open('samples_all.csv')): by.setdefault((r['run'], int(r['pt'])), []).append(r)
def curve(k, lim_above_stop):
    rs = by[k]; b = [r for r in rs if r['phase'] == 'base']; d = [r for r in rs if r['phase'] == 'down']
    zt = float(b[0]['z']); z = [float(r['z']) for r in d]; f = [float(r['fz']) for r in d]; t = [float(r['t']) for r in d]
    ref = st.mean([fi for zi, fi in zip(z, f) if zt - 2.5 < zi <= zt - 0.5] or [f[0]])
    ng = set()
    for i in range(1, len(t)):
        if t[i] - t[i - 1] > 0.1: ng.update(j for j in range(len(t)) if t[i - 1] - 0.3 <= t[j] <= t[i] + 0.6)
    return [(z[i], f[i] - ref, zt - z[i]) for i in range(len(z)) if i not in ng and z[i] >= z[-1] + lim_above_stop]
def binned(pts, key, w=1.0):
    b = {}
    for p in pts: b.setdefault(round(p[key] / w) * w, []).append(p[1])
    return sorted((k, st.median(v), len(v)) for k, v in b.items() if len(v) >= 30)
floor = [k for k, s in S.items() if O[k]['why'] == 'floor']
AB = [k for k, s in S.items() if s['grade'] in 'AB' and O[k]['why'] == 'stop_n']
fl_pts = [p for k in floor for p in curve((k[0], k[1]), 0.0)]
ab_pts = [p for k in AB for p in curve((k[0], k[1]), 4.0)]
print('① floor(순수 공중) 점', len(floor), '샘플', len(fl_pts))
for zb, m, n in binned(fl_pts, 0): print(f'   z {zb:5.1f}  ΔFz 중앙값 {m:+.3f}  n {n}')
print('② A·B 정지 4 mm 위 공중 구간: 점', len(AB), '샘플', len(ab_pts))
for zb, m, n in binned(ab_pts, 0): print(f'   z {zb:5.1f}  ΔFz 중앙값 {m:+.3f}  n {n}')
# ③ x 별: 점마다 공중 구간 '출발 3 mm 뒤 ~ 정지 4 mm 위' 평균 기울기 → 같은 x 사이 재현성
rows = []
for k in AB:
    c = [p for p in curve((k[0], k[1]), 4.0) if p[2] >= 3.0]
    if len(c) < 50: continue
    zz = [p[0] for p in c]; ff = [p[1] for p in c]; mz = st.mean(zz); mf = st.mean(ff)
    den = sum((a - mz) ** 2 for a in zz)
    if den <= 0: continue
    rows.append((S[k]['x'], -sum((a - mz) * (b - mf) for a, b in zip(zz, ff)) / den, max(zz) - min(zz), st.pstdev(ff)))
xs = sorted({r[0] for r in rows})
print('③ x 별 공중 구간 기울기(N/mm, + = 내려가며 증가) 실행 사이 퍼짐')
for x in xs:
    v = [r[1] for r in rows if r[0] == x]
    if len(v) >= 3: print(f'   x {x:.0f}: n {len(v)} 중앙값 {st.median(v):+.3f} 범위 {min(v):+.3f}~{max(v):+.3f}')
allsd = [r[3] for r in rows]; print('   점 안 공중 구간 σ 중앙값', round(st.median(allsd), 3))
fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
for k in floor[:40]:
    c = curve((k[0], k[1]), 0.0); ax[0].plot([p[0] for p in c], [p[1] for p in c], lw=.5, alpha=.5)
bf = binned(fl_pts, 0); ax[0].plot([b[0] for b in bf], [b[1] for b in bf], 'k-o', ms=3, lw=2, label='중앙값')
ax[0].set_xlim(22, 6); ax[0].set_ylim(-1.5, 1.5); ax[0].axhline(0, color='#555', lw=.6); ax[0].axhline(1, color='#d33', ls='--', lw=.8)
ax[0].set_xlabel('날 높이 z (mm)'); ax[0].set_ylabel('ΔFz − 공중 기준 (N)'); ax[0].set_title(f'① 끝까지 안 닿은 하강(바닥 도달) {len(floor)}점 = 순수 공중'); ax[0].legend(frameon=False)
for x in xs:
    v = [r[1] for r in rows if r[0] == x]; ax[1].plot([x] * len(v), v, 'o', ms=4, alpha=.6, color='#1f5fa8')
ax[1].axhline(0, color='#555', lw=.6); ax[1].set_xlabel('x (mm)'); ax[1].set_ylabel('공중 구간 기울기 (N/mm)')
ax[1].set_title('③ 같은 x 를 여러 실행에서 잰 공중 구간 기울기 (A·B 점)'); ax[1].invert_xaxis()
fig.tight_layout(); fig.savefig('air_shape.png', dpi=125)
print('saved air_shape.png === air_shape end', time.strftime('%F %T'))
