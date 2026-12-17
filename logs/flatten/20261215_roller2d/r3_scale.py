"""R3: 좌우 차이 크기별 y 정리 효과 (2026-12-15). x 단면 28개(112 중 4개마다) × tilt/side/ridge × 크기 1·2·3배 = 252개.
크기 k: 열(x)마다 평균에서 벗어난 몫(15 mm 이동 평균으로 잔요철 제외)을 k 배. 바닥 6.2 아래는 6.2.
순서 X/YX/XY/XYX (r3_yplan 과 같음) + AUTO = 예상 지도(롤러 측정)에서 J 가 가장 작은 순서 선택 (참 지도는 안 봄).
J = σ2D + 0.005·잃음 + 0.0005·시간. 롤러 좌우 차 lr = 줄 ±25 윗면 차의 |평균|, 볼록 mid = 가운데 줄 − 바깥 두 줄 평균의 |평균|.
출력 r3_scale.csv, r3_scale_summary.txt, r3_scale.log"""
import csv, json, os, statistics as st, sys, time
from datetime import datetime
from multiprocessing import Pool
import r3_yplan as R
import numpy as np
from paving_flatten import plan_y as P, sweep_model2d as M
from paving_flatten.roller_plan import roller_surface, roller_to_xz
HERE = R.HERE


def box(A, w=15):
    for ax in (0, 1):
        n = A.shape[ax]
        c = np.insert(np.cumsum(A, ax), 0, 0, ax)
        a, b = np.maximum(np.arange(n) - w // 2, 0), np.minimum(np.arange(n) + w // 2 + 1, n)
        A = (np.take(c, b, ax) - np.take(c, a, ax)) / np.expand_dims(b - a, 1 - ax)
    return A


def scaled(H, k):
    H = np.array(H)
    return np.maximum(H + (k - 1) * box(H - H.mean(0)), 6.2)


def J(e, sw):
    t = sum(abs(s.get('x1', 0) - s.get('x0', 0)) + abs(s.get('y1', 0) - s.get('y0', 0)) for s in sw) / 10 + 20 * len(sw)
    return e['sd2d'] + 0.005 * e['lost'] + 0.0005 * t


def one(a):
    name, H0, k = a
    H = scaled(H0, k).tolist()
    _, pl = R.one((name, H))
    pl = pl[name]
    m = M.measure(H)
    pts = [(x, max(7.2, z)) for x, z in m['points']]
    info = roller_to_xz(m['lanes'], pts)[2]
    s = {y: np.array([z for _, z in roller_surface(c)]) for y, c in m['lanes'].items()}
    E = P.map_from_lanes({y: roller_surface(c) for y, c in m['lanes'].items()}, [(x, z - info['offset']) for x, z in pts if not 385 <= x <= 630])
    pred = {v: J(R.evaluate(E, sw), sw) for v, sw in pl.items()}
    pl['AUTO'] = pl[min(pred, key=pred.get)]
    nm, kd = name.split('|')
    out = []
    for v, sw in pl.items():
        e = R.evaluate(H, sw)
        out.append(dict(map=nm, kind=kd, k=k, var=v, lr=abs(float((s[25.0] - s[-25.0]).mean())), mid=abs(float((s[0.0] - (s[25.0] + s[-25.0]) / 2).mean())),
                        J=J(e, sw), pick=min(pred, key=pred.get), **e))
    return out


if __name__ == '__main__':
    t0 = time.time()
    log = open(os.path.join(HERE, 'r3_scale.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} start ens {P.ROBUST_ENS} drag {R.C['flat_drag_mm']}\n"); log.flush()
    try:
        maps = list(json.load(open(os.path.join(HERE, 'maps2d.json'))).items())
        jobs = [(n, H, k) for i, (n, H) in enumerate(maps) if (i // 4) % 4 == 0 and not n.endswith('flat') for k in (1, 2, 3)]
        jobs = jobs[:int(sys.argv[1])] if len(sys.argv) > 1 else jobs
        rows = []
        with Pool(12) as p:
            for i, r in enumerate(p.imap_unordered(one, jobs), 1):
                rows += r
                if i % 20 == 0 or i == len(jobs):
                    log.write(f"  {datetime.now():%H:%M:%S} {i}/{len(jobs)}\n"); log.flush()
        with open(os.path.join(HERE, 'r3_scale.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader()
            w.writerows({k: round(float(v), 4) if isinstance(v, float) else v for k, v in r.items()} for r in rows)
        L = [f"# R3 크기별 ({len(jobs)}개)", '', '| 변형 | 크기 | 롤러 좌우 차 | 볼록 | 순서 | σ 2D | 최악 | 줄 평균 차 | 잃음 | J | x 쓸기 | y 쓸기 |', '|' + '---|' * 12]
        for kd in ('tilt', 'side', 'ridge'):
            for k in (1, 2, 3):
                for v in R.VARS + ('AUTO',):
                    r = [x for x in rows if (x['kind'], x['k'], x['var']) == (kd, k, v)]
                    if r:
                        a = {q: st.mean(float(x[q]) for x in r) for q in ('lr', 'mid', 'sd2d', 'worst', 'cross', 'lost', 'J', 'nx', 'ny')}
                        L.append(f"| {kd} | {k} | {a['lr']:.2f} | {a['mid']:.2f} | {v} | {a['sd2d']:.3f} | {a['worst']:.3f} | {a['cross']:.3f} | {a['lost']:.1f} | {a['J']:.3f} | {a['nx']:.1f} | {a['ny']:.1f} |")
        open(os.path.join(HERE, 'r3_scale_summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n'); print('\n'.join(L))
    except Exception as e:
        log.write(f'  ERROR {e!r}\n'); raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} end {time.time() - t0:.0f}s\n"); log.close()
