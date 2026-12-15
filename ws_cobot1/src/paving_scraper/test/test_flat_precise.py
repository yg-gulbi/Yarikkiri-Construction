"""정밀 모드 로봇 동작 (flat_precise) — 가짜 로봇으로 재기·쓸기 판정 확인. 로봇·ROS 없이 돈다."""
import pytest

from paving_scraper import flat_precise as fpr
from paving_scraper.flat_precise import PRECISE_PARAMS, ForceLimit, Precise


class FakeRobot:
    """amovel 목표로 호출마다 step mm 씩 다가간다. 모래 윗면(surface(x)) 아래로 들어가면 Fz 가 k N/mm 로 오른다."""

    def __init__(self, surface, k=2.0, step=0.02, fx_drag=0.0):
        self.pos = [654.0, -117.7, 94.2, 8.5, -179.0, 8.8]
        self.target, self.surface, self.k, self.step, self.fx_drag = None, surface, k, step, fx_drag
        self.stopped = 0

    def _advance(self):
        if self.target is None:
            return
        d = [t - c for t, c in zip(self.target[:3], self.pos[:3])]
        n = sum(v * v for v in d) ** 0.5
        if n <= self.step:
            self.pos[:3] = list(self.target[:3])
            self.target = None
        else:
            self.pos[:3] = [c + v / n * self.step for c, v in zip(self.pos[:3], d)]

    def api(self):
        r = self

        def get_tool_force(ref):
            pen = max(0.0, r.surface(r.pos[0]) - r.pos[2])
            return [r.fx_drag if r.target else 0.0, 0.0, r.k * pen, 0.0, 0.0, 0.0]

        def get_current_posx(ref):
            r._advance()
            return list(r.pos), 0

        def check_motion():
            r._advance()   # 실제 로봇은 혼자 움직이므로 동작 확인 때도 진행
            return 0 if r.target is None else 2

        return {"amovel": lambda pos, **kw: setattr(r, "target", list(pos)),
                "check_motion": check_motion,
                "get_tool_force": get_tool_force, "get_current_posx": get_current_posx,
                "posx": lambda v: list(v), "DR_BASE": 0, "DR_MV_MOD_ABS": 0}

    def line(self, pos, vel, what, allow_cancel=True):
        self.pos = list(pos)

    def stop(self):
        self.stopped += 1
        self.target = None


class Log:
    def info(self, m):
        pass


def make(robot, **over):
    p = dict(PRECISE_PARAMS, prec_tare_s=0.0, **over)
    return Precise(p, robot.api(), robot.line, lambda: None, lambda **kw: None, robot.stop, Log())


def test_probe_finds_surface():
    r = FakeRobot(lambda x: 80.0)
    pt = make(r).probe_point(600.0, -117.7, 94.2, 75.2, [8.5, -179.0, 8.8])
    assert pt["stop_reason"] == "stop_n" and abs(pt["z_contact"] - 80.0) < 0.3 and r.stopped == 1


def test_probe_empty_spot_reaches_floor():
    r = FakeRobot(lambda x: 70.0)          # 하한 75.2 보다 낮음 = 닿지 않음
    pt = make(r).probe_point(600.0, -117.7, 94.2, 75.2, [8.5, -179.0, 8.8])
    assert pt["stop_reason"] == "floor" and pt["z_contact"] is None


def test_probe_force_limit_raises():
    r = FakeRobot(lambda x: 80.0, k=200.0)  # 단단함: 0.15 mm 만에 30 N
    with pytest.raises(ForceLimit):
        make(r, prec_n_stop=1000).probe_point(600.0, -117.7, 94.2, 75.2, [8.5, -179.0, 8.8])


def test_sweep_runs_and_checks_range():
    r = FakeRobot(lambda x: 0.0, step=1.0)
    done = []
    pr = make(r)
    pr.sweep([dict(x0=654.0, x1=400.0, z=80.0, label="a")], -117.7, 74.2, [8.5, -179.0, 8.8], "아래",
             lambda k, dur: done.append((k, dur)))
    assert done[0][0] == 1 and done[0][1] == pytest.approx(25.4) and done[-1] == (1, None) and r.pos[0] == 400.0
    with pytest.raises(RuntimeError):         # 진입 높이(89.2) 이상은 거부
        pr.sweep([dict(x0=654.0, x1=400.0, z=89.5, label="b")], -117.7, 74.2, [8.5, -179.0, 8.8], "아래", lambda k, d: None)


def test_sweep_force_limit_stops():
    r = FakeRobot(lambda x: 0.0, step=1.0, fx_drag=40.0)
    with pytest.raises(ForceLimit):
        make(r).sweep([dict(x0=654.0, x1=400.0, z=80.0, label="a")], -117.7, 74.2, [8.5, -179.0, 8.8], "아래",
                      lambda k, d: None)
    assert r.stopped >= 1


def test_run_area_measures_plans_sweeps(monkeypatch):
    monkeypatch.setattr(fpr.fp, "PLAN_DEFAULTS", dict(fpr.fp.PLAN_DEFAULTS, flat_xs=[600.0, 500.0, 400.0]))
    r = FakeRobot(lambda x: 79.0 + (x - 361.0) / 100.0, step=0.05)
    res = make(r, prec_robust_iters=50).run_area(-117.7, 74.2, [8.5, -179.0, 8.8], "아래쪽 인도", lambda k, d: None)
    assert res["before"]["n"] == 5 and res["plan"]["sweeps"] and res["after"]["n"] == 5
