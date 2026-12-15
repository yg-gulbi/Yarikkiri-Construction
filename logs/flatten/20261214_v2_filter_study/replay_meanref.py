"""F-1~F-3 재생 시험 (2026-12-14): 기존 s04_surf 하강 샘플에 지금 규칙(평균 기준, 원값)과 새 규칙(중앙값 기준, SpikeFilter)을 적용.
F-1 닿기 1 mm 위 거짓 정지 0건(새 규칙이 지금보다 늘지 않음) / F-2 정지 높이 지연 ≤ 0.1 mm / F-3 125802·135018·144859 점 비교
실행: PYTHONPATH=<paving_flatten> python3 replay.py > replay.log"""
import csv, glob, json, os, statistics as st, sys, time
from paving_flatten.force_filter import SpikeFilter
print('variant: 필터 O, 기준 평균 유지'); print('start', time.strftime('%F %T'), 'params stop_n 1.0 n_stop 3 air 2.0 skip 0.5 gap 0.1 win 5 k 3 floor 0.3')
STOP, NST, AIR, SKIP, GAP = 1.0, 3, 2.0, 0.5, 0.1

def judge(z, f, t, ztop, use_filter):
    filt = SpikeFilter(); air = []; over = 0; scaled = False
    def in_air(zz): return ztop - AIR - SKIP < zz <= ztop - SKIP
    for i in range(len(z)):
        if i and t[i] - t[i-1] > GAP: filt.reset()
        v = filt(f[i]) if use_filter else f[i]
        if in_air(z[i]): air.append(f[i])
        if len(air) >= 3 and z[i] <= ztop - AIR - SKIP:
            if use_filter and not scaled: filt.set_scale(air); scaled = True
            ref = st.mean(air)
            over = over + 1 if v is not None and v - ref >= STOP else 0
            if over >= NST: return i, 0
    if not use_filter: return None, 0
    # 데이터 끝까지 안 멈추면 마지막 원값이 이어진다고 보고 추가 샘플 수
    for extra in range(1, 51):
        v = filt(f[-1])
        over = over + 1 if v is not None and v - (st.mean(air) if air else 0) >= STOP else 0
        if over >= NST: return len(z) - 1, extra
    return None, None

res = []
for d in sorted(glob.glob('../2026121[23]_*_s04_surf')):
    if not os.path.exists(f'{d}/summary.json'): continue
    pts = {p['point']: p for p in json.load(open(f'{d}/summary.json')).get('points', [])}
    by = {}
    for r in csv.DictReader(open(f'{d}/samples.csv')): by.setdefault(int(r['point']), []).append(r)
    for k, rs in by.items():
        base = [r for r in rs if r['phase'] == 'base']; dn = [r for r in rs if r['phase'] == 'down']
        if not base or len(dn) < 20 or k not in pts: continue
        ztop = float(base[0]['tcp_z'])
        z = [float(r['tcp_z']) for r in dn]; f = [float(r['ext_fz']) for r in dn]; t = [float(r['t']) for r in dn]
        a, _ = judge(z, f, t, ztop, False); b, ex = judge(z, f, t, ztop, True)
        zc = pts[k].get('z_contact')
        res.append(dict(run=os.path.basename(d)[:15], pt=k, x=float(dn[0]['x_cmd']), why=pts[k].get('stop_reason'), zc=zc,
                        cur_z=None if a is None else z[a], new_z=None if b is None else z[b], extra=ex,
                        cur_idx=a, new_idx=b))
json.dump(res, open('replay_meanref.json', 'w'), ensure_ascii=False, indent=1)
def early(zs, zc): return zs is not None and zc is not None and zs > zc + 1.0
print('points', len(res))
for name in ('cur', 'new'):
    e = [r for r in res if early(r[f'{name}_z'], r['zc'])]
    fl = [r for r in res if r['zc'] is None and r[f'{name}_z'] is not None]
    print(f'F-1 {name}: 닿기 1 mm 위 정지 {len(e)}건, 닿음 없는 점에서 정지 {len(fl)}건')
    for r in e + fl: print('   ', r['run'], r['pt'], r['x'], 'stop z', round(r[f'{name}_z'], 2), 'zc', r['zc'] and round(r['zc'], 2))
both = [r for r in res if r['cur_idx'] is not None and r['new_idx'] is not None]
dl = [(r['cur_z'] - r['new_z']) + 0.02 * (r['extra'] or 0) for r in both]
print('F-2 지연 mm: 점', len(both), 'median', round(st.median(dl), 3), 'max', round(max(dl), 3), '>0.1mm', sum(x > 0.1 for x in dl))
for r, x in zip(both, dl):
    if x > 0.1 or x < -0.1: print('   ', r['run'], r['pt'], r['x'], 'cur', round(r['cur_z'], 2), 'new', round(r['new_z'], 2), 'extra', r['extra'], 'Δ', round(x, 2))
nn = [r for r in res if r['cur_idx'] is not None and r['new_idx'] is None]
print('지금은 멈추고 새 규칙은 안 멈춤(50샘플 연장 뒤에도)', len(nn), [(r['run'], r['pt']) for r in nn])
print('F-3')
for r in res:
    if r['run'] in ('20261213_125802', '20261213_135018') or (r['run'] == '20261213_144859' and r['pt'] in (7, 8)):
        print('   ', r['run'], r['pt'], r['x'], 'zc', r['zc'] and round(r['zc'], 2), 'cur', r['cur_z'] and round(r['cur_z'], 2), 'new', r['new_z'] and round(r['new_z'], 2), 'extra', r['extra'])
print('end', time.strftime('%F %T'))
