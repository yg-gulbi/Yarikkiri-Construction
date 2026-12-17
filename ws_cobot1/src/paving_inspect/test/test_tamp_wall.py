"""다짐판 첫·끝 자리 벽 감지 (12-17). 벽이 있는 X 를 정해 둔 가짜 두산 API 로 확인."""
import os

import pytest
import yaml

from paving_common.fake_robot import FakeRobotIO
from paving_common.geometry import Workspace
from paving_inspect import tamp_flat as tf

CFG = os.path.join(os.path.dirname(__file__), '..', 'config', 'tamp_flat.yaml')
ORI = [0, 180, 0]


class Dr:
    DR_BASE, DR_MV_MOD_ABS = 0, 0

    def __init__(self, robot, walls):
        self.r, self.walls, self.goal, self.compliant, self.max_f = robot, walls, None, 0, 0.0

    def set_ref_coord(self, r):
        pass

    def task_compliance_ctrl(self, s):
        self.compliant += 1

    def release_compliance_ctrl(self):
        self.compliant -= 1

    def amovel(self, pos, **kw):
        self.cmd, self.goal = self.r.pos[0], pos
        return 0

    def get_tool_force(self, ref):
        f = 0.0
        if self.goal is not None:                        # 부를 때마다 명령 위치 0.1 mm 전진, 벽에서 3 N/mm
            d = 1 if self.goal[0] > self.cmd else -1
            if abs(self.goal[0] - self.cmd) > 0.1:
                self.cmd += 0.1 * d
            wall = self.walls[0 if d < 0 else 1]
            past = max(0.0, (self.cmd - wall) * d)
            self.r.pos[0] = self.cmd - past * d
            f = past * 3.0
            self.max_f = max(self.max_f, f)
        return [f, 0.0, 0.0]

    def check_motion(self):
        return 2 if self.goal and abs(self.goal[0] - self.cmd) > 0.1 else 0


class Robot(FakeRobotIO):
    def __init__(self, walls, bed=-25.0):
        super().__init__(Workspace((-800, 800), (-800, 800), (-55, 600)), lambda x, y: bed + 31.2)
        self.dr = Dr(self, walls)

    def posx(self, *a):
        return list(a)

    def _move_stop(self):
        self.dr.goal = None


def cfg():
    with open(CFG, encoding='utf-8') as f:
        c = yaml.safe_load(f)
    c['wall_sense'].update(settle_s=0.0, poll_s=0.0)
    return c


def spot(robot, sgn):
    c = cfg()
    xs = tf.spot_xs(c['wall_x'], c['wall_margin_mm'], c['step_mm'])
    wall_c = c['wall_x'][0 if sgn < 0 else 1] - sgn * 35.0
    return tf.wall_spot(robot, xs[0 if sgn < 0 else -1], -118.15, ORI, wall_c, sgn, c, 30.7, -4.3, 31.2)


@pytest.mark.parametrize('sgn,walls,want', [
    (-1, (389.6, 624.4), 390.1), (-1, (387.6, 624.4), 388.1), (-1, (391.0, 624.4), 391.5),
    (1, (389.6, 624.4), 623.9), (1, (389.6, 626.4), 625.9)])
def test_aligns_to_sensed_wall(sgn, walls, want):
    r = Robot(walls)
    assert spot(r, sgn) == pytest.approx(want, abs=0.02)
    assert r.dr.compliant == 0 and r.dr.max_f < 8.0
    assert r.pos[2] == 30.7                              # 끝나면 측정 시작 높이
    assert r.log[-1][1][0] == r.log[-2][1][0]            # 수직으로만 올라옴


@pytest.mark.parametrize('sgn,walls', [(-1, (393.0, 624.4)), (-1, (300.0, 624.4)), (1, (389.6, 620.0)), (1, (389.6, 700.0))])
def test_pile_or_no_wall_uses_configured_spot(sgn, walls):
    r = Robot(walls)
    assert spot(r, sgn) == (390.6 if sgn < 0 else 623.4)
    assert r.dr.compliant == 0 and r.dr.goal is None
    assert 386.0 <= min(e[1][0] for e in r.log if e[0] == 'movel')
    assert max(e[1][0] for e in r.log if e[0] == 'movel') <= 628.0


def test_high_gravel_skips_sensing():
    r = Robot((389.6, 624.4), bed=-16.0)
    assert spot(r, -1) == 390.6 and r.dr.goal is None and not any(e[0] == 'movel' for e in r.log)


def test_force_read_failure_stops_and_falls_back():
    r = Robot((389.6, 624.4))
    n, real = [0], r.dr.get_tool_force

    def bad(ref):
        n[0] += 1
        return -1 if n[0] > 5 else real(ref)
    r.dr.get_tool_force = bad
    assert spot(r, -1) == 390.6 and r.dr.goal is None and r.dr.compliant == 0


def test_run_senses_only_end_spots(monkeypatch):
    calls = []
    monkeypatch.setattr(tf, 'wall_spot', lambda robot, x, *a, **k: calls.append(a[3]) or x)
    monkeypatch.setattr(tf, 'tap_plate', lambda *a, **k: tf.TapResult(True, 5, 10.0))
    rows = tf.run_tamp_flat(Robot((389.6, 624.4)), cfg(), ['upper', 'lower'])
    assert len(rows) == 12 and calls == [-1, 1, -1, 1]
