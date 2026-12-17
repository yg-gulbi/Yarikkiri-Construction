"""잡음 시험: R2 와 같은 지도 448개에 측정 잡음을 넣어 스크래퍼 30점(A) 과 롤러(B, 보정 있음) 비교 (2026-12-15).

잡음 크기 s = 0.15, 0.3 mm (임시값: 자갈 위 롤러 반복 실측 없음). s = 0 은 r2_runs.csv 를 그대로 쓴다.
  A: 점마다 N(0, s).
  B: 롤러 1 mm 점마다 N(0, s) + 줄 전체 N(0, s) (줄마다 하나), 스크래퍼 끝점·겹침점마다 N(0, s).
같은 지도는 두 잡음 크기에서 같은 난수를 쓴다 (크기만 다름). 계획·평가는 r2_xinput 과 같은 함수.
  B2: B 와 같은 잡음을 바퀴 되돌리기(roller_surface) 뒤에 넣음. 되돌리기는 최솟값 계산이라 앞에 넣은 잡음이 높이를 낮게 치우치게 한다
     (14개 시험에서 이 치우침이 목표 높이 오차를 줄여 롤러에 유리하게 나옴) → 판정은 B2 로.
합격 (본 실행 전에 정함): 잡음마다 A − B2 σ 2D 평균 ≥ 0.03 mm 이고 롤러가 나은 지도 ≥ 70 %.
출력: runs.csv, summary.txt, noise.log. 인자 N: 지도 N개만 (_test).
"""
import csv
import json
import os
import random
import statistics as st
import sys
import time
import zlib
from datetime import datetime
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', '20261215_roller2d')
sys.path.insert(0, SRC)
import r2_xinput as R2   # noqa: E402
from r2_xinput import C, FLOOR, M, XS30, build_sweeps, evaluate, roller_to_xz, trap_mean   # noqa: E402
from paving_flatten.roller_plan import roller_surface   # noqa: E402

LEVELS = (0.15, 0.3)
A, B, B2 = 'A_스크래퍼30', 'B_롤러', 'B2_롤러_보정뒤잡음'


def inputs(name, H, s):
    sd = zlib.crc32(name.encode())
    ra, rb, rl = random.Random(sd), random.Random(sd + 1), random.Random(sd + 2)
    fl = lambda z: max(FLOOR + 1.0, z)   # noqa: E731
    a = (XS30, [fl(M.scraper_point(H, x) + ra.gauss(0, s)) for x in XS30])
    m = M.measure(H, sn=s, rnd=rb)
    clean = M.measure(H)['lanes']
    lanes, lanes2 = {}, {}
    for y, c in m['lanes'].items():
        b = rl.gauss(0, s)
        lanes[y] = [(x, z + b) for x, z in c]
        lanes2[y] = [(x, u + (z - z0) + b) for (x, u), (_, z), (_, z0) in zip(roller_surface(clean[y]), c, clean[y])]
    pts = [(x, fl(z)) for x, z in m['points']]
    xs, zs, i1 = roller_to_xz(lanes, pts)
    xs2, zs2, i2 = roller_to_xz(lanes2, pts, r=None)
    return {A: a, B: (xs, zs), B2: (xs2, zs2)}, {A: i1, B: i1, B2: i2}


def one(args):
    name, H = args
    mp, kind = name.split('|')
    true_mean = M.volume(H) / (M.NX * M.NY)
    rows = []
    for s in LEVELS:
        ins, info = inputs(name, H, s)
        for k, (xs, zs) in ins.items():
            t = time.time()
            T = trap_mean(xs, zs)
            sw, _ = build_sweeps(xs, zs, T, dict(C, flat_planner='robust'))
            rows.append(dict(map=mp, kind=kind, sn=s, input=k, plan_s=round(time.time() - t, 2), offset=info[k]['offset'],
                             n_overlap=info[k]['n_overlap'], T_err=T - true_mean, **evaluate(H, sw)))
    return rows


def summary(rows, n):
    L = [f"# 측정 잡음 비교 ({datetime.now().isoformat(timespec='seconds')})", '', f'지도 {n}개. σ mm, 잃음 mm². 잡음 0 은 R2 결과.', '',
         '| 잡음 | 입력 | σ 2D | 최악 | 잃음 | 목표 높이 오차 |', '|---|---|---|---|---|---|']
    for s in (0.0,) + LEVELS:
        for k in (A, B, B2):
            r = [x for x in rows if x['sn'] == s and x['input'] == k]
            if not r:
                continue
            te = '-' if s == 0 else f"{st.mean(x['T_err'] for x in r):+.3f}"
            L.append(f"| {s} | {k} | {st.mean(x['sd2d'] for x in r):.3f} | {st.mean(x['worst'] for x in r):.3f} | {st.mean(x['lost'] for x in r):.1f} | {te} |")
    L += ['', '| 잡음 | 롤러 | 변형 | A − 롤러 평균 | 표준오차 (길이 모양별 묶음) | 롤러가 나은 지도 | 판정 |', '|---|---|---|---|---|---|---|']
    for s, R in [(0.0, B)] + [(s, b) for s in LEVELS for b in (B2, B)]:
        v = {(x['map'], x['kind'], x['input']): x['sd2d'] for x in rows if x['sn'] == s}
        for kd in ('전체', 'flat', 'tilt', 'side', 'ridge'):
            d = {(m, k): v[m, k, A] - v[m, k, R] for m, k, i in v if i == R and kd in ('전체', k)}
            if not d:
                continue
            g = {}
            for (m, _), e in d.items():
                g.setdefault(m, []).append(e)
            g = [st.mean(e) for e in g.values()]
            se = st.stdev(g) / len(g) ** .5 if len(g) > 1 else float('nan')
            mean, win = st.mean(d.values()), sum(e > 0 for e in d.values())
            ok = ('합격' if mean >= 0.03 and win / len(d) >= 0.7 else '불합격') if kd == '전체' else ''
            L.append(f'| {s} | {R} | {kd} | {mean:+.3f} | {se:.3f} | {win}/{len(d)} | {ok} |')
    return '\n'.join(L) + '\n'


def main():
    nmap = int(sys.argv[1]) if len(sys.argv) > 1 else None
    sfx = '_test' if nmap else ''
    t0 = time.time()
    with open(os.path.join(HERE, 'noise.log'), 'a', encoding='utf-8') as log:
        def w(t):
            log.write(t + '\n')
            log.flush()
        w(f"{datetime.now().isoformat(timespec='seconds')} start, levels {LEVELS}, ens {R2.ROBUST_ENS}, iters {C['flat_robust_iters']} seed {C['flat_robust_seed']}, nmap {nmap}, model {M.__file__}")
        try:
            maps = list(json.load(open(os.path.join(SRC, 'maps2d.json'), encoding='utf-8')).items())
            if nmap:
                maps = maps[::max(1, len(maps) // nmap) | 1][:nmap]
            names = {tuple(n.split('|')) for n, _ in maps}
            rows = []
            with Pool(14) as p:
                for i, r in enumerate(p.imap_unordered(one, maps), 1):
                    rows += r
                    if i % 20 == 0 or i == len(maps):
                        w(f'  {i}/{len(maps)} done {time.time() - t0:.0f}s')
            with open(os.path.join(HERE, f'runs{sfx}.csv'), 'w', newline='', encoding='utf-8') as f:
                c = csv.DictWriter(f, fieldnames=list(rows[0]))
                c.writeheader()
                c.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
            for x in csv.DictReader(open(os.path.join(SRC, 'r2_runs.csv'), encoding='utf-8')):
                if x['input'] in (A, B) and (x['map'], x['kind']) in names:
                    rows.append(dict(map=x['map'], kind=x['kind'], input=x['input'], sn=0.0, **{k: float(x[k]) for k in ('sd2d', 'worst', 'lost')}))
            txt = summary(rows, len(maps))
            open(os.path.join(HERE, f'summary{sfx}.txt'), 'w', encoding='utf-8').write(txt)
            print(txt)
        except Exception as e:
            w(f'  ERROR {e!r}')
            raise
        finally:
            w(f"{datetime.now().isoformat(timespec='seconds')} end {time.time() - t0:.0f}s")


if __name__ == '__main__':
    main()
