import csv, json, glob, os, datetime, statistics as st
root = '/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/'
out = root + '20261215_net_compare/'
print('start', datetime.datetime.now().isoformat())
rows = []
for f in sorted(glob.glob(root + '2026121*_*/samples.csv')):
    d = os.path.dirname(f); rid = os.path.basename(d)
    try: j = json.load(open(d + '/run.json'))
    except Exception: continue
    cmd = j.get('command', '')
    host = 'server' if '/home/ms-01/' in cmd else ('laptop' if '/home/yg-gulbi/' in cmd else '?')
    r = list(csv.DictReader(open(f)))
    if len(r) < 20: continue
    # 같은 phase 연속 구간 안의 간격만
    g = []; gp = {}
    for a, b in zip(r, r[1:]):
        if a.get('phase') != b.get('phase') or a.get('point') != b.get('point') or a.get('stroke') != b.get('stroke'): continue
        k = 't' if 't' in b else 't_rel'
        if k not in b: break
        dt = float(b[k]) - float(a[k])
        if dt < 0: continue
        g.append(dt); gp.setdefault(b.get('phase'), []).append(dt)
    if not g: continue
    dur = sum(g) / 60
    gs = sorted(g)
    rows.append(dict(run=rid, host=host, result=j.get('result'), n=len(r), min=round(dur, 2),
        med_ms=round(gs[len(gs)//2]*1000, 1), p99_ms=round(gs[int(len(gs)*0.99)]*1000, 0), max_s=round(gs[-1], 2),
        gt02=sum(x > 0.2 for x in g), gt05=sum(x > 0.5 for x in g), gt1=sum(x > 1.0 for x in g),
        gt05_per_min=round(sum(x > 0.5 for x in g)/dur, 2) if dur else 0,
        hz=round(len(g)/sum(g), 0)))
with open(out + 'per_run.csv', 'w', newline='') as fo:
    w = csv.DictWriter(fo, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for h in ['laptop', 'server']:
    x = [r for r in rows if r['host'] == h]
    if not x: continue
    m = sum(r['min'] for r in x)
    print(h, 'runs', len(x), 'dates', sorted({r['run'][:8] for r in x}), f"총 {m:.1f}분",
          'med_ms 중앙', st.median(r['med_ms'] for r in x), 'hz 중앙', st.median(r['hz'] for r in x),
          '>0.5s/분', round(sum(r['gt05'] for r in x)/m, 2), '>1s 합', sum(r['gt1'] for r in x), 'max', max(r['max_s'] for r in x))
print('end', datetime.datetime.now().isoformat())
