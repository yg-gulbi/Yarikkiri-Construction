"""surface_probe.rising: 천천히 변하는 힘은 닿음이 아니고, 갑자기 커진 힘은 닿음."""
from paving_flatten.surface_probe import rising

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
