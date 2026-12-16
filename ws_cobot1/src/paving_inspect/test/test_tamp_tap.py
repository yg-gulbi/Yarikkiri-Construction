"""다짐판 두드리기 시험 노드 (tamp_tap) 로봇 없이 시험. tamp_tap 을 폐기하면 이 파일도 지운다."""
import os
from types import SimpleNamespace

import pytest
import yaml

from paving_common.fake_robot import FakeRobotIO
from paving_common.geometry import Workspace
from paving_inspect.tamp_flat import TampAbort
from paving_inspect.tamp_tap import run_tamp_tap, tap_soft

CFG_PATH = os.path.join(os.path.dirname(__file__), '..', 'config', 'tamp_tap.yaml')
WS = Workspace((-800, 800), (-800, 800), (-55, 600))


def cfg():
    with open(CFG_PATH, encoding='utf-8') as f:
        c = yaml.safe_load(f)
    c['probe']['settle_s'] = 0.0
    return c


def surface_with_sink(level=-24.0, off=31.2):
    z = {}

    def surface(x, y):
        return z.get((round(x, 2), round(y, 2)), level) + off

    def on_tap(x, y, n):
        k = (round(x, 2), round(y, 2))
        z[k] = z.get(k, level) - 1.0
    return surface, on_tap


class FakeDR:
    """amovel 뒤 check_motion 이 busy 2번 후 idle. forces: get_tool_force 호출 순서대로 Fz (끝나면 마지막 값)."""
    DR_BASE, DR_MV_MOD_ABS = 0, 0

    def __init__(self, forces=(0.0,), movel_ret=None):
        self.forces, self.i = list(forces), 0
        self.left = 0
        self.movel_ret = movel_ret or {}
        self.n_amovel = self.n_movel = 0
        self.compliance = False

    def set_ref_coord(self, r):
        pass

    def task_compliance_ctrl(self, s):
        self.compliance = True

    def release_compliance_ctrl(self):
        self.compliance = False

    def get_tool_force(self, ref):
        f = self.forces[min(self.i, len(self.forces) - 1)]
        self.i += 1
        return [0, 0, f]

    def amovel(self, pos, **kw):
        self.n_amovel += 1
        self.left = 2
        return 0

    def check_motion(self):
        if self.left > 0:
            self.left -= 1
            return 2
        return 0

    def movel(self, pos, **kw):
        self.n_movel += 1
        return self.movel_ret.get(self.n_movel, 0)


def real_like(dr):
    log = []
    r = SimpleNamespace(dr=dr, ws=WS, posx=lambda *p: list(p), log=log)
    r.movel = lambda pos, v, a: log.append(('movel', tuple(pos)))
    r._move_stop = lambda: log.append(('stop',))
    return r


T = {'count': 5, 'lift_mm': 10.0, 'depth_mm': 3.0, 'vel': 50.0, 'acc': 1000.0, 'max_force_n': 45.0,
     'abort_force_n': 60.0, 'settle_s': 0.0, 'poll_s': 0.0}


def test_yaml_is_soft_and_separate():
    c = cfg()
    assert c['tap']['max_force_n'] <= 45.0 and c['tap']['abort_force_n'] <= 60.0
    assert 'tamp_tap' in c['log_dir'] and 'press' not in c


def test_normal_five_taps():
    dr = FakeDR()
    res = tap_soft(real_like(dr), 400.0, 150.0, 5.0, [0, 180, 0], T, -10.0)
    assert res.ok and res.taps == 5 and dr.n_amovel == 5 and not dr.compliance


def test_over_limit_sends_no_stop_and_continues():
    dr = FakeDR(forces=[0.0, 50.0, 0.0])       # 첫 타격 50 N: 상한 45 넘음
    r = real_like(dr)
    res = tap_soft(r, 400.0, 150.0, 5.0, [0, 180, 0], T, -10.0)
    assert res.ok and res.taps == 5 and res.over_force == 1 and res.peak_force == 50.0
    assert ('stop',) not in r.log                # 정지 명령 안 보냄


def test_abort_sends_stop():
    dr = FakeDR(forces=[0.0, 65.0])
    r = real_like(dr)
    res = tap_soft(r, 400.0, 150.0, 5.0, [0, 180, 0], T, -10.0)
    assert not res.ok and res.reason == 'abort_force' and ('stop',) in r.log


def test_robot_stop_does_not_move_further():
    dr = FakeDR(movel_ret={2: -1})
    r = real_like(dr)
    res = tap_soft(r, 400.0, 150.0, 5.0, [0, 180, 0], T, -10.0)
    assert not res.ok and res.reason.startswith('move_fail(tap 2') and dr.n_amovel == 2
    assert len([e for e in r.log if e[0] == 'movel']) == 1 and not dr.compliance


def test_full_run_with_fake_robot():
    s, on_tap = surface_with_sink()
    robot = FakeRobotIO(WS, s, on_tap=on_tap)
    rows = run_tamp_tap(robot, cfg(), ['upper'])
    assert len(rows) == 6 and all(r['method'] == 'tap_soft' and r['settle_mm'] == 1.0 for r in rows)
    assert [e[1] for e in robot.log if e[0] == 'gripper'] == ['open', 'close', 'open', 'close']


def test_too_high_aborts_and_returns_plate():
    s, on_tap = surface_with_sink(level=0.0)
    robot = FakeRobotIO(WS, s, on_tap=on_tap)
    with pytest.raises(TampAbort):
        run_tamp_tap(robot, cfg(), ['upper'])
    assert [e[1] for e in robot.log if e[0] == 'gripper'][-1] == 'close'
