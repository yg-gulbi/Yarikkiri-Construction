"""공중 기준 구간 안 끊김(정지) 여부에 따른 기준 치우침 (2026-12-14). 실행: python3 ref_gap_check.py >> run.log
치우침 = 평탄 수준(step2 plateau, 기준 대비 이후 공중 값) — +면 기준이 낮게 잡힘 → 1 N 여유 감소. 최고 닿은 높이도 확인(기준 구간을 아래로 늘릴 여유)."""
import csv, json, statistics as st, time
print('=== ref_gap_check start', time.strftime('%F %T'))
O = {(o['run'], o['pt']): o for o in json.load(open('step2_points.json'))}
by = {}
for r in csv.DictReader(open('samples_all.csv')): by.setdefault((r['run'], int(r['pt'])), []).append(r)
g = {'뒤 끊김있음': [], '뒤 끊김없음': [], '앞 끊김있음': [], '앞 끊김없음': []}; n_air = {}
for k, o in O.items():
    rs = by[k]; b = [r for r in rs if r['phase'] == 'base']; d = [r for r in rs if r['phase'] == 'down']
    zt = float(b[0]['z']); t = [float(r['t']) for r in d]; z = [float(r['z']) for r in d]
    win = [i for i in range(len(z)) if zt - 2.5 < z[i] <= zt - 0.5]
    gap = any(t[i] - t[i - 1] > 0.1 for i in win if i > 0)
    if o['plateau'] is None: continue
    key = ('뒤 ' if o['x'] <= 550 else '앞 ') + ('끊김있음' if gap else '끊김없음')
    g[key].append(o['plateau'])
for kk, v in g.items():
    print(f'{kk}: 점 {len(v)}  치우침 중앙 {st.median(v):+.3f}  ≥0.3 N {sum(x >= .3 for x in v)}점')
zc = sorted(float(o['z_contact']) for o in O.values() if o['z_contact'] not in (None, ''))
zt_all = [o['z_top'] for o in O.values()]
print('닿은 높이 최고', zc[-3:], '시작 z 중앙', round(st.median(zt_all), 2), '→ 기준 구간 바닥(z_top-2.5)과 최고 닿음 사이 여유', round(st.median(zt_all) - 2.5 - zc[-1], 2), 'mm')
print('=== ref_gap_check end', time.strftime('%F %T'))
