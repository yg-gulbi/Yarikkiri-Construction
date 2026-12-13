"""힘 값 끊김 원인 분석 (2026-12-13). 입력: logs/flatten/*_s04_surf/samples.csv, *_s04_drag/samples.csv
샘플 간격 dt 를 run·phase 별로 모아 분포, 길이 군집, 주기성(끊김 사이 간격)을 본다."""
import csv, glob, os, sys, statistics as st, collections, datetime
root = sys.argv[1]
out = []
def p(*a):
    s = ' '.join(str(x) for x in a); print(s); out.append(s)
p('run', datetime.datetime.now().isoformat())
allg = []
for f in sorted(glob.glob(f'{root}/*_s04_surf/samples.csv') + glob.glob(f'{root}/*_s04_drag/samples.csv')):
    rows = list(csv.DictReader(open(f)))
    if len(rows) < 50: continue
    t = [float(r['t']) for r in rows]; ph = [r.get('phase', '') + '|' + r.get('point', r.get('stroke', '')) for r in rows]
    dts = [(t[i] - t[i-1], ph[i].split('|')[0], t[i-1]) for i in range(1, len(t)) if ph[i] == ph[i-1]]   # 같은 점·같은 phase 안만
    g = [(d, q, t0) for d, q, t0 in dts if d > 0.1]
    allg += [(os.path.basename(os.path.dirname(f)), d, q, t0) for d, q, t0 in g]
    norm = [d for d, _, _ in dts if d <= 0.1]
    gt = [t0 for d, _, t0 in g if d > 0.5]
    iv = [b - a for a, b in zip(gt, gt[1:])]
    p(f"{os.path.basename(os.path.dirname(f))}: n {len(dts)} 정상 중앙 {1000*st.median(norm):.0f} ms, >0.1 s {len(g)}, >0.5 s {len(gt)}, "
      f"끊김 사이 간격 중앙 {st.median(iv) if iv else float('nan'):.1f} s, 길이 {[round(d,2) for d,_,_ in g if d>0.5][:12]}")
p('\n## 끊김 길이 분포 (>0.1 s, 전체)')
bins = collections.Counter(min(round(d, 1), 4.0) for _, d, _, _ in allg)
for k in sorted(bins): p(f'{k:4.1f} s: {"#" * min(bins[k], 80)} {bins[k]}')
p('\n## phase 별 (>0.5 s)')
c = collections.Counter(q for _, d, q, _ in allg if d > 0.5); p(dict(c))
open('gap_stats.txt', 'w').write('\n'.join(out))
