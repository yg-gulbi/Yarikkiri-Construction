from paving_flatten.stats import press_response, summarize


def test_summarize_rate_and_axes():
    t = [i * 0.01 for i in range(101)]
    s = summarize(t, {'tool_fx': [1.0] * 50 + [3.0] * 51})
    assert abs(s['rate_hz'] - 100.0) < 1e-6
    assert s['gaps_over_factor'] == 0
    assert s['axes']['tool_fx']['min'] == 1.0 and s['axes']['tool_fx']['max'] == 3.0


def test_summarize_counts_gap():
    t = [0.0, 0.01, 0.02, 0.10, 0.11]
    assert summarize(t, {})['gaps_over_factor'] == 1


def test_press_response_finds_pushed_axis():
    t = [i * 0.1 for i in range(100)]
    fx = [0.0 + (0.01 if i % 2 else -0.01) for i in range(100)]
    fz = [(-5.0 if 5.5 <= ti < 8.0 else 0.0) + (0.01 if i % 2 else -0.01) for i, ti in enumerate(t)]
    r = press_response(t, {'tool_fx': fx, 'tool_fz': fz}, 4.5, 5.5, 8.0)
    assert r[0]['axis'] == 'tool_fz' and r[0]['delta'] < -4.9
