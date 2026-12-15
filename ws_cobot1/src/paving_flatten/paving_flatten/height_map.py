"""롤러 줄 로그 + 스크래퍼 점 로그 → 높이 지도 JSON 과 그림 (2026-12-15, 실기 롤러 굴리기 로그로는 미검증).

입력: roller_map mode:=roll 로그 폴더(들), surface_probe 로그 폴더(들, 양 끝점 + 롤러 구간 안 겹침점).
출력: logs/flatten/<시각>_s05_map/ height_map.json, height_map.png, run.json, events.log, summary.json
  lanes  {y: [[x, 바퀴 바닥 z]]}  되돌리기 전 궤적. y 는 인도 가운데(y_center) 기준
  points [[x, 스크래퍼 z]]        높이 맞춤 전. lanes·points 그대로 roller_plan.roller_to_xz 에 넣는다 (load_map)
  surface {y: [[x, 윗면 z]]}      바퀴 모양을 되돌린 줄별 윗면 (보기용, 다시 되돌리지 않는다)
  xs, zs, T                       합친 x 곡선과 사다리꼴 평균 (롤러 높이 기준)
겹침점: 롤러 구간 안에 있는 스크래퍼 점 전부 (빈 곳 제외, 주변이 평평한 점만: roller_plan.flat_near).

ros2 run paving_flatten height_map --roll <폴더> [<폴더>...] --surf <폴더> [<폴더>...]
"""
import argparse
import json
import os
import sys

from paving_flatten.params import PARAMS
from paving_flatten.roller_plan import roller_surface, roller_to_xz
from paving_flatten.surface_report import LOG_ROOT, WALLS, analyze, trap_mean

MAX_GAP = 5.0    # 1 mm 곡선에서 직선으로 메우는 빈 구간 한계 mm. 넘으면 지도를 만들지 않는다
WHEEL_W = 24.0   # 롤러 V6 폭 (그림용)


def fill_1mm(curve, max_gap=MAX_GAP):
    """[(x, z)] → 1 mm 간격 곡선. 빈 칸은 양옆 직선. 빈 구간이 max_gap 을 넘으면 ValueError."""
    c = sorted((int(round(x)), float(z)) for x, z in curve)
    out = c[:1]
    for (x1, z1), (x2, z2) in zip(c, c[1:]):
        if x2 - x1 > max_gap:
            raise ValueError(f'x {x1}~{x2} 사이 {x2 - x1} mm 기록 없음 (한계 {max_gap:g})')
        out += [(x, z1 + (z2 - z1) * (x - x1) / (x2 - x1)) for x in range(x1 + 1, x2 + 1)]
    return [(float(x), round(z, 3)) for x, z in out]


def load_lanes(dirs, y_center, x_max=float('inf')):
    """roller_map summary.json 들 → {y: 1 mm 곡선}. 끝까지 굴린 줄만, 같은 줄을 여러 번 굴렸으면 마지막 것(지금 윗면).
    x_max 보다 먼 쪽은 버린다 (출발 대기가 없던 7548522 이전 로그는 x 545~570 이 내려가는 중)."""
    lanes = {}
    for d in dirs:
        with open(os.path.join(d, 'summary.json'), encoding='utf-8') as f:
            s = json.load(f)
        for r in s.get('rows', []):
            if s.get('mode') == 'roll' and r.get('stop') == 'done' and r.get('profile'):
                y = round(r['y'] - y_center, 1)
                try:
                    lanes[y] = fill_1mm([(p['x'], p['z']) for p in r['profile'] if p['x'] <= x_max])
                except ValueError as e:
                    raise ValueError(f'{os.path.basename(d)} 줄 y {y:+g}: {e}') from e
    if not lanes:
        raise ValueError('끝까지 굴린 롤러 줄이 없음 (mode:=roll, stop done)')
    return dict(sorted(lanes.items()))


def build(lanes, points, empty=()):
    """lanes {y: [(x, z)]}, points [(x, z)], empty 빈 곳으로 판정된 점의 x. 반환 지도 dict."""
    lo = max(c[0][0] for c in lanes.values())
    hi = min(c[-1][0] for c in lanes.values())
    if lo >= hi:
        raise ValueError('롤러 줄들의 x 구간이 겹치지 않음')
    points = sorted((x, z) for x, z in points if not (lo <= x <= hi and x in empty))   # 빈 곳 z 는 상한이라 맞춤에 못 씀
    xs, zs, info = roller_to_xz(lanes, points, overlap=tuple(x for x, _ in points if lo <= x <= hi))
    warn = []
    if not info['n_overlap']:
        warn.append('쓸 수 있는 겹침점 없음 → 롤러·스크래퍼 높이 차이를 맞추지 못함')
    for side, ok in (('가까운 쪽', xs[0] < lo), ('먼 쪽', xs[-1] > hi)):
        if not ok:
            warn.append(f'{side} 끝점 없음')
    return dict(lanes=lanes, points=points, surface={y: [(x, round(z, 3)) for x, z in roller_surface(c)] for y, c in lanes.items()},
                xs=xs, zs=[round(z, 3) for z in zs], T=round(trap_mean(xs, zs), 3), info=info, warnings=warn)


def load_map(path):
    """height_map.json → (lanes, points). roller_to_xz 입력 형식."""
    with open(path, encoding='utf-8') as f:
        m = json.load(f)
    return {float(y): [tuple(p) for p in c] for y, c in m['lanes'].items()}, [tuple(p) for p in m['points']]


def plot(m, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
    plt.rcParams.update({'axes.unicode_minus': False, 'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 10})
    fig, (a, b) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, layout='constrained')
    ys = list(m['surface'])
    allz = [z for c in m['surface'].values() for _, z in c]
    w = min([WHEEL_W] + [q - p for p, q in zip(ys, ys[1:])])   # 줄 간격이 바퀴보다 좁으면 겹치지 않게
    for y, c in m['surface'].items():
        im = a.imshow([[z for _, z in c]], extent=(c[0][0] - .5, c[-1][0] + .5, y - w / 2, y + w / 2), origin='lower',
                      aspect='auto', cmap='viridis', vmin=min(allz), vmax=max(allz), interpolation='nearest')
    fig.colorbar(im, ax=a, label='윗면 z (mm)')
    a.set_ylim(-40, 40)
    a.set_ylabel('y (mm, 인도 가운데 0)')
    a.set_title('줄별 윗면 (흰 곳은 재지 않음)', fontsize=10)
    for y, c in m['surface'].items():
        b.plot(*zip(*c), color='#aaa', lw=0.8, label='줄별 윗면' if y == ys[0] else None)
    b.plot(m['xs'], m['zs'], color='#333', lw=1.6, label='합친 곡선')
    if m['points']:
        off = m['info']['offset']
        b.plot([x for x, _ in m['points']], [z - off for _, z in m['points']], 'o', ms=5, color='#f47230',
               label=f'스크래퍼 점 ({-off:+.2f} mm 맞춤)')
    b.axhline(m['T'], color='#555', lw=1, ls='--', label=f"평균 T {m['T']:.2f}")
    for v in WALLS:
        b.axvline(v, color='#888', lw=1.5)
    b.set_xlim(WALLS[1] + 8, WALLS[0] - 8)
    b.set_xlabel('x (mm): 왼쪽이 먼 쪽 벽, 오른쪽이 가까운 쪽 벽')
    b.set_ylabel('윗면 z (mm)')
    b.grid(alpha=0.3)
    b.legend(fontsize=8, frameon=False, ncol=4)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(args=None):
    from paving_flatten.run_log import RunLog
    ap = argparse.ArgumentParser(description='롤러·스크래퍼 로그 → 높이 지도')
    ap.add_argument('--roll', nargs='+', required=True, help='roller_map mode:=roll 로그 폴더')
    ap.add_argument('--surf', nargs='*', default=[], help='surface_probe 로그 폴더')
    ap.add_argument('--y-center', type=float, default=PARAMS['start_y'], help='인도 가운데 y (BASE)')
    ap.add_argument('--x-max', type=float, default=float('inf'), help='이 x 보다 먼 쪽 롤러 기록은 버림 (7548522 이전 로그는 545)')
    ap.add_argument('--log-root', default=LOG_ROOT)
    o = ap.parse_args(args)
    log = RunLog(os.path.expanduser(o.log_root), 's05', 'map', 'EXP-F06-ROLL-4', ' '.join(sys.argv), vars(o))
    try:
        lanes = load_lanes(o.roll, o.y_center, o.x_max)
        rows = [r for d in o.surf for r in analyze(d)['rows']]
        m = build(lanes, [(r['x'], r['z']) for r in rows], {r['x'] for r in rows if r['empty']})
        with open(os.path.join(log.dir, 'height_map.json'), 'w', encoding='utf-8') as f:
            json.dump(m, f, ensure_ascii=False)
        plot(m, os.path.join(log.dir, 'height_map.png'))
    except Exception as e:  # noqa: BLE001  실패도 로그에 남긴다
        log.event('ERROR', str(e))
        log.finish(f'error: {e}')
        print(f'[map] 오류: {e}  로그: {log.dir}')
        return 1
    for w in m['warnings']:
        log.event('WARN', w)
        print(f'[map] 주의: {w}')
    log.finish('ok', dict(T=m['T'], lanes=list(lanes), x_range=[m['xs'][0], m['xs'][-1]], **m['info'], warnings=m['warnings']))
    print(f"[map] 줄 {list(lanes)} · x {m['xs'][0]:.0f}~{m['xs'][-1]:.0f} · 평균 T {m['T']:.2f} · "
          f"스크래퍼 − 롤러 {m['info']['offset']:+.2f} mm (겹침점 {m['info']['n_overlap']})\n[map] 결과: {log.dir}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
