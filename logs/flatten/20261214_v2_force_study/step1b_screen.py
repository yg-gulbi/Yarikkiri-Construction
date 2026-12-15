"""1-b 선별 (2026-12-14): 점마다 등급 A 깨끗 / B 주의 / C 제외 와 이유. 실행: python3 step1b_screen.py >> run.log
C: 멈춘 이유가 stop_n 이 아님(floor·force·기록 없음) / 정지 1 mm 위 안에 끊김 / 평탄 수준 계산 불가
B: 출발 과도가 기준 구간을 넘음(안정 거리 > 2.5 mm) / 평탄 수준 |≥0.3| N / 공중 σ > 0.2 N / 정지 1~3 mm 위 끊김 / stop_n 2.0 시절
A: 나머지"""
import csv, json, time
print('=== step1b start', time.strftime('%F %T'))
O = json.load(open('step2_points.json'))
by = {}
for r in csv.DictReader(open('samples_all.csv')):
    if r['phase'] == 'down': by.setdefault((r['run'], r['pt']), []).append((float(r['t']), float(r['z'])))
res = []
for o in O:
    s = by[(o['run'], str(o['pt']))]
    gz = [s[i][1] - o['z_end'] for i in range(1, len(s)) if s[i][0] - s[i - 1][0] > 0.1]
    c, b = [], []
    if o['why'] != 'stop_n': c.append(f"멈춘 이유 {o['why'] or '없음'}")
    if any(g <= 1.0 for g in gz): c.append('정지 1 mm 위 안 끊김')
    if o['plateau'] is None: c.append('평탄 수준 없음')
    if o['settle_mm'] is not None and o['settle_mm'] > 2.5: b.append(f"출발 과도 {o['settle_mm']:.1f} mm")
    if o['plateau'] is not None and abs(o['plateau']) >= 0.3: b.append(f"기준 치우침 {o['plateau']:+.2f} N")
    if o['air_sd'] > 0.2: b.append(f"공중 σ {o['air_sd']:.2f}")
    if any(1.0 < g <= 3.0 for g in gz): b.append('정지 1~3 mm 위 끊김')
    if o['stop_n'] == 2.0: b.append('stop_n 2.0')
    g = 'C' if c else ('B' if b else 'A')
    res.append(dict(run=o['run'], pt=o['pt'], x=o['x'], grade=g, reasons=c + b, n_gap=o['n_gap'], z_end=round(o['z_end'], 2),
                    z_contact=o['z_contact'], plateau=o['plateau'], contact_force=o['contact_force']))
with open('screen.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['run', 'pt', 'x', 'grade', 'reasons', 'n_gap', 'z_end', 'z_contact'])
    for r in res: w.writerow([r['run'], r['pt'], r['x'], r['grade'], ' / '.join(r['reasons']), r['n_gap'], r['z_end'], r['z_contact']])
json.dump(res, open('screen.json', 'w'), ensure_ascii=False, indent=1)
from collections import Counter
print('등급', Counter(r['grade'] for r in res))
print('C 이유', Counter(x for r in res if r['grade'] == 'C' for x in [r['reasons'][0].split(' ')[0] + ' ' + r['reasons'][0].split(' ')[1]]))
print('B 이유(중복)', Counter(x.split(' ')[0] + ' ' + x.split(' ')[1] for r in res if r['grade'] == 'B' for x in r['reasons']))
runs = sorted({r['run'] for r in res})
for ru in runs:
    rr = [r for r in res if r['run'] == ru]; cnt = Counter(r['grade'] for r in rr)
    print(f"{ru} 점{len(rr):2d}  A {cnt['A']:2d} B {cnt['B']:2d} C {cnt['C']:2d}")
print('=== step1b end', time.strftime('%F %T'))
