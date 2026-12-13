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
