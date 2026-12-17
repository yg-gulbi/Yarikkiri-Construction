"""R2: 롤러 지도 입력으로 x 축 계획(plan_robust, 지금 패키지 그대로) 시험 (2026-12-15).

지도: maps2d.json 448개 (x 단면 112 × y 변형 flat/tilt/side/ridge). y 정리 없음.
입력 (같은 2D 참 지도에서):
  A 스크래퍼30 : probe_xs 30점, 점마다 날 끝선(y 75 mm) 위 최고점 (sweep_model2d.scraper_point), 바닥+1 아래는 바닥+1
  B0 롤러궤적  : 아래 B 에서 바퀴 되돌리기(roller_surface) 없이 궤적 그대로
  B 롤러       : 롤러 3줄 (바퀴 궤적 → roller_surface 로 윗면 추정)(y −25/0/+25) 평균 곡선 + 스크래퍼 끝점, 겹침점 390·630 으로 높이 맞춤 (roller_plan.roller_to_xz)
  C 참평균     : 참 지도의 y 평균 단면 1 mm (입력이 완벽할 때의 상한, 실기에는 없음)
평가: 2D 참 지도에 x 쓸기 (날 가운데 y 0, 폭 75) 를 12가지 가정(plan_sweep.ROBUST_ENS)으로 →
  sd2d = x 365~650 × y −40~40 σ, sd_band = 날이 덮는 y −37~37 σ, lost = 잃음 mm³ / 75 (날 폭 1 mm 당, 1차원과 같은 단위), dmean = 평균 높이 변화.
출력: r2_runs.csv, r2_summary.txt, r2.log
"""
import csv
import json
import os
import statistics as st
import sys
import time
from datetime import datetime
from multiprocessing import Pool

from paving_flatten import sweep_model2d as M
from paving_flatten.params import PARAMS
from paving_flatten.plan_sweep import ROBUST_ENS, build_sweeps, load_cap
from paving_flatten.roller_plan import roller_to_xz
from paving_flatten.surface_report import trap_mean

HERE = os.path.dirname(os.path.abspath(__file__))
C = dict(PARAMS)
FLOOR = 6.2
XS30 = sorted({round(float(v), 1) for v in C["flat_xs"]} | {float(C["flat_far_x"]), float(C["flat_end_x"])}, reverse=True)   # scraper_pick.probe_xs 와 같음 (rclpy 없이)


def inputs(H):
    a = (XS30, [max(FLOOR + 1.0, M.scraper_point(H, x)) for x in XS30])
    m = M.measure(H)
    xs, zs, info = roller_to_xz(m['lanes'], [(x, max(FLOOR + 1.0, z)) for x, z in m['points']])
    b = (xs, zs)
    xs0, zs0, _ = roller_to_xz(m['lanes'], [(x, max(FLOOR + 1.0, z)) for x, z in m['points']], r=None)
    xc = [float(x) for x in range(M.WALL_X[0], M.WALL_X[1] + 1)]
    c = (xc, [sum(H[i][j] for i in range(M.NY)) / M.NY for j in range(M.NX)])
    return dict(A_스크래퍼30=a, B0_롤러궤적=(xs0, zs0), B_롤러=b, C_참평균=c), info


def evaluate(H, sw):
    T = M.volume(H) / (M.NX * M.NY)
    s0 = M.stats(H)
    out = []
    for d, e in ROBUST_ENS:
        G = [list(r) for r in H]
        lost = sum(M.sweep_x(G, dict(s, cut=s['z'] - d, cap=load_cap(s['z'] - d, C)), T, fill_eff=e) for s in sw)
        a, b = M.stats(G), M.stats(G, y_rng=(-37, 37))
        out.append(dict(sd2d=a['sd'], sd_band=b['sd'], lost=lost / M.BLADE_W, dmean=a['mean'] - s0['mean']))
    return dict(sd2d=st.mean(o['sd2d'] for o in out), worst=max(o['sd2d'] for o in out), sd_band=st.mean(o['sd_band'] for o in out),
                lost=st.mean(o['lost'] for o in out), dmean=st.mean(o['dmean'] for o in out), n=len(sw), sd0=s0['sd'])


def one(args):
    name, H = args
    t = time.time()
    ins, info = inputs(H)
    rows = []
    for k, (xs, zs) in ins.items():
        t1 = time.time()
        sw, _ = build_sweeps(xs, zs, trap_mean(xs, zs), dict(C, flat_planner='robust'))
        rows.append(dict(map=name.split('|')[0], kind=name.split('|')[1], input=k, plan_s=round(time.time() - t1, 2),
                         offset=info['offset'], **evaluate(H, sw)))
    return rows, time.time() - t


def main():
    nmap = int(sys.argv[1]) if len(sys.argv) > 1 else None
    t0 = time.time()
    log = open(os.path.join(HERE, 'r2.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} r2 start, ens {ROBUST_ENS}, robust iters {C['flat_robust_iters']} seed {C['flat_robust_seed']}, "
              f"drag {C['flat_drag_mm']}, lanes {M.LANES}, scraper {M.SCRAPER_XS}, nmap {nmap}\n")
    log.flush()
    try:
        maps = list(json.load(open(os.path.join(HERE, 'maps2d.json'), encoding='utf-8')).items())
        if nmap:
            maps = [m for i, m in enumerate(maps) if (i // 4) % max(1, len(maps) // 4 // max(1, nmap // 4)) == 0][:nmap]   # 변형 4종이 고르게
        rows = []
        with Pool(14) as p:
            for i, (r, dt) in enumerate(p.imap_unordered(one, maps), 1):
                rows += r
                if i % 20 == 0 or i == len(maps):
                    log.write(f"  {i}/{len(maps)} done (last {dt:.0f}s)\n")
                    log.flush()
        sfx = '_test' if nmap else ''
        with open(os.path.join(HERE, f'r2_runs{sfx}.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
        L = [f"# R2 롤러 입력 x 축 계획 ({datetime.now().isoformat(timespec='seconds')})", '',
             f"지도 {len(maps)}개. 계획 = plan_robust (seed 0, 1500회). 평가 = 2D 참 지도 12가지 가정 평균. σ mm, 잃음 mm² (날 폭 1 mm 당).", '',
             '| 변형 | 입력 | 처음 σ | σ 2D | 최악 | σ 날 폭 안 | 잃음 | 평균 높이 변화 | 쓸기 수 | 계획 s |', '|---|---|---|---|---|---|---|---|---|---|']
        kinds = ['flat', 'tilt', 'side', 'ridge', '전체']
        for kd in kinds:
            for inp in ('A_스크래퍼30', 'B0_롤러궤적', 'B_롤러', 'C_참평균'):
                r = [x for x in rows if x['input'] == inp and (kd == '전체' or x['kind'] == kd)]
                if not r:
                    continue
                L.append(f"| {kd} | {inp} | {st.mean(x['sd0'] for x in r):.2f} | {st.mean(x['sd2d'] for x in r):.3f} | {st.mean(x['worst'] for x in r):.3f} | "
                         f"{st.mean(x['sd_band'] for x in r):.3f} | {st.mean(x['lost'] for x in r):.1f} | {st.mean(x['dmean'] for x in r):+.3f} | "
                         f"{st.mean(x['n'] for x in r):.1f} | {st.mean(x['plan_s'] for x in r):.1f} |")
        L.append('')
        for kd in kinds:
            r = {(x['map'], x['kind']): {} for x in rows if kd == '전체' or x['kind'] == kd}
            for x in rows:
                if (x['map'], x['kind']) in r:
                    r[(x['map'], x['kind'])][x['input']] = x['sd2d']
            d = [v['A_스크래퍼30'] - v['B_롤러'] for v in r.values() if len(v) == 4]
            if d:
                L.append(f"- {kd}: A − B σ 평균 {st.mean(d):+.3f}, 최소 {min(d):+.3f}, 최대 {max(d):+.3f}, 롤러가 나쁜 지도 {sum(v < 0 for v in d)}/{len(d)}")
        offs = [x['offset'] for x in rows if x['input'] == 'B_롤러']
        L.append(f"- 겹침점 높이 맞춤 (스크래퍼 − 롤러 평균): 평균 {st.mean(offs):+.2f}, 최소 {min(offs):+.2f}, 최대 {max(offs):+.2f} mm")
        txt = '\n'.join(L) + '\n'
        open(os.path.join(HERE, f'r2_summary{sfx}.txt'), 'w', encoding='utf-8').write(txt)
        print(txt)
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} r2 end {time.time() - t0:.0f}s\n")
        log.close()


if __name__ == '__main__':
    main()
