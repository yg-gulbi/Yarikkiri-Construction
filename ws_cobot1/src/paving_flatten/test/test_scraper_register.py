"""scraper_pick 시작 설정: 공구 선택, 측정점 양 끝."""
from paving_flatten.params import PARAMS


def test_apply_tool_roller_swaps_pick():
    from paving_flatten.scraper_pick import apply_tool
    p = {**PARAMS, 'tool': 'roller'}
    assert apply_tool(p) is None and (p['pick_x'], p['pick_y'], p['pick_z']) == (508.2, -201.0, 8.0)
    s = dict(PARAMS)
    assert apply_tool(s) is None and (s['pick_x'], s['pick_z']) == (572.2, 7.5)
    assert apply_tool({**PARAMS, 'tool': 'brush'})


def test_probe_xs_always_has_both_ends():
    from paving_flatten.scraper_pick import check_start, probe_xs
    xs = probe_xs(PARAMS)
    assert xs[0] == PARAMS['flat_far_x'] and xs[-1] == PARAMS['flat_end_x'] and xs == sorted(xs, reverse=True)
    assert len(xs) == len(set(xs)) == len(PARAMS['flat_xs']) + 2
    p = {**PARAMS, 'mode': 'flatten', 'action': 'flatten', 'run_drag': True}
    assert check_start(p) is None and p['flat_xs'][0] == 652.0 and p['flat_xs'][-1] == 362.0
    assert len(probe_xs({**PARAMS, 'flat_xs': [652.0, 500.0]})) == 3   # 이미 있는 끝은 중복 안 됨
