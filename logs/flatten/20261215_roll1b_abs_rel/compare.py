"""ROLL-1b 힘 방식 비교 (abs / rel, 2 N × 10 s × 3번). 사용: python3 compare.py <s05_roll 폴더>...
판정값: 안정 구간(hold 마지막 5 s) ΔFz 시간 평균. 방식마다 회차 폭(최대 − 최소) ≤ 0.3 N 이면 쓸 만함 →
폭이 작은 쪽 선택, 폭 차이 < 0.1 N 이면 목표에 가까운 쪽. 평균과 목표의 차이는 force_bias_n 후보로만 적음 (실제 힘은 저울 미확인).
"""
import csv
import json
import os
import statistics as st
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))


def load(d):
    s = json.load(open(os.path.join(d, 'run.json'), encoding='utf-8'))
    c = next(v for v in [s, *s.values()] if isinstance(v, dict) and 'force_n' in v)
    h = [(float(r['t']), float(r['tcp_z']), float(r['dfz'])) for r in csv.DictReader(open(os.path.join(d, 'samples.csv'))) if r['phase'] == 'hold']
    if not h:
        return dict(run=os.path.basename(d.rstrip('/')), mode=c.get('force_mode', 'abs'), target=c['force_n'], n=0)
    e = [x for x in h if x[0] >= h[-1][0] - 5.0]
    f, z, dt = [x[2] for x in e], [x[1] for x in e], [b[0] - a[0] for a, b in zip(h, h[1:])]
    return dict(run=os.path.basename(d.rstrip('/')), mode=c.get('force_mode', 'abs'), target=c['force_n'], bias=c.get('force_bias_n', 0.0), n=len(h),
                dur=h[-1][0] - h[0][0], hz=len(h) / (h[-1][0] - h[0][0]), gap=max(dt), f=st.mean(f), sd=st.pstdev(f), z=st.mean(z), zsd=st.pstdev(z))


def main():
    rows = [load(d) for d in sys.argv[1:]]
    L = [f"# ROLL-1b abs / rel 비교 ({datetime.now().isoformat(timespec='seconds')})", '', '| 실행 | 방식 | 목표 N | ΔFz 마지막 5 s | σ | z | z σ | 시간 s | Hz | 최대 끊김 s |', '|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        L.append(f"| {r['run']} | {r['mode']} | {r['target']} | " + (f"{r['f']:.2f} | {r['sd']:.2f} | {r['z']:.2f} | {r['zsd']:.3f} | {r['dur']:.1f} | {r['hz']:.0f} | {r['gap']:.2f} |" if r['n'] else 'hold 기록 없음 | | | | | | |'))
    L.append('')
    for m in ('abs', 'rel'):
        for t in sorted({r['target'] for r in rows if r['mode'] == m and r['n']}):
            f = [r['f'] for r in rows if r['mode'] == m and r['target'] == t and r['n']]
            L.append(f"- {m} {t} N ({len(f)}번): 평균 {st.mean(f):.2f}, 폭 {max(f) - min(f):.2f} N, 목표 − 평균 {t - st.mean(f):+.2f} N"
                     + ('' if len(f) >= 3 else ' → 3번 미만, 판정 안 함'))
    txt = '\n'.join(L) + '\n'
    open(os.path.join(HERE, 'compare.md'), 'a', encoding='utf-8').write(txt + '\n')
    print(txt)


main()
