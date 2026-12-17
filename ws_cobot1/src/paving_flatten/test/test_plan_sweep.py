import pytest
from paving_flatten.plan_sweep import WALL_X, build_sweeps, grid, simulate

C = dict(flat_plan_dz=2.0, flat_drag_mm=2.0, flat_finish_dz=2.0, flat_finish_n=2, flat_finish_up=1.0, flat_end_margin=20.0,
         flat_plan_max=6, flat_mid_x=507.0, flat_far_x=658.0, flat_end_x=360.0, floor_z=6.2, floor_margin=2.0, start_z=21.2)
XS = [650.0 - 10 * i for i in range(28)]
ZS = [14.0 if 560 <= x <= 620 else 9.0 if 420 <= x <= 480 else 11.0 for x in XS]


def test_finish_return_pass_higher():
    sw, info = build_sweeps(XS, ZS, 11.0, C)
    fin = [s for s in sw if s['label'].startswith('finish')]
    assert [s['z'] for s in fin] == [13.0, 14.0]
    assert all(abs(s['z'] - s['cut'] - 2.0) < 1e-9 for s in sw)
    assert info['z_finish'] == [13.0, 14.0]


def test_simulate_keeps_volume():
    sw, _ = build_sweeps(XS, ZS, 11.0, C)
    g = grid(XS, ZS)
    v0 = sum(g)
    lost = simulate(g, sw, 11.0)
    assert abs(sum(g) + lost - v0) < 1e-6
    assert len(g) == WALL_X[1] - WALL_X[0] + 1


def test_plan_ot_respects_load_cap():
    from paving_flatten.plan_sweep import plan_ot
    xs = [650.0 - 10 * i for i in range(28)]
    zs = [16.0 if 560 <= x <= 620 else 8.0 if 400 <= x <= 470 else 11.0 for x in xs]
    c = dict(C, flat_max_load=60.0)
    sw, st_, _ = plan_ot(xs, zs, 11.0, c, 13.0, 60.0)
    assert len(sw) >= 2 and all(s['vol'] <= 60.0 for s in st_)
    g = grid(xs, zs)
    v0 = sum(g)
    lost = simulate(g, [dict(s) for s in sw], 11.0)
    assert lost < 1e-6 and abs(sum(g) - v0) < 1e-6   # 상한에서 들면 넘침 없음, 양 보존
    assert all(s.get('overflow', 0) == 0 for s in sw)


@pytest.mark.parametrize('search', ['anneal', 'local'])
def test_plan_robust_improves_and_stays_inside(search):
    from paving_flatten.plan_sweep import plan_robust, robust_score
    c = dict(C, flat_planner='robust', flat_robust_search=search, flat_anneal_iters=20000, flat_robust_iters=200, flat_robust_seed=0)
    sw, info = build_sweeps(XS, ZS, 11.0, c)
    rb = info['robust']
    assert info['planner'] == 'robust' and rb['J'] <= min(rb['seed_J'].values()) + 1e-9
    assert rb['search'] == search and not rb['search_error']
    assert 1 <= len(sw) <= 10
    for s in sw:
        assert 360.0 <= min(s['x0'], s['x1']) and max(s['x0'], s['x1']) <= 658.0 and abs(s['x1'] - s['x0']) >= 20
        assert C['floor_z'] + C['floor_margin'] <= s['z'] <= C['start_z'] - 1.0 and abs(s['z'] - s['cut'] - 2.0) < 1e-9
    g = grid(XS, ZS)
    assert abs(robust_score(g, sw, info['T_plan'], c) - rb['J']) < 1e-3
    sw2, _ = plan_robust(XS, ZS, c)   # 같은 seed → 같은 계획
    assert [(s['x0'], s['x1'], s['z']) for s in sw2] == [(s['x0'], s['x1'], s['z']) for s in sw]


def test_anneal_falls_back_to_local(monkeypatch):
    """C 컴파일러가 없어도 계획은 나오고, 이유가 남는다."""
    from paving_flatten import anneal

    def no_gcc():
        raise FileNotFoundError('gcc')
    monkeypatch.setattr(anneal, 'load_lib', no_gcc)
    sw, info = build_sweeps(XS, ZS, 11.0, dict(C, flat_planner='robust', flat_robust_search='anneal', flat_robust_iters=60))
    assert sw and info['robust']['search'] == 'local' and 'gcc' in info['robust']['search_error']


def test_anneal_stops_at_time_limit():
    import time
    t = time.monotonic()
    sw, info = build_sweeps(XS, ZS, 11.0, dict(C, flat_planner='robust', flat_anneal_iters=10**9, flat_anneal_max_s=1.0))
    assert sw and info['robust']['search'] == 'anneal' and info['robust']['iters'] < 10**9 and time.monotonic() - t < 20
