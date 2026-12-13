"""멈춤 힘(stop_n) 근거 평가 (2026-12-13). 2 N 까지 눌렀던 측정 3번의 Fz-z 곡선으로, 기준을 낮췄을 때
(1) 공중 거짓 멈춤과 (2) 닿은 뒤 더 들어가는 깊이를 모의한다. + 방향, 3샘플 연속."""
import csv, json, statistics as st, sys, os, datetime
sys.path.insert(0, '/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/ws_cobot1/src/paving_flatten')
from paving_flatten.surface_probe import find_contact_back
RUNS = ['20261213_114643_s04_surf', '20261213_115339_s04_surf', '20261213_123451_s04_surf']
TH = [0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0]
out = os.path.dirname(os.path.abspath(__file__))
log = open(os.path.join(out, 'run.log'), 'w')
log.write(f'start {datetime.datetime.now().isoformat()} runs {RUNS} thresholds {TH}\n')
pts = []
for run in RUNS:
    rows = list(csv.DictReader(open(f'../{run}/samples.csv')))
    P = {str(p['point']): p for p in json.load(open(f'../{run}/summary.json'))['points']}
    for k, p in P.items():
        rs = [r for r in rows if r['point'] == k and r['phase'] == 'down']
        zs = [float(r['tcp_z']) for r in rs]; A = [float(r['ext_fz']) for r in rs]
        z0 = zs[0]
        air = [A[i] for i, z in enumerate(zs) if z0 - 2.5 < z <= z0 - 0.5]
        if len(air) < 3:
            continue
        ref = st.mean(air)
        idx = [i for i, z in enumerate(zs) if z <= z0 - 2.5]
        zz = [zs[i] for i in idx]; d = [A[i] - ref for i in idx]
        why = 'stop_n' if p['stop_reason'] == 'stop_n' else p['stop_reason']
        onset = find_contact_back(zz, d, why) if why == 'stop_n' else None
        pts.append(dict(run=run[9:15], x=p['x'], zz=zz, d=d, onset=onset, why=why, sd=st.pstdev(air)))
def first(zz, d, t, n=3):
    run = 0
    for i, v in enumerate(d):
        run = run + 1 if v >= t else 0
        if run >= n:
            return zz[i]
    return None
L = ['# 멈춤 힘 기준 평가 (2026-12-13)', '', f'자료: {", ".join(RUNS)} (멈춤 2 N 시절이라 곡선이 2 N 까지 기록됨). 공중 기준 대비 A ΔFz, + 방향, 3샘플 연속.',
     '닿은 시작(onset) = find_contact_back (2 N 멈춤 지점에서 거슬러 찾음). 공중 거짓 멈춤 = onset 보다 0.3 mm 이상 위에서 기준을 넘은 경우 (빈 곳은 전 구간이 공중).', '',
     '| 기준 (N) | 공중 거짓 멈춤 (점) | 닿은 점 중 멈춤 | 닿은 뒤 더 들어간 깊이 평균 / 최대 (mm) |', '|---|---|---|---|']
rows_out = []
for t in TH:
    false = []; pen = []; hit = 0; n_on = 0
    for q in pts:
        zt = first(q['zz'], q['d'], t)
        if q['onset'] is None:
            if zt is not None:
                false.append(f"{q['run']} x{q['x']:.0f}")
            continue
        n_on += 1
        if zt is None:
            continue
        if zt > q['onset'] + 0.3:
            false.append(f"{q['run']} x{q['x']:.0f}")
        else:
            hit += 1; pen.append(q['onset'] - zt)
    rows_out.append((t, len(false), hit, n_on, st.mean(pen) if pen else float('nan'), max(pen) if pen else float('nan')))
    L.append(f"| {t:.1f} | {len(false)} ({', '.join(false) if false else '-'}) | {hit}/{n_on} | {st.mean(pen):.2f} / {max(pen):.2f} |" if pen else f"| {t:.1f} | {len(false)} | {hit}/{n_on} | - |")
sds = [q['sd'] for q in pts]
L += ['', f"공중 σ: 중앙값 {st.median(sds):.3f}, 최대 {max(sds):.3f} N (n={len(pts)}점)"]
open(os.path.join(out, 'result.md'), 'w').write('\n'.join(L) + '\n')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager
f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; font_manager.fontManager.addfont(f)
plt.rcParams.update({'font.family': font_manager.FontProperties(fname=f).get_name(), 'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 9})
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
a1.bar([f'{r[0]:.1f}' for r in rows_out], [r[1] for r in rows_out], color='#f47230'); a1.set_title('공중 거짓 멈춤 (점 수)'); a1.set_xlabel('멈춤 기준 (N)'); a1.grid(axis='y', alpha=.3)
a2.plot([r[0] for r in rows_out], [r[4] for r in rows_out], marker='o', color='#257de0', label='평균')
a2.plot([r[0] for r in rows_out], [r[5] for r in rows_out], marker='s', color='#257de0', ls='--', label='최대')
a2.set_title('닿은 뒤 더 들어간 깊이 (mm)'); a2.set_xlabel('멈춤 기준 (N)'); a2.grid(alpha=.3); a2.legend(frameon=False)
fig.suptitle(f'멈춤 기준별 모의: {", ".join(r[9:15] for r in RUNS)} 측정 곡선 ({len(pts)}점)', fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(out, 'stopn_eval.png'), dpi=130)
log.write(f'end {datetime.datetime.now().isoformat()} ok, points {len(pts)}\n'); log.close()
print('\n'.join(L))
