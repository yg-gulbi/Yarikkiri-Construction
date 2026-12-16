"""surface_probe.rising: 천천히 변하는 힘은 닿음이 아니고, 갑자기 커진 힘은 닿음."""
from paving_flatten.surface_probe import rising, spikes

Z = [26.0 - 0.01 * i for i in range(1001)]   # 26 → 16


def test_drift_is_not_contact():
    f = [1.2 * min(1.0, i / 600) for i in range(1001)]   # 6 mm 동안 1.2 N 까지 늘고 그대로
    assert not rising(Z, f, 0.0, 1.0, 0.4)


def test_sudden_rise_is_contact():
    f = [0.0] * 1000 + [1.05]
    assert rising(Z, f, 0.0, 1.0, 0.4)


def test_large_force_always_contact():
    f = [2.1 * i / 1000 for i in range(1001)]
    assert rising(Z, f, 0.0, 1.0, 5.0)


def test_spikes():
    p = lambda *z: [dict(point=i, z_contact=v) for i, v in enumerate(z, 1)]  # noqa: E731
    assert spikes(p(13.6, 21.1, 13.8), 5.0, 7.2) == [2]
    assert spikes(p(22.1, 12.7, 12.6), 5.0, 7.2) == [1]   # 끝 점은 옆 점 하나와 비교
    assert spikes(p(8.0, 14.0, 20.0, 21.0), 5.0, 7.2) == []   # 비탈은 아님
    assert spikes(p(None, 14.0, None), 5.0, 7.2) == [2]   # 빈 곳 가운데
