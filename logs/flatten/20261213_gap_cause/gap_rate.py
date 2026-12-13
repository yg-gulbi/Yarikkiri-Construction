"""phase 별 끊김 발생률 (2026-12-13): 같은 점·phase 안 샘플 간격 합(관측 시간) 대비 >0.1 / >0.5 s 끊김 수."""
import csv, glob, os, sys, collections
root = sys.argv[1]
T = collections.Counter(); G1 = collections.Counter(); G5 = collections.Counter()
for f in glob.glob(f'{root}/*_s04_surf/samples.csv') + glob.glob(f'{root}/*_s04_drag/samples.csv'):
    rows = list(csv.DictReader(open(f)))
    for a, b in zip(rows, rows[1:]):
        ka = (a.get('phase'), a.get('point', a.get('stroke'))); kb = (b.get('phase'), b.get('point', b.get('stroke')))
        if ka != kb: continue
        d = float(b['t']) - float(a['t']); q = b.get('phase')
        T[q] += d; G1[q] += d > 0.1; G5[q] += d > 0.5
out = ['phase | 관측 분 | >0.1 s /분 | >0.5 s /분']
for q in sorted(T, key=lambda k: -T[k]):
    out.append(f'{q} | {T[q]/60:.1f} | {G1[q]/(T[q]/60):.1f} | {G5[q]/(T[q]/60):.1f}')
print('\n'.join(out)); open('gap_rate.txt', 'w').write('\n'.join(out))
