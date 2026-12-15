"""공중 기준 구간 후보 비교 (2026-12-14): 점마다 기준값을 바꿔 '이후 공중 평탄 수준 − 기준'(치우침)과 샘플 수를 비교. A·B+C 전체 중 평탄 계산 가능한 점.
평탄 수준 = 기준 구간 아래 ~ 정지 4 mm 위, 끊김 전후 0.3 s 제외 중앙값(원값). 실행: python3 ref_variants.py >> run.log"""
import csv, json, statistics as st, time
print('=== ref_variants start', time.strftime('%F %T'))
O = {(o['run'], o['pt']): o for o in json.load(open('step2_points.json'))}
by = {}
for r in csv.DictReader(open('samples_all.csv')):
    if r['phase'] != 'base': by.setdefault((r['run'], int(r['pt'])), []).append(r)
base = {}
for r in csv.DictReader(open('samples_all.csv')):
    if r['phase'] == 'base': base.setdefault((r['run'], int(r['pt'])), float(r['z']))
V = {'지금 0.5~2.5 mm, 전부': (0.5, 2.5, False), '0.5~2.5 mm, 끊김 정지 중 제외': (0.5, 2.5, True),
     '1.0~2.5 mm, 끊김 정지 중 제외': (1.0, 2.5, True), '1.5~2.5 mm, 끊김 정지 중 제외': (1.5, 2.5, True)}
res = {v: [] for v in V}; ns = {v: [] for v in V}
for k, o in O.items():
    d = by[k]; zt = base[k]; z = [float(r['z']) for r in d]; f = [float(r['fz']) for r in d]; t = [float(r['t']) for r in d]
    ng = set()
    for i in range(1, len(t)):
        if t[i] - t[i - 1] > 0.1: ng.update(j for j in range(len(t)) if t[i - 1] - 0.05 <= t[j] <= t[i] + 0.3)
    pl = [f[i] for i in range(len(z)) if o['z_end'] + 4.0 <= z[i] <= zt - 2.5 and i not in ng]
    if len(pl) < 20: continue
    plv = st.median(pl)
    for v, (a, b, ex) in V.items():
        w = [f[i] for i in range(len(z)) if zt - b < z[i] <= zt - a and not (ex and i in ng)]
        if len(w) < 3: continue
        res[v].append((o['x'], plv - st.mean(w))); ns[v].append(len(w))
for v in V:
    r = res[v]; bias = [b for _, b in r]
    back = [b for x, b in r if x <= 550]
    print(f'{v}: 점 {len(r)} 샘플 중앙 {st.median(ns[v])} (<30개 {sum(n < 30 for n in ns[v])}) | 치우침 중앙 {st.median(bias):+.3f}, |≥0.3| {sum(abs(b) >= .3 for b in bias)}점, 계단 뒤 중앙 {st.median(back):+.3f}')
print('=== ref_variants end', time.strftime('%F %T'))
