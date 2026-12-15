"""R1: 2D 쓸기 모델·롤러 측정 흉내 (2026-12-15)."""
import math

from paving_flatten import sweep_model2d as M
from paving_flatten.sweep_model import grid, load_cap, simulate
from paving_flatten.params import PARAMS


def _profile():
    xs = [float(x) for x in range(360, 660, 10)]
    zs = [11 + 2.0 * math.sin(x / 23.0) + (3.0 if 480 <= x <= 520 else 0.0) for x in xs]
    return grid(xs, zs)


def _sweeps():
    cut = 11.5
    return [dict(x0=654.0, x1=420.0, cut=cut, cap=load_cap(cut, PARAMS)),
            dict(x0=380.0, x1=600.0, cut=11.0, cap=load_cap(11.0, PARAMS))]


def test_x_sweep_on_y_uniform_map_equals_1d():
    g1 = _profile()
    H = [list(g1) for _ in range(M.NY)]
    T = sum(g1) / len(g1)
    lost1 = simulate(g1, [dict(s) for s in _sweeps()], T, fill_eff=0.5)
    lost2 = sum(M.sweep_x(H, s, T, fill_eff=0.5) for s in _sweeps())
    rows = M.band(0.0)
    assert len(rows) == M.BLADE_W
    for y in rows:   # 날이 덮는 행 = 1차원 결과와 같음
        assert max(abs(a - b) for a, b in zip(H[M.iy(y)], g1)) < 1e-9
    assert abs(lost2 - lost1 * len(rows)) < 1e-6
    untouched = [y for y in range(-40, 41) if y not in rows]   # 벽 옆 줄은 그대로
    assert untouched == [-40, -39, -38, 38, 39, 40]
    assert all(H[M.iy(y)] == _profile() for y in untouched)


def test_y_sweep_conserves_volume_and_stays_in_span():
    H = M.blank(11.0)
    for y in range(-40, 41):   # 왼쪽(−y) 이 높은 기울기
        for j in range(M.NX):
            H[M.iy(y)][j] = 11.0 - 0.03 * y
    v0 = M.volume(H)
    s = dict(xc=500.0, y0=-38.0, y1=10.0, cut=11.0, cap=load_cap(11.0, PARAMS))
    lost = M.sweep_y(H, s, 11.0)
    assert abs(M.volume(H) + lost - v0) < 1e-6
    span = M.band(500.0, lo=355, hi=659)
    assert len(span) == M.BLADE_W
    j_out = M.ix(span[0] - 1)
    assert all(abs(H[i][j_out] - (11.0 - 0.03 * (i - 40))) < 1e-9 for i in range(M.NY))   # 날 밖 열은 그대로
    j_in = M.ix(500)
    assert abs(H[M.iy(-30)][j_in] - 11.0) < 1e-9   # 높은 쪽은 깎는 높이로


def test_roller_bridges_narrow_hole_and_rides_on_top():
    H = M.blank(11.0)
    for x in range(498, 503):   # 폭 5 mm, 깊이 3 mm 구멍 (가운데 줄 아래)
        for y in range(-12, 13):
            H[M.iy(y)][M.ix(x)] = 8.0
    H[M.iy(-30)][M.ix(560)] = 13.0   # 바깥 줄(−25) 바퀴 폭 안 돌 하나
    m = M.measure(H)
    mid = dict(m['lanes'][0.0])
    assert mid[500.0] > 10.8          # Ø64 는 5 mm 구멍을 거의 건너뜀 (가라앉음 ≈ 0.1)
    side = dict(m['lanes'][-25.0])
    assert abs(side[560.0] - 13.0) < 1e-9 and side[540.0] < 13.0   # 돌 위에 얹힘, 멀어지면 내려감
    assert all(abs(z - 11.0) < 1e-9 for _, z in m['lanes'][25.0])  # 반대쪽 줄은 영향 없음
    assert [x for x, _ in m['points']] == list(M.SCRAPER_XS)
    assert len(mid) == M.ROLLER_X[1] - M.ROLLER_X[0] + 1


def test_roller_to_xz_merges_lanes_and_aligns_scraper():
    from paving_flatten.roller_plan import roller_to_xz
    lanes = {-25.0: [(x, 11.0) for x in range(385, 631)], 0.0: [(x, 12.0) for x in range(385, 631)],
             25.0: [(x, 13.0) for x in range(385, 631)]}
    pts = [(361.0, 10.5), (370.0, 10.5), (380.0, 10.5), (390.0, 12.5), (630.0, 12.5), (640.0, 9.5), (654.0, 9.5)]
    xs, zs, info = roller_to_xz(lanes, pts)
    assert info == dict(offset=0.5, n_overlap=2, n_roller=246, n_points=5)        # 스크래퍼가 롤러 평균(12)보다 0.5 높음
    assert xs[:3] == [361.0, 370.0, 380.0] and xs[-2:] == [640.0, 654.0] and 390.0 in xs
    d = dict(zip(xs, zs))
    assert d[361.0] == 10.0 and d[654.0] == 9.0 and d[500] == 12.0   # 끝점은 0.5 내려 롤러 기준, 롤러 구간은 줄 평균
    assert xs == sorted(xs) and len(xs) == 246 + 5


def test_roller_surface_undoes_wheel_on_slope():
    from paving_flatten.roller_plan import roller_surface
    H = M.blank(11.0)
    for j in range(M.NX):   # 400~460 사이 6 mm 오르막 (기울기 0.1), 그 뒤 평평
        x = j + M.WALL_X[0]
        for i in range(M.NY):
            H[i][j] = 11.0 + 6.0 * min(max((x - 400) / 60.0, 0.0), 1.0)
    lane = M.roller_lane(H, 0.0)
    est = dict(roller_surface(lane))
    raw = dict(lane)
    true = lambda x: 11.0 + 6.0 * min(max((x - 400) / 60.0, 0.0), 1.0)
    assert raw[430.0] - true(430) > 0.1                          # 비탈에서 궤적은 윗면보다 높음
    assert max(abs(est[x] - true(x)) for x in est if 420 <= x <= 600) < 0.02   # 되돌리면 거의 같음


def test_roller_to_xz_skips_overlap_on_slope():
    from paving_flatten.roller_plan import roller_to_xz
    c = [(x, 7.2 if x < 391 else min(7.2 + 0.6 * (x - 390), 12.0)) for x in range(385, 631)]   # 390 옆이 빈 곳 경계
    pts = [(361.0, 7.2), (370.0, 7.2), (380.0, 7.2), (390.0, 7.2), (630.0, 12.3), (640.0, 12.3), (654.0, 12.3)]
    xs, zs, info = roller_to_xz({0.0: c}, pts, r=None)
    assert info['n_overlap'] == 1 and abs(info['offset'] - 0.3) < 1e-9   # 390 은 빼고 630 만
    _, _, info2 = roller_to_xz({0.0: c}, [(x, z) for x, z in pts if x != 630.0], r=None)
    assert info2['n_overlap'] == 0 and info2['offset'] == 0.0
