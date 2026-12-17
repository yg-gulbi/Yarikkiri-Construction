"""기존 가운데 한 줄 스크래퍼 측정에서 Mx 로 좌우(접촉 y)를 알 수 있나 (2026-12-15). 읽기만 함. 기록 mx.log
점마다 하강 중 닿기 전(접촉 z + 1~3 mm) 과 마지막 n 샘플의 ΔFz, ΔMx. 접촉 y 추정 = ΔMx/ΔFz.
공중 잡음: 같은 공중 구간을 n 샘플 묶음으로 나눈 평균의 흩어짐."""
import csv, glob, json, os, statistics as st, datetime
L = '/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten'
out = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mx.log'), 'a')
def say(*a):
    print(*a); print(*a, file=out)
say('start', datetime.datetime.now().isoformat(timespec='seconds'))
N = 5; allnoise = []; alld = []; tot = 0; lim = []
for f in sorted(glob.glob(L + '/2026121*_s04_surf/samples.csv')):
    try: S = {p['point']: p for p in json.load(open(os.path.dirname(f) + '/summary.json')).get('points', [])}
    except Exception: continue
    g = {}
    for r in csv.DictReader(open(f)):
        try: g.setdefault((int(r['point']), r['phase']), []).append([float(r[k]) for k in ('tcp_z', 'ext_fz', 'ext_mx')])
        except (ValueError, KeyError): pass
    if not tot: say('phases', sorted({k[1] for k in g}))
    ys, nz = [], []
    for k, p in S.items():
        zc = p.get('z_contact')
        if not zc or p.get('stop_reason') != 'stop_n': continue
        d = max((v for (q, ph), v in g.items() if q == k and ph not in ('base',)), key=len, default=[])
        lo = min(range(len(d)), key=lambda i: d[i][0]) if d else 0
        d = d[:lo + 1]
        air = [r for r in d if zc + 1 < r[0] < zc + 3]
        if len(air) < 3 * N or len(d) < N: continue
        f0, m0 = st.median(r[1] for r in air), st.median(r[2] for r in air)
        e = d[-3:]; df, dm = st.mean(r[1] for r in e) - f0, st.mean(r[2] for r in e) - m0
        b = [st.mean(r[2] for r in air[i:i + 3]) for i in range(0, len(air) - 2, 3)]
        tot += 1; nz.append(st.pstdev(b))
        if df > 0.5: ys.append((p['x'], dm / df * 1000, df))
    if ys:
        allnoise += nz; alld += [y for _, y, _ in ys]
        say(os.path.basename(os.path.dirname(f)), f"점 {len(ys)}, 추정 y 중앙 {st.median(y for _, y, _ in ys):+.0f} mm, 흩어짐 {st.pstdev([y for _, y, _ in ys]):.0f}, 공중 Mx 잡음 {st.median(nz):.3f} N·m, ΔFz {st.median(d for *_, d in ys):.2f} N")
n = st.median(allnoise)
say(f"합계 {len(alld)}점: |y| > 37.5 (날 밖 = 불가능한 값) {sum(abs(y) > 37.5 for y in alld) / len(alld):.0%}; 공중 Mx 잡음 중앙 {n:.3f} N·m → 1 N 접촉에서 y 오차 약 ±{n * 1000:.0f} mm (날 반폭 37.5)")
say('end', datetime.datetime.now().isoformat(timespec='seconds'))
