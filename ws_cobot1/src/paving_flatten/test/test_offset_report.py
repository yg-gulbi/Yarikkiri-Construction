import json

from paving_flatten import offset_report as o
from paving_flatten.offset_report import direct, r05
from paving_flatten.params import PARAMS


def test_direct_uses_only_cut_points():
    xs = [400.0, 410.0, 420.0, 430.0, 440.0, 450.0]
    zb = [14.0, 15.0, 14.5, 9.0, 14.2, 11.0]
    za = [11.5, 11.4, 11.6, 11.0, 11.5, 11.2]
    sw = [dict(x0=460.0, x1=380.0, z=13.0)]
    rows, d, iqr, n = direct(xs, zb, za, [False] * 6, sw, 11.0)
    assert n == 4   # 430 (모자란 곳), 450 (남는 곳 아님) 제외
    assert abs(d - 1.5) < 1e-9
    assert [r['use'] for r in rows] == [True, True, True, False, True, False]


def test_round_half():
    assert r05(1.46) == 1.5 and r05(1.74) == 1.5 and r05(1.76) == 2.0


def test_offset_setting_by_planner():
    cfg = dict(PARAMS, flat_drag_mm=1.5, flat_plan_dz=0.5)
    assert o.offset_setting(cfg, dict(planner='robust'), {})[2:] == ('flat_drag_mm', 1.5)
    assert o.offset_setting(cfg, {}, dict(flat_planner='robust'))[0] == 'robust'
    # planner 기록 전 옛 실행: 기본값 robust 가 아니라 ot, offset = flat_plan_dz
    p, _, knob, now = o.offset_setting(cfg, {}, {})
    assert p == 'ot' and knob.startswith('flat_plan_dz') and now == 0.5


def test_usable_skips_aborted_remeasure(tmp_path):
    (tmp_path / 'summary.json').write_text(json.dumps(dict(points=[dict(x=650.0, z_contact=None, stop_reason='force 10.4')])))
    assert not o.usable(str(tmp_path))
    pts = [dict(x=x, z_contact=11.0) for x in (400.0, 500.0)] + [dict(x=600.0, z_contact=None, stop_reason='floor')]
    (tmp_path / 'summary.json').write_text(json.dumps(dict(points=pts)))
    assert o.usable(str(tmp_path))


def test_wall_mean_flat():
    assert abs(o.wall_mean([360.0, 650.0], [11.0, 11.0]) - 11.0) < 1e-9
