"""평탄화 결과가 run.json 에 맞게 남는지 + 양 끝 범위 (2026-12-16). 로봇·ROS 통신 없이 가짜로."""
import json
import os
import sys
import types

import pytest

from paving_flatten import tool_frame as tf
from paving_flatten import scraper_pick as sp
from paving_flatten.params import PARAMS
from paving_flatten.plan_sweep import build_sweeps


def run_pick(monkeypatch, tmp_path, rcs, answers=None, tcp='GripperDA_v1'):
    """rcs: 하위 노드 종료 코드 (실행 순서). answers 가 있으면 Enter 확인을 켠다. 반환 (동작 기록, run.json)."""
    rec, pos = [], [572.0, -220.0, 77.5, 171.8, 179.02, 82.32]   # pos = GripperDA_v1 자세
    over = dict(action='flatten', interactive=answers is not None, log_root=str(tmp_path), flat_robust_search='local', flat_robust_iters=30)

    class Client:   # read_data_rt: 같은 순간 TCP·플랜지 자세
        def wait_for_service(self, timeout_sec):
            return True

        def call_async(self, req):
            data = types.SimpleNamespace(actual_tcp_position=list(pos), actual_flange_position=tf.tcp_from_tip(pos, tf.FIXED_TCP_Z))
            return types.SimpleNamespace(done=lambda: True, result=lambda: types.SimpleNamespace(data=data))

    class Node:
        def create_client(self, *a):
            return Client()

        def declare_parameter(self, k, v):
            return types.SimpleNamespace(value=over.get(k, v))

        def get_logger(self):
            return types.SimpleNamespace(info=lambda m: None, warning=lambda m: None, error=lambda m: None)

        def destroy_node(self):
            pass

    def movel(p, *a, **k):
        pos[:] = list(p)
        rec.append(('move', *p))
        return 0
    fns = dict(movel=movel, wait=lambda t: None, get_current_posx=lambda *a: (list(pos), 0), check_motion=lambda: 0,
               set_digital_output=lambda n, v: rec.append(('do', n, v)), get_tcp=lambda: tcp, get_tool=lambda: 'Tool Weight',
               DR_BASE=0, DR_MV_MOD_ABS=0)   # 툴·TCP 를 바꾸는 함수는 없음 → 부르면 실패

    class Dsr(types.ModuleType):
        def __getattr__(self, n):
            if n.startswith('_ros2_'):
                return types.SimpleNamespace(wait_for_service=lambda timeout_sec: True)
            raise AttributeError(n)
    dsr, common = Dsr('DSR_ROBOT2'), types.ModuleType('DR_common2')
    dsr.__dict__.update(fns)
    common.posx = lambda *a: list(a[0]) if len(a) == 1 else list(a)
    monkeypatch.setitem(sys.modules, 'DSR_ROBOT2', dsr)
    monkeypatch.setitem(sys.modules, 'DR_common2', common)
    srv = types.ModuleType('dsr_msgs2.srv')
    srv.ReadDataRt = types.SimpleNamespace(Request=lambda: None)
    monkeypatch.setitem(sys.modules, 'dsr_msgs2', types.ModuleType('dsr_msgs2'))
    monkeypatch.setitem(sys.modules, 'dsr_msgs2.srv', srv)
    monkeypatch.setattr(sp.rclpy, 'spin_until_future_complete', lambda *a, **k: None)
    monkeypatch.setattr(sp.rclpy, 'init', lambda **k: None)
    monkeypatch.setattr(sp.rclpy, 'create_node', lambda *a, **k: Node())
    monkeypatch.setattr(sp.rclpy, 'ok', lambda: False)
    todo = iter(rcs)

    class Popen:
        def __init__(self, cmd):
            rec.append(('run', cmd[3]))
            n = len([r for r in rec if r[0] == 'run'])
            d = tmp_path / f'2099123{n}_000001_{"s04_surf" if cmd[3] == "surface_probe" else "s04_drag"}'
            d.mkdir()
            if cmd[3] == 'surface_probe':
                pts = [dict(x=x, z_contact=14.0 + (2.0 if 560 <= x <= 620 else 0.0), z_min=13.9, stop_reason='stop_n') for x in sp.probe_xs(PARAMS)]
                (d / 'summary.json').write_text(json.dumps(dict(points=pts)))
                (d / 'run.json').write_text(json.dumps(dict(config=dict(floor_z=6.2))))

        def wait(self, timeout=None):
            return next(todo)
    monkeypatch.setattr(sp.subprocess, 'Popen', Popen)
    it = iter(answers or [])

    def ask(m=''):
        if next(it) == '^C':
            raise KeyboardInterrupt
        return ''
    monkeypatch.setattr('builtins.input', ask)
    monkeypatch.setattr(sys, 'argv', ['scraper_pick'])
    sp.main()
    d = [x for x in os.listdir(tmp_path) if x.endswith('_scr_flatten')][0]
    return rec, json.loads((tmp_path / d / 'run.json').read_text())


@pytest.mark.parametrize('rcs,answers,nodes,result', [
    ([0, 0, 0], None, 3, 'ok'),
    ([1], None, 1, 'error: 윗면 재기 실패'),
    ([0, 1], None, 2, 'error: 쓸기 실패'),
    ([0, 0, 1], None, 3, 'error: 쓸기 뒤 다시 재기 실패'),
    ([0], ['', '^C'], 1, 'user_stop_returned'),   # 계획 거부
])
def test_result_matches_outcome_and_always_returns(monkeypatch, tmp_path, rcs, answers, nodes, result):
    rec, run = run_pick(monkeypatch, tmp_path, rcs, answers)
    assert run['result'].startswith(result)
    assert len([r for r in rec if r[0] == 'run']) == nodes
    last_run = max(i for i, r in enumerate(rec) if r[0] == 'run')
    assert ('do', PARAMS['open_do'], 1) in rec[last_run:]   # 어느 경우든 마지막에 스크래퍼를 놓음
    if nodes > 1:
        assert run['flatten']['drag_rc'] == rcs[1]


def test_wrong_tcp_refused_before_any_move(monkeypatch, tmp_path):
    rec, run = run_pick(monkeypatch, tmp_path, [], tcp='F1_V5_TCP')
    assert 'GripperDA_v1' in run['result'] and rec == []


@pytest.mark.parametrize('seed', range(8))
def test_plan_stays_off_both_end_walls(seed):
    xs = sp.probe_xs(PARAMS)
    zs = [17.0 if (x < 400) == (seed % 2 == 0) else 12.0 for x in xs]
    sw, _ = build_sweeps(xs, zs, 14.0, dict(PARAMS, flat_anneal_iters=20000, flat_robust_seed=seed))
    assert sw and all(362.0 <= s[k] <= 652.0 for s in sw for k in ('x0', 'x1'))


def test_wall_height_limits_load():
    """벽 윗면 = 스터드 6.2 + 15. 날이 벽 윗면에 가까워도 상한이 0(= 제한 없음)이 되지 않는다."""
    from paving_flatten.sweep_model import load_cap
    assert PARAMS['flat_wall_top_z'] == PARAMS['floor_z'] + 15.0
    assert load_cap(19.0, PARAMS) < load_cap(15.0, PARAMS)
    assert load_cap(PARAMS['start_z'] - 1.0, PARAMS) >= 1.0


def test_robust_cuts_high_pile_in_layers():
    from paving_flatten.surface_report import trap_mean
    xs = sp.probe_xs(PARAMS)
    zs = [22.0 if 560 <= x <= 620 else 12.0 for x in xs]
    sw, info = build_sweeps(xs, zs, trap_mean(xs, zs), dict(PARAMS, flat_anneal_iters=100000))
    assert len(sw) <= PARAMS['flat_robust_max']
    assert max(s['cut'] for s in sw) >= info['T_plan'] + 1.9


@pytest.mark.parametrize('search', ['anneal', 'rl', 'local'])
def test_robust_never_dumps_above_wall(search):
    """2026-12-16: 쓸기 끝에 쏟은 더미가 벽(21.2)보다 높아지지 않고(처음부터 높던 곳 제외), 나쁜 계획에 갇히지 않는다 (실측 지도 205011)."""
    from paving_flatten.sweep_model import grid, simulate
    xs = [654.0, 640.0, *[630.0 - 10 * i for i in range(27)], 361.0]
    zs = [19.8, 19.5, 15.9, 14.6, 10.3, 8.8, 8.8, 7.6, 10.1, 13.4, 20.6, 19.9, 22.1, 19.6, 19.5,
          12.5, 10.3, 9.1, 8.8, 9.5, 11.8, 14.4, 20.1, 22.4, 22.4, 20.3, 18.1, 14.4, 10.5, 10.7]
    sw, info = build_sweeps(xs, zs, 14.9, dict(PARAMS, flat_robust_search=search, flat_anneal_iters=100000, flat_rl_plans=256, flat_robust_iters=400))
    assert info['robust']['search'] == search and not info['robust']['search_error']
    assert all(362.0 <= s[k] <= 652.0 for s in sw for k in ('x0', 'x1'))
    assert all(8.2 <= s['z'] <= 20.2 and abs(s['x1'] - s['x0']) >= 20 for s in sw)
    g = grid(xs, zs)
    first = sum(max(0.0, v - PARAMS['flat_wall_top_z']) for v in g)
    for s in sw:
        simulate(g, [dict(x0=s['x0'], x1=s['x1'], cut=s['z'] - 1.0, cap=None)], info['T_plan'])
        assert sum(max(0.0, v - PARAMS['flat_wall_top_z']) for v in g) <= first + 5.0
    v = g[10:296]
    m = sum(v) / len(v)
    assert (sum((q - m) ** 2 for q in v) / len(v)) ** 0.5 < 1.5


def test_rl_refused_when_condition_differs():
    """벽 높이 같은 조건이 정책이 배운 때와 다르면 담금질로 넘어가고 이유가 남는다."""
    from paving_flatten.plan_sweep import check_search
    assert check_search(dict(PARAMS, flat_robust_search='rl')) == ('rl', '')
    c = dict(PARAMS, flat_robust_search='rl', flat_wall_top_z=25.0, flat_anneal_iters=1000)
    how, why = check_search(c)
    assert how == 'anneal' and '다시 배워야' in why
    sw, info = build_sweeps(sp.probe_xs(c), [14.0 + (i % 5) for i in range(len(sp.probe_xs(c)))], 16.0, c)
    assert sw and info['robust']['search'] == 'anneal' and '다시 배워야' in info['robust']['search_error']


def test_unknown_search_refused_before_start():
    assert 'flat_robust_search' in sp.check_start(dict(PARAMS, action='flatten', flat_robust_search='xx'))
