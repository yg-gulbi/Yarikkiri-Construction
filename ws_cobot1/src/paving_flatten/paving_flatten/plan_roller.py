"""롤러 줄 + 스크래퍼 끝점 → 쓸기 목록 (90° 폭 방향 → 길이 방향). 로봇 없이 시험 가능 (2026-12-16 통합).

1. 지도: 롤러가 실제로 지나간 구간만 롤러 값(바퀴 모양 되돌림 − 고무 두께), 그 밖은 스크래퍼 점 모두.
   (이전 build_plan_roller 는 롤러 구간을 385~630 으로 고정해 595·615 점을 버림 → 목표가 0.8 mm 낮아져 모래가 넘침, 실기 20261215_215224)
2. 폭 방향: plan_y (옆벽에 붙여 시작, 이득이 있을 때만)
3. 길이 방향: plan_robust 결과에서 출발해 2D 예상 지도로 다시 다듬음. 끝벽으로 미는 쓸기는 벽마다 WALL_PUSH 번까지.
y 는 인도 가운데(blade.Y_CENTER) 기준. 모델은 실측으로 검증되지 않음.
"""
import os
import random

import numpy as np

from paving_flatten import plan_y as P
from paving_flatten.blade import Y_CENTER
from paving_flatten.plan_sweep import build_sweeps
from paving_flatten.roller_plan import roller_surface
from paving_flatten.surface_report import analyze, trap_mean
from paving_flatten.sweep_model import load_cap

WALL_PUSH, WALL_NEAR = 1, 15.0   # 끝벽 15 mm 안까지 미는 쓸기는 벽마다 1번
REFINE_ITERS = 300
OVERLAP_TOL = 1.0                # 겹침점에서 (스크래퍼 − 맞춘 롤러) 허용 차 mm


def make_map(lanes, points, sleeve):
    """lanes {y: [(x, 바퀴 바닥 z)]}, points [(x, z)] → (2D 지도, 줄별 윗면, 끝점, 주의 문구)."""
    surf = {y: [(x, z - sleeve) for x, z in roller_surface(c)] for y, c in lanes.items()}
    lo, hi = max(c[0][0] for c in surf.values()), min(c[-1][0] for c in surf.values())
    surf = {y: [(x, z) for x, z in c if lo <= x <= hi] for y, c in surf.items()}
    ends = [(x, z) for x, z in sorted(points) if not lo <= x <= hi]
    warn = []
    for x, z in points:
        if lo <= x <= hi:   # 스크래퍼는 날 폭에서 가장 높은 곳에 먼저 닿음 → 줄들 중 가장 높은 값과 비교
            d = z - max(v for c in surf.values() for u, v in c if abs(u - x) <= 2)
            if abs(d) > OVERLAP_TOL:
                warn.append(f'겹침점 x {x:.0f}: 스크래퍼 − 롤러 {d:+.2f} mm (허용 ±{OVERLAP_TOL:g}) → 공구 물림·모래 이동 확인')
    for side, ok in (('가까운 쪽', ends and ends[0][0] < lo), ('먼 쪽', ends and ends[-1][0] > hi)):
        if not ok:
            raise ValueError(f'{side} 끝 스크래퍼 점이 없음 (롤러 구간 x {lo:.0f}~{hi:.0f})')
    return P.map_from_lanes(surf, ends), surf, ends, warn


def wall_ok(sw, c):
    far = sum(s['x1'] > s['x0'] and s['x1'] > c['flat_far_x'] - WALL_NEAR for s in sw)
    near = sum(s['x1'] < s['x0'] and s['x1'] < c['flat_end_x'] + WALL_NEAR for s in sw)
    return far <= WALL_PUSH and near <= WALL_PUSH


def refine_x(G0, sw, T, c, iters=REFINE_ITERS, seed=0, max_n=8):
    """길이 방향 쓸기를 2D 예상 지도로 다듬음: 점수 = 면 σ + LOST_W·잃음 + 시간. 끝벽 밀기 횟수 제한."""
    rnd, n_ok = random.Random(seed), 0
    xn, xf = float(c['flat_end_x']), float(c['flat_far_x'])

    def mk(x0, x1, z):
        z = round(min(max(z, T - 0.5, c['floor_z'] + c['floor_margin']), c['start_z'] - 1.0), 3)   # 평균보다 깊게 파지 않음 → 남는 모래가 벽에 안 몰림
        return dict(axis='x', x0=float(x0), x1=float(x1), z=z, cut=z)

    def cost(q):
        G, lost = G0.copy(), np.zeros(len(P.D))
        for s in q:
            lost += P.apply(G, s, T, c)
        t = sum(abs(s['x1'] - s['x0']) / 10.0 + 20.0 for s in q)
        return float(np.mean(P.flat2d(G) + P.LOST_W * lost / 75.0)) + 0.0005 * t

    cur = [mk(s['x0'], s['x1'], s['z']) for s in sw][:max_n]
    while not wall_ok(cur, c):   # 앞쪽의 벽 밀기부터 벽에서 떼어 놓음
        s = next(s for s in cur if (s['x1'] > s['x0'] and s['x1'] > xf - WALL_NEAR) or (s['x1'] < s['x0'] and s['x1'] < xn + WALL_NEAR))
        s['x1'] += -20.0 if s['x1'] > s['x0'] else 20.0
    cur = [s for s in cur if abs(s['x1'] - s['x0']) >= 20]
    cj = cost(cur)
    for _ in range(iters):
        q = [dict(s) for s in cur]
        op = rnd.random()
        if op < 0.5 and q:
            s = rnd.choice(q)
            k = rnd.choice(('x0', 'x1'))
            s[k] = min(max(s[k] + rnd.choice((-40, -20, -10, 10, 20, 40)), xn), xf)
        elif op < 0.7 and q:
            s = rnd.choice(q)
            s.update(mk(s['x0'], s['x1'], s['z'] + rnd.choice((-0.5, 0.5, 1.0))))
        elif op < 0.8 and q:
            q.pop(rnd.randrange(len(q)))
        elif len(q) < max_n:
            a, b = rnd.uniform(xn, xf), rnd.uniform(xn, xf)
            q.insert(rnd.randrange(len(q) + 1), mk(round(a), round(b), T + rnd.choice((0.0, 0.5, 1.0))))
        if any(abs(s['x1'] - s['x0']) < 20 for s in q) or not wall_ok(q, c):
            continue
        j = cost(q)
        if j < cj:
            cur, cj, n_ok = q, j, n_ok + 1
    return cur, dict(J=round(cj, 3), accepted=n_ok, iters=iters)


def plan(lanes, points, c):
    """반환 dict(T, T_plan, sweeps(길이), y_sweeps(폭), info, predict, H, G, warnings). 쓸기마다 label."""
    H, surf, ends, warn = make_map(lanes, points, float(c.get('roller_sleeve_mm', 0.0)))
    G0 = P.ensemble(H)
    b = slice(P.iy(P.band(0.0)[0]), P.iy(P.band(0.0)[-1]) + 1)
    T = float(H[b].mean())
    ys, Gy, yi = P.plan_y(G0, T, c, P.cross)
    xs = [float(x) for x in range(P.WALL_X[0], P.WALL_X[1] + 1)]
    zs = [float(v) for v in Gy[:, b].mean((0, 1))]
    seed, xi = build_sweeps(xs, zs, trap_mean(xs, zs), dict(c, flat_planner='robust'))
    sw, ri = refine_x(Gy, seed, T, c)
    G, lost = G0.copy(), np.zeros(len(P.D))
    for s in ys + sw:
        lost += P.apply(G, s, T, c)
    for k, s in enumerate(ys, 1):
        s['label'] = f"y{k}_x{s['xc']:.0f}_{s['y0']:+.0f}to{s['y1']:+.0f}_z{s['z']:g}"
    for k, s in enumerate(sw, 1):
        s.update(label=f"r{k}_{s['x0']:.0f}to{s['x1']:.0f}_z{s['z']:g}", cap=load_cap(s['z'], c))
    f0, f1 = float(P.flat2d(G0)[0]), P.flat2d(G)
    start_z = max(c['start_z'], round(float(H.max()) + 1.5, 1))   # 쓸기 사이를 옮길 때 가장 높은 더미 위로
    if start_z > c['flat_probe_z']:
        raise ValueError(f"모래 최고 높이 {H.max():.1f} mm 가 너무 높음 (시작 높이 한계 {c['flat_probe_z']:g} − 1.5). 손으로 낮춘 뒤 다시 잴 것")
    pr = dict(sd0=round(f0, 2), sd=round(float(f1.mean()), 2), sd_worst=round(float(f1.max()), 2),
              lost=round(float(lost.mean()) / 1000.0, 1), lost_worst=round(float(lost.max()) / 1000.0, 1))   # cm³
    return dict(T=T, T_plan=T, sweeps=sw, y_sweeps=ys, info=dict(planner='roller2d', ends=ends, y=yi, seed=xi.get('robust'), x=ri),
                predict=pr, start_z=start_z, H=H, G=G.mean(0), warnings=warn)


def load(roll_dir, surf_dir, c):
    """로그 폴더 → (줄 {인도 가운데 기준 y: 곡선}, 점). 빈 곳으로 판정된 점은 analyze 의 하한 값 그대로."""
    from paving_flatten.height_map import load_lanes
    return load_lanes([roll_dir], Y_CENTER), [(r['x'], r['z']) for r in analyze(surf_dir)['rows']]


def drag_args(pl, p, pause=False):
    """계획 → drag_probe 인자. 폭 방향 y 는 시작 y(start_y) 기준으로 바꿔 넘긴다."""
    from paving_flatten.flatten_steps import to_drag_args
    a = to_drag_args(pl['sweeps'], p)
    if pause:
        a = a.replace('pause_between:=false', 'pause_between:=true')
    if pl['y_sweeps']:
        off = Y_CENTER - p['start_y']
        for k, v in (('y_xc', [s['xc'] for s in pl['y_sweeps']]), ('y_from', [s['y0'] + off for s in pl['y_sweeps']]),
                     ('y_to', [s['y1'] + off for s in pl['y_sweeps']]), ('y_z', [s['z'] for s in pl['y_sweeps']])):
            a += f' -p {k}:="[{", ".join(f"{float(u):.2f}" for u in v)}]"'
    return a


def lines(pl):
    """승인 화면."""
    pr = pl['predict']
    L = ['', '[scr] ===== 쓸기 계획 (승인 대기) =====',
         f"[scr] 평균 높이 {pl['T']:.2f} mm, 면 σ {pr['sd0']:.2f} → 예상 {pr['sd']:.2f} (가장 나쁜 가정 {pr['sd_worst']:.2f}) mm, "
         f"벽 밖으로 잃는 양 예상 {pr['lost']:.1f} (최대 {pr['lost_worst']:.1f}) cm³ — 모델 값, 실측 미검증"]
    L += [f"[scr]  90° {k}. x {s['xc']:.0f}, y {s['y0']:+.0f} → {s['y1']:+.0f}, 날 z {s['z']:.2f}" for k, s in enumerate(pl['y_sweeps'], 1)]
    L += [f"[scr]  길이 {k}. x {s['x0']:.0f} → {s['x1']:.0f}, 날 z {s['z']:.2f}" for k, s in enumerate(pl['sweeps'], 1)]
    return L + [f'[scr] 주의: {w}' for w in pl['warnings']]


def plot(pl, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
    plt.rcParams['axes.unicode_minus'] = False
    fig, ax = plt.subplots(3, 1, figsize=(10, 8), sharex=True, layout='constrained')
    ext = (P.WALL_X[0] - .5, P.WALL_X[1] + .5, -40.5, 40.5)
    for a, A, t in ((ax[0], pl['H'], '잰 지도'), (ax[1], pl['G'], '쓸기 뒤 예상 (가정 12개 평균, 실측 아님)')):
        im = a.imshow(A - pl['T'], extent=ext, origin='lower', aspect='auto', cmap='RdBu_r', vmin=-6, vmax=6)
        a.set_title(t)
        a.set_ylabel('y 인도 가운데 기준 mm (+ 왼쪽)')
    fig.colorbar(im, ax=ax[:2], label=f"평균 {pl['T']:.1f} mm 대비 높이 mm")
    n = len(pl['y_sweeps']) + len(pl['sweeps'])
    for k, s in enumerate(pl['y_sweeps'] + pl['sweeps'], 1):
        if 'xc' in s:
            ax[2].plot([s['xc'] - 37, s['xc'] + 37], [k, k], lw=5, color='#f47230')
            ax[2].text(s['xc'] + 42, k, f"90° y {s['y0']:+.0f}→{s['y1']:+.0f} z {s['z']:.1f}", va='center', fontsize=8)
        else:
            ax[2].annotate('', (s['x1'], k), (s['x0'], k), arrowprops=dict(arrowstyle='->', lw=2, color='#2a78d6'))
            ax[2].text((s['x0'] + s['x1']) / 2, k - .12, f"z {s['z']:.1f}", ha='center', fontsize=8)
    ax[2].set_ylim(n + .8, .2)
    ax[2].set_ylabel('쓸기 순서')
    ax[2].set_xlabel('x mm (오른쪽이 로봇에서 먼 쪽)')
    fig.savefig(path, dpi=120)
    plt.close(fig)
