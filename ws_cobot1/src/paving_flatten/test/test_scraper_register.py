"""scraper_pick.register_tool_tcp: F1_ 이름 TCP·툴 무게 등록 (2026-12-14, 스크래퍼 V5)."""
from paving_flatten.params import PARAMS
from paving_flatten.scraper_pick import register_tool_tcp


class FakeApi(dict):
    """add_* 는 이름이 이미 있으면 -1, del_* 는 지움. calls 에 순서 기록."""

    def __init__(self, existing=(), fail=()):
        super().__init__()
        self.have, self.fail, self.calls = set(existing), set(fail), []
        self.store = {}
        for kind in ('tcp', 'tool'):
            self[f'add_{kind}'] = self._add(kind)
            self[f'del_{kind}'] = self._del(kind)

    def _add(self, kind):
        def f(name, *vals):
            self.calls.append(('add', kind, name))
            if name in self.have or name in self.fail:
                return -1
            self.have.add(name)
            self.store[name] = vals
            return 0
        return f

    def _del(self, kind):
        def f(name):
            self.calls.append(('del', kind, name))
            self.have.discard(name)
            return 0
        return f


def test_params_register_v5_values():
    p = dict(PARAMS)
    api = FakeApi()
    assert register_tool_tcp(p, api) is None
    assert api.store['F1_V5_TCP'] == ([0.0, 0.0, 275.3, 0.0, 0.0, 0.0],)
    w, cog, inertia = api.store['F1_V5_W']
    assert w == 1.206 and cog == [7.043, 10.497, 47.565] and inertia == [0.0] * 6
    assert [c[0] for c in api.calls] == ['add', 'add']


def test_existing_name_is_deleted_and_recreated():
    api = FakeApi(existing={'F1_V5_TCP', 'F1_V5_W'})
    assert register_tool_tcp(dict(PARAMS), api) is None
    assert api.calls == [('add', 'tcp', 'F1_V5_TCP'), ('del', 'tcp', 'F1_V5_TCP'), ('add', 'tcp', 'F1_V5_TCP'),
                         ('add', 'tool', 'F1_V5_W'), ('del', 'tool', 'F1_V5_W'), ('add', 'tool', 'F1_V5_W')]


def test_add_failure_returns_reason():
    api = FakeApi(fail={'F1_V5_W'})
    err = register_tool_tcp(dict(PARAMS), api)
    assert err and 'F1_V5_W' in err


def test_team_names_refused_before_any_call():
    for key, name in (('tcp_name', 'GripperDA_v1'), ('tool_held', 'Tool Weight')):
        api = FakeApi()
        err = register_tool_tcp({**PARAMS, key: name}, api)
        assert err and 'F1_' in err and api.calls == []


def test_bad_values_refused():
    assert register_tool_tcp({**PARAMS, 'tool_held_kg': 0.0}, FakeApi())
    assert register_tool_tcp({**PARAMS, 'tcp_pos': [0.0, 0.0, 267.3]}, FakeApi())


def test_apply_tool_roller_swaps_pick_tcp_tool():
    from paving_flatten.scraper_pick import apply_tool
    p = {**PARAMS, 'tool': 'roller'}
    assert apply_tool(p) is None
    assert (p['pick_x'], p['pick_y'], p['pick_z']) == (508.2, -201.0, 8.0)
    assert p['start_x'] == 590.0   # 620 은 이동 높이에서 특이점 옆
    assert p['tcp_name'] == 'F1_ROLL_TCP' and p['tcp_pos'][2] == 315.3 and p['tool_held'] == 'F1_ROLL_W'
    api = FakeApi()
    assert register_tool_tcp(p, api) is None and api.store['F1_ROLL_W'][0] == 1.22
    s = dict(PARAMS)
    assert apply_tool(s) is None and (s['pick_x'], s['pick_z'], s['tcp_name']) == (572.2, 7.5, 'F1_V5_TCP')
    assert s['start_x'] == 620.0
    assert apply_tool({**PARAMS, 'tool': 'brush'})


def test_probe_xs_always_has_both_ends():
    from paving_flatten.scraper_pick import check_start, probe_xs
    xs = probe_xs(PARAMS)
    assert xs[0] == PARAMS['flat_far_x'] and xs[-1] == PARAMS['flat_end_x'] and xs == sorted(xs, reverse=True)
    assert len(xs) == len(set(xs)) == len(PARAMS['flat_xs']) + 2
    p = {**PARAMS, 'mode': 'flatten', 'action': 'flatten', 'run_drag': True}
    assert check_start(p) is None and p['flat_xs'][0] == 654.0 and p['flat_xs'][-1] == 361.0
    assert len(probe_xs({**PARAMS, 'flat_xs': [654.0, 500.0]})) == 3   # 이미 있는 끝은 중복 안 됨


def test_roll_needs_roller():
    from paving_flatten.scraper_pick import check_start
    p = dict(PARAMS, mode='flatten', run_drag=True, action='roll', tool='scraper')
    assert 'roller' in check_start(p)
    assert check_start(dict(p, tool='roller')) is None
