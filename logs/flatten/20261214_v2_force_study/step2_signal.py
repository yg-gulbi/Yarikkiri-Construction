"""2단계: 전체 점의 하강 신호 특성 (2026-12-14). 실행: python3 step2_signal.py >> run.log
점마다: 공중 기준(z_top-2.5~-0.5 평균), 평탄 수준(기준 구간 아래 ~ 정지 2 mm 위, 끊김 전후 0.3 s 제외 중앙값),
 기준 치우침 = 평탄 - 기준, 공중 구간 기울기, 끊김 계단(끊김 전후 수준 차), 정지 직전 수준(정지 0.5~1.5 mm 위 중앙값),
 실제 닿음 힘 = 정지 시 5샘플 평균 - 정지 직전 수준, 오름 길이 = 정지 직전 수준+0.2 N 을 마지막으로 넘은 곳~정지."""
import csv, json, statistics as st, time
print('=== step2 start', time.strftime('%F %T'))
rows = list(csv.DictReader(open('samples_all.csv')))
P = {(r['run'], r['pt']): r for r in csv.DictReader(open('points.csv'))}
by = {}
for r in rows: by.setdefault((r['run'], r['pt']), []).append(r)
out = []
for key, rs in by.items():
    if key not in P: continue
    b = [r for r in rs if r['phase'] == 'base']; d = [r for r in rs if r['phase'] == 'down']
    zt = float(b[0]['z']); z = [float(r['z']) for r in d]; f = [float(r['fz']) for r in d]; t = [float(r['t']) for r in d]
    ai = [i for i in range(len(z)) if zt - 2.5 < z[i] <= zt - 0.5]
    if len(ai) < 5: continue
    ref = st.mean(f[i] for i in ai)
    za = [z[i] for i in ai]; fa = [f[i] for i in ai]; mz = st.mean(za); mf = st.mean(fa)
    den = sum((a - mz) ** 2 for a in za); air_slope = -sum((a - mz) * (c - mf) for a, c in zip(za, fa)) / den if den else 0
    gaps = [i for i in range(1, len(t)) if t[i] - t[i - 1] > 0.1]
    near_gap = set()
    for g in gaps:
        for j in range(len(t)):
            if t[g - 1] - 0.3 <= t[j] <= t[g] + 0.3: near_gap.add(j)
    zend = z[-1]
    pl = [f[i] - ref for i in range(len(z)) if zend + 2.0 <= z[i] <= zt - 2.5 and i not in near_gap]
    plateau = st.median(pl) if len(pl) >= 10 else None
    pre = [f[i] - ref for i in range(len(z)) if zend + 0.5 <= z[i] <= zend + 1.5 and i not in near_gap]
    pre_lv = st.median(pre) if len(pre) >= 5 else None
    end5 = st.mean(f[i] - ref for i in range(max(0, len(f) - 5), len(f)))
    # 출발 과도: 시작 샘플과 평탄 수준 차, 평탄 ±0.1 안에 처음 들어온 거리
    settle = None
    if plateau is not None:
        sm = [st.mean(f[max(0, i - 4):i + 1]) - ref for i in range(len(f))]
        for i in range(len(f)):
            if abs(sm[i] - plateau) <= 0.1:
                settle = zt - z[i]; break
    steps = []
    for g in gaps:
        bef = [f[j] - ref for j in range(len(t)) if t[g - 1] - 0.5 <= t[j] < t[g - 1] - 0.05]
        aft = [f[j] - ref for j in range(len(t)) if t[g] + 0.3 <= t[j] < t[g] + 0.8]
        if len(bef) >= 5 and len(aft) >= 5 and z[g] > zend + 1.0:
            steps.append(dict(z=round(z[g], 2), dur=round(t[g] - t[g - 1], 2), step=round(st.median(aft) - st.median(bef), 3),
                              dip=round(min(f[j] - ref for j in range(g, min(g + 15, len(f)))) - st.median(bef), 3)))
    rise = None
    if pre_lv is not None:
        for i in range(len(f) - 1, -1, -1):
            if f[i] - ref < pre_lv + 0.2:
                rise = z[i] - zend; break
    p = P[key]
    out.append(dict(run=key[0], pt=int(key[1]), x=float(p['x']), stop_n=float(p['stop_n']), why=p['stop_reason'], z_top=zt, z_end=zend,
                    z_contact=p['z_contact'], air_sd=st.pstdev(fa), air_slope=air_slope, start_dfz=f[0] - ref,
                    plateau=plateau, settle_mm=settle, pre_lv=pre_lv, end5=end5,
                    contact_force=None if pre_lv is None else end5 - pre_lv, rise_mm=rise, n_gap=len(gaps), steps=steps))
json.dump(out, open('step2_points.json', 'w'), ensure_ascii=False, indent=1)
def q(v, ps=(10, 50, 90)):
    v = sorted(x for x in v if x is not None); return [round(v[int(p / 100 * (len(v) - 1))], 3) for p in ps] + [len(v)]
print('점', len(out))
print('출발 첫 샘플 ΔFz p10/50/90/n', q([o['start_dfz'] for o in out]))
print('공중 구간 기울기 N/mm (+ = 내려가며 증가)', q([o['air_slope'] for o in out]))
print('기준 치우침 = 평탄 수준 p10/50/90', q([o['plateau'] for o in out]))
print('  평탄 수준 ≥0.3 N 인 점', sum(o['plateau'] is not None and o['plateau'] >= 0.3 for o in out), '≤-0.3', sum(o['plateau'] is not None and o['plateau'] <= -0.3 for o in out))
print('출발 과도 안정 거리 mm', q([o['settle_mm'] for o in out]))
S = [s for o in out for s in o['steps']]
print('끊김 계단 수', len(S), 'step N p10/50/90', q([s['step'] for s in S]), '|step|≥0.2', sum(abs(s['step']) >= 0.2 for s in S), 'dip p10/50', q([s['dip'] for s in S], (10, 50)))
sn = [o for o in out if o['why'] == 'stop_n']
for v in (2.0, 1.0):
    g = [o for o in sn if o['stop_n'] == v]
    print(f'stop_n {v} 으로 멈춘 점 {len(g)}: 정지 직전 수준', q([o['pre_lv'] for o in g]), '실제 닿음 힘', q([o['contact_force'] for o in g]), '오름 길이 mm', q([o['rise_mm'] for o in g]))
    print('   닿음 힘 <0.5 N', sum(o['contact_force'] is not None and o['contact_force'] < 0.5 for o in g), ' 정지 직전 수준 ≥0.5', sum(o['pre_lv'] is not None and o['pre_lv'] >= 0.5 for o in g))
print('=== step2 end', time.strftime('%F %T'))
