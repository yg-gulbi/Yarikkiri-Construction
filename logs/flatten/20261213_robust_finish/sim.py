"""robust 계획 뒤 기본쓸기(마무리 왕복)를 붙이면 좋아지나 — 2026-12-13, 사용자 승인("어") 항목 4.

지도: 112개 (연구 12 + 시나리오 100, validate.py 와 같음). 계획 입력 = 27점 측정 (잡음 0, 0.3 mm).
변형 (계획 쓸기는 모두 같은 robust 결과):
  robust      : robust 만 (지금 기본)
  +마무리1    : robust 뒤 finish_sweeps 1번 (Tw + flat_finish_dz)
  +마무리왕복 : robust 뒤 finish_sweeps 2번 (Tw + 2, 돌아오는 쓸기 Tw + 3) = ot 의 기본쓸기와 같은 설정
  마무리 방향 = 계획 뒤 예상(이상 모델) 에서 많이 남은 쪽 → 적은 쪽 (finish_sweeps 와 같음).
평가: 참 1 mm 지도에서 12가지 가정(δ 1~2.5 × η 1·0.5·0.2) 평균 σ칸·최악·잃음, J = σ + 0.005·잃음 + 0.0005·시간 (robust_score 와 같음).
출력: runs.csv, summary.txt, run.log
실행: PYTHONPATH=../20261213_sim_study:../20261213_method_cmp:$PYTHONPATH python3 sim.py
"""
import csv
import json
import os
import random
import statistics as st
import time
from datetime import datetime
from multiprocessing import Pool

import robust as R
import study
from paving_flatten.params import PARAMS
from paving_flatten.plan_sweep import build_sweeps, finish_sweeps
from paving_flatten.surface_report import trap_mean
from paving_flatten.sweep_model import WALL_X, grid, simulate

HERE = os.path.dirname(os.path.abspath(__file__))
MC = os.path.join(os.path.dirname(HERE), '20261213_method_cmp')
C = dict(PARAMS, flat_planner='robust')


def evalp(g0, sw):
    Tw = st.mean(g0)
    ms = [R.run_model(g0, [dict(s) for s in sw], Tw, d, e)[0] for d, e in R.ENS]
    t = sum(abs(s['x1'] - s['x0']) for s in sw) / 10.0 + 20.0 * len(sw)
    rob, lost = st.mean(m['sd_grid'] for m in ms), st.mean(m['lost'] for m in ms)
    return dict(rob=rob, worst=max(m['sd_grid'] for m in ms), lost=lost, n=len(sw), time_s=t, J=rob + 0.005 * lost + 0.0005 * t)


def one(args):
    name, g0 = args
    out = []
    for sn in (0.0, 0.3):
        zs = study.measure(g0, sn, random.Random(7))
        xs = study.XS
        sw, info = build_sweeps(xs, zs, trap_mean(xs, zs), C)
        Tw = info['T_plan']
        g = grid(xs, zs)
        simulate(g, sw, Tw)   # 계획 뒤 예상 (이상 모델) → 마무리 첫 방향
        e_left = [round(g[int(round(x)) - WALL_X[0]] - Tw, 2) for x in sorted(xs)]
        for v, n in (('robust', 0), ('+마무리1', 1), ('+마무리왕복', 2)):
            fin = finish_sweeps(xs, e_left, Tw, dict(C, flat_finish_n=n))[0] if n else []
            out.append(dict(map=name, noise=sn, variant=v, **evalp(g0, sw + fin)))
    return out


def main():
    t0 = time.time()
    log = open(os.path.join(HERE, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} start, iters {C['flat_robust_iters']} seed {C['flat_robust_seed']} drag {C['flat_drag_mm']} "
              f"finish_dz {C['flat_finish_dz']} finish_up {C['flat_finish_up']} margin {C['flat_end_margin']}\n")
    log.flush()
    try:
        jobs = list(study.maps().items()) + list(json.load(open(os.path.join(MC, 'scen100_maps.json'), encoding='utf-8')).items())
        rows = []
        with Pool(14) as p:
            for r in p.imap_unordered(one, jobs):
                rows += r
        with open(os.path.join(HERE, 'runs.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
        L = [f"# robust + 기본쓸기 시뮬레이션 ({datetime.now().isoformat(timespec='seconds')})", '',
             f'지도 {len(jobs)}개, 계획 입력 27점, 평가 = 참 지도 12가지 가정 평균. σ칸 mm, 잃음 mm², 시간 s (추정).', '',
             '| 잡음 | 변형 | 강건 σ | 최악 σ | 잃음 | 쓸기 수 | 시간 | J | robust 보다 좋은 지도 (σ / J) |', '|---|---|---|---|---|---|---|---|---|']
        for sn in (0.0, 0.3):
            base = {x['map']: x for x in rows if x['noise'] == sn and x['variant'] == 'robust'}
            for v in ('robust', '+마무리1', '+마무리왕복'):
                r = [x for x in rows if x['noise'] == sn and x['variant'] == v]
                bs = sum(x['rob'] < base[x['map']]['rob'] - 1e-9 for x in r)
                bj = sum(x['J'] < base[x['map']]['J'] - 1e-9 for x in r)
                L.append(f"| {sn} | {v} | {st.mean(x['rob'] for x in r):.3f} | {st.mean(x['worst'] for x in r):.2f} | {st.mean(x['lost'] for x in r):.1f} | "
                         f"{st.mean(x['n'] for x in r):.1f} | {st.mean(x['time_s'] for x in r):.0f} | {st.mean(x['J'] for x in r):.3f} | "
                         + ('-' if v == 'robust' else f'{bs} / {bj} (/{len(r)})') + ' |')
        L.append('')
        for sn in (0.0, 0.3):
            base = {x['map']: x for x in rows if x['noise'] == sn and x['variant'] == 'robust'}
            for v in ('+마무리1', '+마무리왕복'):
                d = [x['rob'] - base[x['map']]['rob'] for x in rows if x['noise'] == sn and x['variant'] == v]
                L.append(f"- 잡음 {sn} {v}: σ 차이(변형 − robust) 평균 {st.mean(d):+.3f}, 중앙 {st.median(d):+.3f}, 최소 {min(d):+.3f}, 최대 {max(d):+.3f}")
        open(os.path.join(HERE, 'summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
        print('\n'.join(L))
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} end {time.time() - t0:.0f}s\n")
        log.close()


if __name__ == '__main__':
    main()
