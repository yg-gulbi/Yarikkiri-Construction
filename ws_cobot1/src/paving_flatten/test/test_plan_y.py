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
    for k, (d, e, tan) in enumerate(ROBUST_ENS):
        R, lost = [list(r) for r in H], 0.0
        for s in sw:
            q = dict(s, cut=s['z'] - d, cap=load_cap(s['z'] - d, dict(PARAMS, flat_repose_tan=tan)))
            lost += (M.sweep_y if s['axis'] == 'y' else M.sweep_x)(R, q, 11.0, fill_eff=e, wall_top=PARAMS['flat_wall_top_z'])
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
