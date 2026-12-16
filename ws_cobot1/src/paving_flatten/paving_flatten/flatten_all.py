"""평탄화 전체: 롤러 3줄 → 스크래퍼 끝점 → 계획 → 90°·길이 쓸기 → 같은 끝점 다시 재기 → 롤러로 다시 재서 전후 비교 (2026-12-16).

  ros2 run paving_flatten flatten_all              Enter 없이 끝까지 자동 진행 (중단은 Ctrl+C)
  ros2 run paving_flatten flatten_all --step       쓸기마다 Enter
  ros2 run paving_flatten flatten_all --roll <폴더> [--surf <폴더>]   이미 잰 값 사용 (그 뒤 모래를 건드리지 않았어야 함)
로봇은 scraper_pick 이 움직인다 (공구마다 집기 → 작업 → 반납). 앞 단계가 정상으로 끝났을 때만 다음 단계로 간다.
한 번 계획해서 끝까지 쓴다 (중간 재측정 없음). 로그: logs/flatten/<시각>_s06_all/ (run.json, summary.json, compare.png)
"""
import argparse
import json
import os
import subprocess
import sys
import time

from paving_flatten.blade import Y_CENTER
from paving_flatten.params import PARAMS
from paving_flatten.run_log import RunLog

# 누를 힘 1.5 → 2.0 N(내리막에서 뜸), 속도 5 → 2.5 mm/s(오르막에서 모래를 덜 밂) (사용자 2026-12-16, 실기 미확인)
ROLL_ARGS = ('-p mode:=roll -p lanes:=[0.0,22.0,-22.0] -p x_end:=395.0 -p repeat:=1 -p vel:=2.5 -p press_n:=2.0 '
             '-p floor_z:=6.2 -p sink_mm:=8.0 -p lift_mm:=8.0')
N_LANES = 3


class StepError(RuntimeError):
    pass


def load(d, f):
    try:
        with open(os.path.join(d, f), encoding='utf-8') as h:
            return json.load(h)
    except (OSError, ValueError) as e:
        raise StepError(f'{d}/{f} 읽기 실패: {e}') from e


def newest(root, suffix, t0):
    ds = sorted(d for d in os.listdir(root) if d.endswith(suffix) and d[:15] >= t0)
    if not ds:
        raise StepError(f'로그 폴더 없음 (*{suffix})')
    return os.path.join(root, ds[-1])


def check_roll(d):
    rows = load(d, 'summary.json').get('rows') or []
    bad = [f"줄 {r.get('lane')} {r.get('stop')}" for r in rows if r.get('stop') != 'done']
    if bad or len(rows) != N_LANES:
        raise StepError(f'{os.path.basename(d)}: 롤러 {len(rows)}/{N_LANES}줄, 실패 {bad}')
    return d


def scraper_pick(root, args):
    """scraper_pick 실행 → 그 로그 폴더. 종료 코드는 실패해도 0 일 수 있어 run.json 으로 판정."""
    t0 = time.strftime('%Y%m%d_%H%M%S')
    cmd = ['ros2', 'run', 'paving_flatten', 'scraper_pick', '--ros-args', '-p', f'log_root:={root}']
    for k, v in args.items():
        cmd += ['-p', f'{k}:={v}']
    proc = subprocess.Popen(cmd)
    while True:
        try:
            proc.wait()
            break
        except KeyboardInterrupt:   # Ctrl+C 는 하위 노드도 받아 로봇을 멈추고 공구를 반납한다 → 끝날 때까지 기다림
            print('[all] 중단 → 공구 반납이 끝날 때까지 기다림')
    d = newest(root, '_scr_flatten', t0)
    r = load(d, 'run.json').get('result')
    if r != 'ok':
        raise StepError(f'{os.path.basename(d)} 결과 {r}')
    return d, t0


def roll(root, y):
    _, t0 = scraper_pick(root, dict(tool='roller', action='roll', roller_start_x=570.0, start_y=y, start_z=40.0, roll_args=ROLL_ARGS))
    return check_roll(newest(root, '_s05_roll', t0))


def compare_map(before, after, path=None, c=PARAMS):
    """롤러 + 스크래퍼 끝점을 합친 지도로 전체(x 365~650 × 인도 폭) 전후 비교. before/after = (롤러 폴더, 스크래퍼 점 폴더).
    sd 는 계획의 예상 σ(predict)와 같은 계산 → 예상과 바로 비교. ends 는 롤러 밖 끝점 {x: [전, 후]}."""
    from paving_flatten import plan_roller as pr
    m = {}
    for k, (r, s) in (('before', before), ('after', after)):
        lanes, pts = pr.load(r, s, c)
        H, surf, ends, warn = pr.make_map(lanes, pts, float(c['roller_sleeve_mm']))
        m[k] = dict(sd=round(float(pr.P.flat2d(H[None])[0]), 2), surf=surf, ends=dict(ends), warn=warn)
    out = {k: dict(sd=v['sd'], warnings=v['warn']) for k, v in m.items()}
    a, b = m['before']['ends'], m['after']['ends']
    out['ends'] = {f'{x:g}': [round(a[x], 2) if x in a else None, round(b[x], 2) if x in b else None] for x in sorted({*a, *b})}
    if path:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True, sharey=True, layout='constrained')
        for q, k in zip(ax, ('before', 'after')):
            for y, v in m[k]['surf'].items():
                q.plot(*zip(*v), label=f'roller y {y:+.0f}')
            q.plot(*zip(*sorted(m[k]['ends'].items())), 'ko', label='scraper')
            q.set(title=f"{k}: sd {m[k]['sd']} mm (x 365-650)", ylabel='sand top z (mm)')
            q.legend(ncol=4)
            q.grid(alpha=.3)
        ax[1].set_xlabel('x (mm), right = far from robot')
        fig.savefig(path, dpi=120)
        plt.close(fig)
    return out


def compare(before, after, path=None):
    """롤러 구간 전후: 줄마다 σ·평균, 전체 σ, 같은 x 의 좌우 차(평균)."""
    from paving_flatten.height_map import load_lanes
    out, curves = {}, {}
    for k, d in (('before', before), ('after', after)):
        ln = curves[k] = load_lanes([d], Y_CENTER)
        lo, hi = max(c[0][0] for c in ln.values()), min(c[-1][0] for c in ln.values())
        q = {y: dict(c) for y, c in ln.items()}
        xs = [x for x in next(iter(q.values())) if lo <= x <= hi]
        allz = [q[y][x] for y in q for x in xs]
        sd = lambda v: (sum((a - sum(v) / len(v)) ** 2 for a in v) / len(v)) ** 0.5  # noqa: E731
        out[k] = dict(sd=round(sd(allz), 2), mean=round(sum(allz) / len(allz), 2), span=round(max(allz) - min(allz), 2),
                      side=round(sum(max(q[y][x] for y in q) - min(q[y][x] for y in q) for x in xs) / len(xs), 2))
    if path:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 1, figsize=(9, 6), sharex=True, sharey=True, layout='constrained')
        for a, k in zip(ax, ('before', 'after')):
            for y, c in curves[k].items():
                a.plot(*zip(*c), label=f'y {y:+.0f}')
            a.set_title(f"{k}: sd {out[k]['sd']} mm, mean {out[k]['mean']} mm")
            a.set_ylabel('roller z (mm)')
            a.legend(ncol=3)
            a.grid(alpha=.3)
        ax[1].set_xlabel('x (mm), right = far from robot')
        fig.savefig(path, dpi=120)
        plt.close(fig)
    return out


def main(args=None):
    ap = argparse.ArgumentParser(description='롤러·스크래퍼 통합 평탄화')
    ap.add_argument('--roll', default='', help='이미 잰 롤러 로그 폴더 (s05_roll)')
    ap.add_argument('--surf', default='', help='이미 잰 스크래퍼 점 로그 폴더 (s04_surf, --roll 과 함께)')
    ap.add_argument('--step', action='store_true', help='쓸기마다 Enter')
    ap.add_argument('--no-after', action='store_true', help='쓸기 뒤 다시 재지 않음 (스크래퍼 끝점·롤러 모두)')
    ap.add_argument('--start-y', type=float, default=-118.5)
    ap.add_argument('--log-root', default=PARAMS['log_root'])
    o = ap.parse_args(args)
    if o.surf and not o.roll:
        ap.error('--surf 는 --roll 과 함께')
    root = os.path.expanduser(o.log_root)
    os.makedirs(root, exist_ok=True)
    log = RunLog(root, 's06', 'all', 'EXP-F06-ALL', ' '.join(sys.argv), vars(o))
    out, result = {}, 'error'

    def say(m):
        log.event('INFO', m)
        print(f'[all] {m}')

    try:
        say('1/3 롤러 3줄' + (f' 생략 (기존 {o.roll})' if o.roll else ''))
        out['roll'] = check_roll(os.path.abspath(os.path.expanduser(o.roll))) if o.roll else roll(root, o.start_y)
        say('2/3 스크래퍼: 끝점 측정 → 계획 → 쓸기 → 끝점 다시 재기 (자동)')
        a = dict(tool='scraper', action='flatten', start_y=o.start_y, flat_roll_dir=out['roll'], flat_pause=str(o.step).lower(),
                 flat_after=str(not o.no_after).lower())
        if o.surf:
            a['flat_surf_dir'] = os.path.abspath(os.path.expanduser(o.surf))
        d, _ = scraper_pick(root, a)
        out['scraper'] = d
        f = load(d, 'run.json').get('flatten') or {}
        out['plan'], out['drag'] = f.get('plan'), f.get('drag_dir')
        if f.get('drag_rc') != 0:
            raise StepError('쓸기를 하지 않았거나 중간에 멈춤 (거부·측정 실패·힘 한계). 다음 실행은 처음부터 다시 잴 것')
        if not o.no_after:
            if f.get('after_rc') != 0:
                raise StepError('쓸기는 끝났지만 스크래퍼로 끝점 다시 재기 실패')
            say('3/3 롤러로 다시 재기')
            out['roll_after'] = roll(root, o.start_y)
            c = out['compare'] = compare(out['roll'], out['roll_after'], os.path.join(log.dir, 'compare.png'))
            say(f"롤러 구간 σ {c['before']['sd']} → {c['after']['sd']} mm, 높이 폭 {c['before']['span']} → {c['after']['span']}, "
                f"좌우 차 {c['before']['side']} → {c['after']['side']}, 평균 {c['before']['mean']} → {c['after']['mean']}")
            c = out['compare_map'] = compare_map((out['roll'], f['surf_dir']), (out['roll_after'], f['surf_after_dir']),
                                                 os.path.join(log.dir, 'compare_map.png'))
            pred = ((f.get('plan') or {}).get('predict') or {}).get('sd')
            say(f"전체(끝 포함) σ {c['before']['sd']} → {c['after']['sd']} mm (예상 {pred})")
            for x, (z0, z1) in c['ends'].items():
                say(f'  스크래퍼 x {x}: {z0} → {z1} mm')
            for w in c['after']['warnings']:
                say(f'  주의 (다시 잰 지도) {w}')
        result = 'ok'
    except KeyboardInterrupt:
        result = 'user_stop'
    except (StepError, ValueError) as e:
        result = f'error: {e}'
        log.event('ERROR', str(e))
        print(f'[all] 중단: {e}')
    log.finish(result, out)
    print(f'[all] 결과 {result}  로그: {log.dir}')
    return 0 if result == 'ok' else 1


if __name__ == '__main__':
    sys.exit(main())
