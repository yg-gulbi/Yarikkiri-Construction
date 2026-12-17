"""R3: y 축 계획 (2026-12-15)."""
import random

import numpy as np

from paving_flatten import plan_y as P
from paving_flatten import sweep_model2d as M
from paving_flatten.params import PARAMS
from paving_flatten.plan_sweep import ROBUST_ENS
from paving_flatten.sweep_model import load_cap


def _map(seed=1, tilt=0.03):
    r = random.Random(seed)
    return [[11 + 2 * np.sin(j / 25.0) + tilt * (i - 40) + r.gauss(0, 0.3) for j in range(M.NX)] for i in range(M.NY)]


def test_apply_equals_reference_model():
    H = _map()
    G = P.ensemble(H)
    sw = [dict(axis='x', x0=640.0, x1=400.0, z=11.5), dict(axis='y', xc=500, y0=35, y1=-20, z=11.0),
          dict(axis='x', x0=361.0, x1=654.0, z=11.0), dict(axis='y', xc=420, y0=-35, y1=35, z=10.0)]
    got = sum(P.apply(G, s, 11.0, PARAMS) for s in sw)
    for k, (d, e) in enumerate(ROBUST_ENS):
        R, lost = [list(r) for r in H], 0.0
        for s in sw:
            q = dict(s, cut=s['z'] - d, cap=load_cap(s['z'] - d, PARAMS))
            lost += (M.sweep_y if s['axis'] == 'y' else M.sweep_x)(R, q, 11.0, fill_eff=e)
        assert np.abs(G[k] - np.array(R)).max() < 1e-9 and abs(lost - got[k]) < 1e-6


def test_plan_y_levels_tilt_and_skips_flat():
    H = [[11.0 + 0.04 * (i - 40) for _ in range(M.NX)] for i in range(M.NY)]   # 좌우 차 3.2 mm
    G0 = P.ensemble(H)
    sw, G, info = P.plan_y(G0, 11.0, PARAMS, P.cross, iters=50)
    assert sw and P.cross(G).mean() < 0.7 * P.cross(G0).mean()
    assert all(abs(s['y0']) <= P.Y_REACH and abs(s['y1']) <= P.Y_REACH and P.XC_RANGE[0] <= s['xc'] <= P.XC_RANGE[1] for s in sw)
    assert all(s['z'] >= PARAMS['floor_z'] + PARAMS['floor_margin'] for s in sw)
    assert P.plan_y(P.ensemble(M.blank(11.0)), 11.0, PARAMS, P.cross)[0] == []


def test_map_from_lanes():
    lanes = {y: [(float(x), 11.0 + y / 25.0) for x in range(385, 631)] for y in (-25.0, 0.0, 25.0)}
    H = P.map_from_lanes(lanes, [(361.0, 9.0), (654.0, 9.0)])
    assert H.shape == (M.NY, M.NX) and H[M.iy(0), M.ix(500)] == 11.0 and H[M.iy(40), M.ix(500)] == 12.0
    assert H[M.iy(-40), M.ix(361)] == H[M.iy(40), M.ix(361)] == 9.0


def test_side_wall_holds_sand_until_wall_top():
    g = np.full((2, M.NY), 11.0); g[:, 40:] = 14.0
    v0 = g.sum(1)
    a = (np.full(2, 11.0), np.full(2, 500.0), 99.0, np.full(2, 0.2))
    h = g.copy()
    assert (P.sim_lines(h, 75, 5, *a) > 0).all()                            # 지금 모델: 벽에 닿으면 잃음
    k = g.copy()
    lost = P.sim_lines(k, 75, 5, *a, wall_top=31.2)
    assert (lost == 0).all() and np.abs(k.sum(1) - v0).max() < 0.05 and k.max() < 31.2
    q = g.copy()
    assert (P.sim_lines(q, 75, 5, *a, wall_top=13.0) > 0).all()             # 벽이 낮으면 넘침


def test_plan_y_level_flattens_tilt():
    H = [[11.0 + 0.04 * (i - 40) for _ in range(M.NX)] for i in range(M.NY)]
    G = P.ensemble(H)
    sw, info = P.plan_y_level(G, PARAMS)
    assert sw and all(t['level'] < 0.6 * t['level0'] for t in info)
    assert all(s['z'] >= PARAMS['floor_z'] + PARAMS['floor_margin'] - 1e-9 for s in sw)
    assert P.plan_y_level(P.ensemble(M.blank(11.0)), PARAMS)[0] == []
