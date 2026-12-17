"""0b단계: 오프셋 0 기준선 — δ 묶음 −0.5/0/0.5/1 (plan_sweep.ROBUST_ENS, 2026-12-15), 측정 30점 (scraper_pick.probe_xs).

(아래는 0단계 설명 그대로. 다른 점: 측정점 30, 평가 묶음 = 패키지 ROBUST_ENS, dmean = 쓴 뒤 평균 − Tw, pkg_ot 비교 추가)

탐색 루프는 plan_sweep.plan_robust 와 같은 코드(바꾸기 확률·연산·점수 robust_score)에 기록만 붙였다.
지도: 112개 (연구 12 + 시나리오 100). 계획 입력 = 27점 측정(잡음 0). 평가 = 참 지도 12가지 가정 평균 σ칸 (validate.py 와 같음).
변형: seed 0..S-1, 각 ITERS 회. 체크포인트 CK 마다 최선 J 와 계획을 남긴다.
  - seed0 @1500       = 지금 패키지 (pkg_robust 0.45 와 같아야 함)
  - best-of-S @k      = 출발 seed S개 중 J 최선 (재시작에 계산 S배)
  - 정체: 마지막 개선 회차, 실제 평가 횟수(continue 제외)
출력: runs.csv (지도×seed×체크포인트), curve.csv, summary.txt, run.log
실행: PYTHONPATH=<src/paving_flatten>:<20261213_sim_study>:<20261213_method_cmp> python3 step0_ceiling.py [지도수]
"""
import csv
import json
import os
import random
import statistics as st
import sys
import time
from datetime import datetime
from multiprocessing import Pool

import robust as R
from paving_flatten.plan_sweep import ROBUST_ENS, WALL_X, simulate
from paving_flatten.scraper_pick import probe_xs
import study
from paving_flatten.plan_sweep import build_sweeps, grid, load_cap, robust_score
from paving_flatten.scraper_pick import PARAMS
from paving_flatten.surface_report import trap_mean

HERE = os.path.dirname(os.path.abspath(__file__))
MC = '/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/20261213_method_cmp'
C = dict(PARAMS)
S = 8
ITERS = 3000
CK = [100, 250, 500, 750, 1000, 1500, 2000, 3000]
XS30 = probe_xs(PARAMS)
FLOOR = 6.2


def seeds_of(xs, zs, c):
    g0 = grid(xs, zs)
    Tw = sum(g0) / len(g0)
    seeds = {}
    for name, planner, T in (("greedy", "greedy", None), ("ot_점T", "ot", None), ("ot_벽T", "ot", Tw)):
        T_ = trap_mean(xs, zs) if T is None else T
        sw_, _ = build_sweeps(xs, zs, T_, dict(c, flat_planner=planner))
        seeds[name] = [dict(x0=s["x0"], x1=s["x1"], z=s["z"], cut=s["cut"], cap=s["cap"]) for s in sw_]
    return g0, Tw, seeds


def search(g0, Tw, seeds, c, seed, iters):
    """plan_robust 와 같은 루프 + 기록."""
    xn, xf = c["flat_end_x"], c["flat_far_x"]
    z_lo, z_hi = c["floor_z"] + c["floor_margin"], c["start_z"] - 1.0
    drag = c["flat_drag_mm"]
    pos = [float(x) for x in range(360, 659, 10)] + [float(xf)]
    max_n = int(c.get("flat_robust_max", 10))

    def sweep(x0, x1, cut):
        z = min(max(round(cut + drag, 3), z_lo), z_hi)
        return dict(x0=float(x0), x1=float(x1), z=z, cut=round(z - drag, 3), cap=load_cap(z - drag, c))

    sj = {k: robust_score(g0, v, Tw, c) for k, v in seeds.items()}
    start = min(sj, key=sj.get)
    cur, cj = [dict(s) for s in seeds[start]], sj[start]
    rnd = random.Random(seed)
    n_ok, n_eval, last = 0, 0, 0
    ok_by_op = {"move": 0, "height": 0, "drop": 0, "add": 0}
    ev_by_op = dict.fromkeys(ok_by_op, 0)
    ck = {}
    for it in range(1, iters + 1):
        sw = [dict(s) for s in cur]
        op = rnd.random()
        evaluated = False
        if op < 0.5 and sw:
            name = "move"
            s = rnd.choice(sw)
            key = rnd.choice(("x0", "x1"))
            s[key] = float(min(max(s[key] + rnd.choice((-20, -10, -5, 5, 10, 20)), xn), xf))
            if abs(s["x1"] - s["x0"]) >= 20:
                evaluated = True
        elif op < 0.65 and sw:
            name = "height"
            s = rnd.choice(sw)
            s.update(sweep(s["x0"], s["x1"], Tw if s["cut"] > Tw + 0.5 else Tw + 1.0))
            evaluated = True
        elif op < 0.8 and sw:
            name = "drop"
            sw.pop(rnd.randrange(len(sw)))
            evaluated = True
        elif len(sw) < max_n:
            name = "add"
            a, b = rnd.sample(pos, 2)
            if abs(a - b) >= 20:
                sw.insert(rnd.randrange(len(sw) + 1), sweep(a, b, Tw + rnd.choice((0.0, 1.0))))
                evaluated = True
        if evaluated:
            n_eval += 1
            ev_by_op[name] += 1
            j = robust_score(g0, sw, Tw, c)
            if j < cj:
                cur, cj = sw, j
                n_ok += 1
                ok_by_op[name] += 1
                last = it
        if it in CK:
            ck[it] = dict(J=cj, plan=[dict(s) for s in cur], n_eval=n_eval, n_ok=n_ok, last=last)
    return dict(start=start, ck=ck, ok_by_op=ok_by_op, ev_by_op=ev_by_op)


def measure30(g):
    return [max(FLOOR + 1.0, g[int(x) - WALL_X[0]]) for x in XS30]


def evalp(g0, sw):
    Tw = st.mean(g0)
    res = [R.run_model(g0, [dict(s) for s in sw], Tw, d, e) for d, e in ROBUST_ENS]
    ms = [m for m, _ in res]
    return dict(rob=st.mean(m['sd_grid'] for m in ms), worst=max(m['sd_grid'] for m in ms),
                lost=st.mean(m['lost'] for m in ms), n=len(sw),
                dmean=st.mean(st.mean(g[10:296]) for _, g in res) - st.mean(g0[10:296]))


def one(args):
    name, g_true = args
    t = time.time()
    zs = measure30(g_true)
    g0, Tw, seeds = seeds_of(XS30, zs, C)
    rows = []
    sw_ot, _ = build_sweeps(XS30, zs, trap_mean(XS30, zs), dict(C, flat_planner='ot'))
    rows.append(dict(map=name, seed=-1, it=0, J=robust_score(g0, sw_ot, Tw, C), n_eval=0, n_ok=0, last=0, start='pkg_ot',
                     **evalp(g_true, sw_ot), **{f"ok_{o}": 0 for o in ('move', 'height', 'drop', 'add')},
                     **{f"ev_{o}": 0 for o in ('move', 'height', 'drop', 'add')}))
    for sd in range(S):
        r = search(g0, Tw, seeds, C, sd, ITERS)
        for k, v in r['ck'].items():
            ev = evalp(g_true, v['plan'])
            rows.append(dict(map=name, seed=sd, it=k, J=v['J'], n_eval=v['n_eval'], n_ok=v['n_ok'], last=v['last'],
                             start=r['start'], **ev,
                             **{f"ok_{o}": r['ok_by_op'][o] for o in r['ok_by_op']},
                             **{f"ev_{o}": r['ev_by_op'][o] for o in r['ev_by_op']}))
    return rows, time.time() - t


def summarize(rows):
    maps = sorted({r['map'] for r in rows})
    ot = [r for r in rows if r['seed'] < 0]
    rows = [r for r in rows if r['seed'] >= 0]
    idx = {(r['map'], r['seed'], r['it']): r for r in rows}
    L, curve = [], []
    for k in CK:
        for nseed in (1, 4, 8):
            pick = [min((idx[(m, s, k)] for s in range(nseed)), key=lambda r: r['J']) for m in maps]
            curve.append(dict(it=k, seeds=nseed, evals_total=k * nseed, J=st.mean(p['J'] for p in pick),
                              rob=st.mean(p['rob'] for p in pick), worst=st.mean(p['worst'] for p in pick),
                              lost=st.mean(p['lost'] for p in pick), n=st.mean(p['n'] for p in pick), dmean=st.mean(p['dmean'] for p in pick)))
    L.append(f"지도 {len(maps)}개, seed {S}개 × {ITERS}회. J = 30점 지도에서 탐색 점수, rob/worst = 참 지도 12가지 가정 σ칸 평균/최악 (mm).\n")
    L.append(f"- pkg_ot 비교: J {st.mean(r['J'] for r in ot):.3f}, rob {st.mean(r['rob'] for r in ot):.3f}, worst {st.mean(r['worst'] for r in ot):.3f}, "
             f"잃음 {st.mean(r['lost'] for r in ot):.1f}, 쓸기 {st.mean(r['n'] for r in ot):.1f}, dmean {st.mean(r['dmean'] for r in ot):+.3f}\n")
    L.append("| 회차 | seed 수 | 총 시도 | J | rob | worst | 잃음 | 쓸기 수 | 평균 높이 변화 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for c in curve:
        L.append(f"| {c['it']} | {c['seeds']} | {c['evals_total']} | {c['J']:.3f} | {c['rob']:.3f} | {c['worst']:.3f} | {c['lost']:.1f} | {c['n']:.1f} | {c['dmean']:+.3f} |")
    s0 = [idx[(m, 0, 1500)] for m in maps]
    L.append("")
    L.append(f"- seed0 @1500 (지금 패키지): 마지막 개선 회차 중앙값 {st.median(r['last'] for r in s0):.0f}, "
             f"실제 평가 {st.mean(r['n_eval'] for r in s0):.0f}/1500, 받아들임 {st.mean(r['n_ok'] for r in s0):.0f}")
    s10 = [idx[(m, 0, ITERS)] for m in maps]
    L.append(f"- seed0 @{ITERS}: 마지막 개선 회차 중앙값 {st.median(r['last'] for r in s10):.0f}, 최대 {max(r['last'] for r in s10)}")
    for o in ("move", "height", "drop", "add"):
        ev = sum(r[f'ev_{o}'] for r in s10)
        ok = sum(r[f'ok_{o}'] for r in s10)
        L.append(f"  - 연산 {o}: 평가 {ev}, 받아들임 {ok} ({100 * ok / max(ev, 1):.2f}%)")
    base = {m: idx[(m, 0, 1500)]['rob'] for m in maps}
    best = {m: min((idx[(m, s, ITERS)] for s in range(S)), key=lambda r: r['J'])['rob'] for m in maps}
    d = [base[m] - best[m] for m in maps]
    L.append(f"- 상한(best-of-{S} @{ITERS}) vs 지금: rob 차 평균 {st.mean(d):.3f}, 최소 {min(d):.3f}, 최대 {max(d):.3f}, 나빠진 지도 {sum(v < 0 for v in d)}개")
    return L, curve


def main():
    nmap = int(sys.argv[1]) if len(sys.argv) > 1 else None
    t0 = time.time()
    log = open(os.path.join(HERE, 'run_0b.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} step0b start, seeds {S}, iters {ITERS}, CK {CK}, "
              f"drag {C['flat_drag_mm']}, robust_seed(pkg) {C['flat_robust_seed']}, nmap {nmap}\n")
    log.flush()
    try:
        maps = study.maps()
        jobs = list(maps.items())
        jobs += list(json.load(open(os.path.join(MC, 'scen100_maps.json'), encoding='utf-8')).items())
        if nmap:
            jobs = jobs[:nmap]
        rows = []
        with Pool(14) as p:
            for i, (r, dt) in enumerate(p.imap_unordered(one, jobs), 1):
                rows += r
                log.write(f"  map {r[0]['map']} done {dt:.0f}s ({i}/{len(jobs)})\n")
                log.flush()
        out = 'runs0b_test.csv' if nmap else 'runs0b.csv'
        with open(os.path.join(HERE, out), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
        L, curve = summarize(rows)
        with open(os.path.join(HERE, 'curve0b_test.csv' if nmap else 'curve0b.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(curve[0]))
            w.writeheader()
            w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in curve)
        txt = f"# 0b단계 오프셋 0 기준선 ({datetime.now().isoformat(timespec='seconds')})\n\n" + '\n'.join(L) + '\n'
        open(os.path.join(HERE, 'summary0b_test.txt' if nmap else 'summary0b.txt'), 'w', encoding='utf-8').write(txt)
        print(txt)
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} step0b end {time.time() - t0:.0f}s\n")
        log.close()


if __name__ == '__main__':
    main()
