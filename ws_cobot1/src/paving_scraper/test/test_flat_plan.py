"""정밀 모드 계산 (flat_plan) — 원본 paving_flatten 테스트(test_plan_sweep, test_flatten_steps, test_core 일부)를 옮김."""
from paving_scraper import flat_plan as fp
from paving_scraper.flat_plan import WALL_X, build_sweeps, grid, simulate

C = dict(flat_plan_dz=2.0, flat_drag_mm=2.0, flat_finish_dz=2.0, flat_finish_n=2, flat_finish_up=1.0, flat_end_margin=20.0,
         flat_plan_max=6, flat_mid_x=507.0, flat_far_x=658.0, flat_end_x=360.0, floor_z=6.2, floor_margin=2.0, start_z=21.2)
XS = [650.0 - 10 * i for i in range(28)]
ZS = [14.0 if 560 <= x <= 620 else 9.0 if 420 <= x <= 480 else 11.0 for x in XS]


def test_finish_return_pass_higher():
    sw, info = build_sweeps(XS, ZS, 11.0, C)
    fin = [s for s in sw if s['label'].startswith('finish')]
    assert [s['z'] for s in fin] == [13.0, 14.0]
    assert info['z_finish'] == [13.0, 14.0]


def test_simulate_keeps_volume():
    sw, _ = build_sweeps(XS, ZS, 11.0, C)
    g = grid(XS, ZS)
    v0 = sum(g)
    lost = simulate(g, sw, 11.0)
    assert abs(sum(g) + lost - v0) < 1e-6
    assert len(g) == WALL_X[1] - WALL_X[0] + 1


def test_plan_robust_improves_and_stays_inside():
    c = dict(C, flat_planner='robust', flat_robust_iters=200, flat_robust_seed=0)
    sw, info = build_sweeps(XS, ZS, 11.0, c)
    rb = info['robust']
    assert rb['J'] <= min(rb['seed_J'].values()) + 1e-9
    for s in sw:
        assert 360.0 <= min(s['x0'], s['x1']) and max(s['x0'], s['x1']) <= 658.0
        assert C['floor_z'] + C['floor_margin'] <= s['z'] <= C['start_z'] - 1.0


def test_find_contact_back():
    zs = [20.0 - 0.05 * i for i in range(200)]
    drift = [0.04 * (20.0 - z) for z in zs]
    dfz = [d + (max(0.0, (12.0 - z) * 1.0) if z < 12.0 else 0.0) for d, z in zip(drift, zs)]
    assert 11.5 < fp.find_contact_back(zs, dfz, 'stop_n') <= 12.05
    assert fp.find_contact_back(zs, dfz, 'floor') is None


def test_probe_xs_has_both_ends_far_first():
    xs = fp.probe_xs(fp.PLAN_DEFAULTS)
    assert xs[0] == 652.0 and xs[-1] == 362.0 and len(xs) == 30 and xs == sorted(xs, reverse=True)


def test_summarize_empty_and_failed_points():
    pts = [dict(x=600.0, z_contact=80.0), dict(x=590.0, z_contact=None, stop_reason='floor'),
           dict(x=580.0, z_contact=None, stop_reason='timeout'), dict(x=570.0, z_contact=82.0)]
    s = fp.summarize(pts, 74.2)
    assert s['n'] == 3 and s['z'][1] == 75.2 and s['z'][2] is None


def test_make_plan_robot_frame_limits():
    """로봇 z(바닥 74.2)로 넣어도 날 높이는 바닥 + 2 ~ 진입 높이 − 1 안, 같은 seed 면 같은 계획."""
    c = fp.flat_config(74.2, flat_robust_iters=150)   # 계산은 z 기준과 무관 (로봇 z 로 넣어도 됨)
    xs = fp.probe_xs(c)
    pts = [dict(x=x, z_contact=74.2 + (8.0 if 560 <= x <= 620 else 3.0 if 420 <= x <= 480 else 5.0)) for x in xs]
    pl = fp.make_plan(pts, c)
    assert pl['sweeps'] and 0 <= pl['predict']['ens']['sd_mean'] <= pl['predict']['ens']['sd_worst']
    for s in pl['sweeps']:
        assert 74.2 + 2.0 <= s['z'] <= 74.2 + 15.0 - 1.0
        assert 362.0 <= min(s['x0'], s['x1']) and max(s['x0'], s['x1']) <= 652.0
    pl2 = fp.make_plan(pts, c)
    assert [(s['x0'], s['x1'], s['z']) for s in pl2['sweeps']] == [(s['x0'], s['x1'], s['z']) for s in pl['sweeps']]
    assert fp.make_plan(pts[:2], c) is None


def test_load_cap_never_zero():
    """날이 벽 윗면 근처여도 0(= 상한 없음)이 되지 않는다."""
    c = fp.flat_config(5.79)
    assert c["flat_wall_top_z"] == 20.79 and fp.load_cap(c["start_z"], c) == 1.0
