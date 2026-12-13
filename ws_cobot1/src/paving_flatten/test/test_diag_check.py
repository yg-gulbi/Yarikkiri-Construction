from paving_flatten.diag_check import stats, step_jump


def test_step_jump_finds_step():
    sig = [0.0] * 50 + [4.0] * 50
    i, d = step_jump(sig)
    assert abs(d - 4.0) < 1e-9 and 35 <= i <= 65


def test_stats_counts_slow_responses():
    s = stats([0.014] * 98 + [0.6, 2.4])
    assert s['over_0.5s'] == 2 and s['over_1s'] == 1 and s['max_ms'] == 2400.0
