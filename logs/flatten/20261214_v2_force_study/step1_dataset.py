"""1단계: s04_surf 전부를 점 표·샘플 표로 묶고, 실행 사이 사건(쓸기 등)으로 반복 측정 쌍 후보를 찾는다 (2026-12-14).
실행: python3 step1_dataset.py >> run.log"""
import csv, glob, json, os, statistics as st, time
print('=== step1 start', time.strftime('%F %T'))
ROOT = '..'
dirs = sorted(d for d in os.listdir(ROOT) if d[:4] == '2026' and os.path.isdir(f'{ROOT}/{d}'))
surf = [d for d in dirs if d.endswith('_s04_surf')]
P, S, skipped = [], [], []
for d in surf:
    p = f'{ROOT}/{d}'
    if not os.path.exists(f'{p}/samples.csv'):
        skipped.append((d, 'samples.csv 없음')); continue
    rj = json.load(open(f'{p}/run.json')) if os.path.exists(f'{p}/run.json') else {}
    conf = rj.get('config', {})
    sm = json.load(open(f'{p}/summary.json')) if os.path.exists(f'{p}/summary.json') else {}
    pts = {q['point']: q for q in sm.get('points', [])}
    result = rj.get('result')
    rows = list(csv.DictReader(open(f'{p}/samples.csv')))
    if not rows:
        skipped.append((d, '샘플 0')); continue
    by = {}
    for r in rows: by.setdefault(int(r['point']), []).append(r)
    for k, rs in by.items():
        base = [r for r in rs if r['phase'] == 'base']; dn = [r for r in rs if r['phase'] == 'down']
        if not base or len(dn) < 10:
            skipped.append((d, f'점 {k}: 기준 {len(base)} / 하강 {len(dn)}')); continue
        t = [float(r['t']) for r in dn]; dts = [b - a for a, b in zip(t, t[1:])]
        q = pts.get(k, {})
        P.append(dict(run=d[:15], start=rj.get('start', ''), commit=rj.get('git', {}).get('commit', '')[:7], result=result,
                      pt=k, x=float(dn[0]['x_cmd']), y=round(float(base[0]['tcp_y']), 1), z_top=round(float(base[0]['tcp_z']), 2),
                      stop_n=conf.get('stop_n'), n_stop=conf.get('n_stop', ''), thr_n=conf.get('thr_n'), gap_s=conf.get('gap_s', ''),
                      n_down=len(dn), dt_med=round(st.median(dts), 4), n_gap=sum(x > 0.1 for x in dts), gap_max=round(max(dts), 2),
                      stop_reason=q.get('stop_reason', ''), z_contact=q.get('z_contact'), z_end=round(float(dn[-1]['tcp_z']), 3)))
        for r in rs:
            S.append([d[:15], k, r['phase'], r['t'], r['tcp_x'], r['tcp_z'], r['ext_fx'], r['ext_fy'], r['ext_fz'], r.get('jw_fz', '')])
with open('points.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(P[0])); w.writeheader(); w.writerows(P)
with open('samples_all.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['run', 'pt', 'phase', 't', 'x', 'z', 'fx', 'fy', 'fz', 'jw_fz']); w.writerows(S)
print('surf 폴더', len(surf), '점', len(P), '샘플', len(S))
print('제외', len(skipped)); [print('  ', *s) for s in skipped]
# 실행 순서: surf 사이에 있었던 다른 실행
print('--- 시간순 surf 실행과 그 사이 실행')
tl = []
for i, d in enumerate(surf):
    pr = [x for x in P if x['run'] == d[:15]]
    if not pr: continue
    prev = surf[i - 1] if i else None
    between = [x for x in dirs if prev and prev < x < d and not x.endswith('_s04_surf')]
    kinds = sorted({x.split('_', 2)[2] for x in between})
    sweep = any(k in ('scr_flatten', 's04_drag') for k in kinds)
    tl.append(dict(run=d[:15], n=len(pr), y=pr[0]['y'], xs=f"{min(p['x'] for p in pr):.0f}-{max(p['x'] for p in pr):.0f}",
                   stop_n=pr[0]['stop_n'], gaps=sum(p['n_gap'] for p in pr), between=kinds, sweep_between=sweep))
    print(f"{d[:15]} 점{len(pr):2d} y {pr[0]['y']} x {tl[-1]['xs']} stop_n {pr[0]['stop_n']} n_stop {pr[0]['n_stop']} 끊김 {tl[-1]['gaps']:3d} 사이: {kinds}")
json.dump(tl, open('timeline.json', 'w'), ensure_ascii=False, indent=1)
print('=== step1 end', time.strftime('%F %T'))
