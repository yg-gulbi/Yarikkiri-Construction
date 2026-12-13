from paving_flatten.offset_report import direct, r05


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
