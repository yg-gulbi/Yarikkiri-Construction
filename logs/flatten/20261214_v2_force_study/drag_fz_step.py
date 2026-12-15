"""당기기(drag) 중 계단에서 Fx·Fz 가 같이 뛰는지 (2026-12-14). x 575~585 와 545~555 중앙값 차(계단 앞→뒤).
depth 0.0 줄(공중으로 추정)과 나머지(자갈 속)를 나눔. 실행: python3 drag_fz_step.py >> run.log"""
import csv, glob, statistics as st, time
print('=== drag_fz_step start', time.strftime('%F %T'))
res = {'air': [], 'sand': []}
for p in sorted(glob.glob('../*_s04_drag/samples.csv')):
    by = {}
    for r in csv.DictReader(open(p)):
        if r['phase'] == 'drag': by.setdefault(r['stroke'], []).append(r)
    for k, rs in by.items():
        x = [float(r['tcp_x']) for r in rs]
        a = [r for r in rs if 575 <= float(r['tcp_x']) <= 585]; b = [r for r in rs if 545 <= float(r['tcp_x']) <= 555]
        if len(a) < 10 or len(b) < 10: continue
        d = {ax: st.median(float(r['ext_' + ax]) for r in b) - st.median(float(r['ext_' + ax]) for r in a) for ax in ('fx', 'fy', 'fz')}
        res['air' if float(rs[0]['depth']) == 0.0 else 'sand'].append(d)
for nm, v in res.items():
    if not v: print(nm, '없음'); continue
    print(f'{nm}: 줄 {len(v)}', ' '.join(f"{ax} 중앙 {st.median(d[ax] for d in v):+.2f} (범위 {min(d[ax] for d in v):+.2f}~{max(d[ax] for d in v):+.2f})" for ax in ('fx', 'fy', 'fz')))
print('=== drag_fz_step end', time.strftime('%F %T'))
