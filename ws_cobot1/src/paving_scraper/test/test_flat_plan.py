"""정밀 모드 계산 (flat_plan) — 원본 paving_flatten 테스트(test_plan_sweep, test_flatten_steps, test_core 일부)를 옮김."""
import pytest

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


@pytest.mark.parametrize('search', ['anneal', 'local'])
def test_plan_robust_improves_and_stays_inside(search):
    c = dict(C, flat_planner='robust', flat_robust_search=search, flat_anneal_iters=20000, flat_robust_iters=200, flat_robust_seed=0)
    sw, info = build_sweeps(XS, ZS, 11.0, c)
    rb = info['robust']
    assert rb['J'] <= min(rb['seed_J'].values()) + 1e-9
    assert rb['search'] == search and not rb['search_error'] and 1 <= len(sw) <= 10
    for s in sw:
        assert 360.0 <= min(s['x0'], s['x1']) and max(s['x0'], s['x1']) <= 658.0 and abs(s['x1'] - s['x0']) >= 20
        assert C['floor_z'] + C['floor_margin'] <= s['z'] <= C['start_z'] - 1.0
    assert abs(fp.robust_score(grid(XS, ZS), sw, info['T_plan'], c) - rb['J']) < 1e-3
    sw2, _ = fp.plan_robust(XS, ZS, c)   # 같은 seed → 같은 계획
    assert [(s['x0'], s['x1'], s['z']) for s in sw2] == [(s['x0'], s['x1'], s['z']) for s in sw]


def test_anneal_falls_back_to_local(monkeypatch):
    """gcc 가 없어도 계획은 나오고, 이유가 남는다."""
    from paving_scraper import anneal

    def no_gcc():
        raise FileNotFoundError('gcc')
    monkeypatch.setattr(anneal, 'load_lib', no_gcc)
    sw, info = build_sweeps(XS, ZS, 11.0, dict(C, flat_planner='robust', flat_robust_iters=60))
    assert sw and info['robust']['search'] == 'local' and 'gcc' in info['robust']['search_error']


def test_anneal_stops_at_time_limit():
    sw, info = build_sweeps(XS, ZS, 11.0, dict(C, flat_planner='robust', flat_anneal_iters=10**9, flat_anneal_max_s=1.0))
    assert sw and info['robust']['search'] == 'anneal' and info['robust']['iters'] < 10**9


def test_pile_above_wall_is_penalised():
    g = grid(XS, ZS)
    s = [dict(x0=640.0, x1=500.0, z=11.0, cut=11.0)]
    assert simulate(list(g), [dict(s[0])], 11.0, wall_top=11.5) > simulate(list(g), [dict(s[0])], 11.0)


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
    c = fp.flat_config(74.2, flat_anneal_iters=20000)   # 계산은 z 기준과 무관 (로봇 z 로 넣어도 됨)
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


@pytest.mark.parametrize("search", ["anneal", "local"])
def test_flat_surface_plans_no_sweep(search):
    """평평하면 쓸기 0번 (12-17: 담금질로 바꾼 뒤 평평해도 늘 한 번 이상 쓸던 것)."""
    xs = [float(x) for x in range(362, 653, 10)] + [652.0]
    c = fp.flat_config(5.79, flat_robust_search=search, flat_anneal_iters=20000, flat_robust_iters=300)
    sw, info = fp.plan_robust(xs, [10.0] * len(xs), c)
    assert sw == [] and info["robust"]["start"] == "쓸기 없음"


def test_robust_cuts_match_flat_branch():
    """UT-PF-05: 깎는 높이 후보는 flat 브랜치(2ce046e plan_sweep.ROBUST_CUTS)와 같다 (12-17 20:28 의 (0, 1) 되돌림)."""
    assert fp.ROBUST_CUTS == (0.0, 1.0, 2.0, 3.0, 4.5)
