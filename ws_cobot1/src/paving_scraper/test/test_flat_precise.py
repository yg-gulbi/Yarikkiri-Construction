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

    warning = info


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
    assert done[0][0] == 1 and done[0][1] == pytest.approx(254.0 / PRECISE_PARAMS["prec_drag_vel"]) and done[-1] == (1, None) and r.pos[0] == 400.0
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
    res = make(r, prec_anneal_iters=5000).run_area(-117.7, 74.2, [8.5, -179.0, 8.8], "아래쪽 인도", lambda k, d: None)
    assert res["before"]["n"] == 5 and res["plan"]["sweeps"] and res["after"]["n"] == 5


def test_probe_start_follows_last_height():
    """둘째 점부터 앞 점 + 10 mm 에서 시작 (12-17, 전 6), 갑자기 높은 곳은 다시 재고, 옆 이동은 늘 원래 높이."""
    top = lambda x: 23.0 if 530 <= x <= 550 else 10.0   # 12-17: + 10 에 맞춰 19.5 → 23 (시작 20 보다 높게)    # noqa: E731
    r = FakeRobot(top)
    moves, line, near = [], r.line, []
    r.line = lambda pos, vel, what, allow_cancel=True: (moves.append((list(r.pos), list(pos))), line(pos, vel, what))
    pr = make(r)
    amovel = pr._amovel
    pr._amovel = lambda pos, vel: (near.append(pos[2]) if vel == 20.0 else None, amovel(pos, vel))
    pts = pr.measure([570, 560, 550, 540, 530, 520, 510], 153.0, 5.79, [8.5, -179.0, 8.8], "measure", "위쪽")
    assert all(abs(q["z_contact"] - top(q["x"])) < 0.3 for q in pts) and len(pts) == 7
    assert near[0] == pytest.approx(20.0, abs=0.3) and len(near) == 3   # 560, 550, 510 (더미 위 540~520 은 23 + 10 > 25.79 라 처음부터)
    assert len(moves) == 7 * 2 + 2                                 # x 550 만 한 번 더 잼
    for a, b in moves[1:]:
        if abs(a[0] - b[0]) > 1:
            assert min(a[2], b[2]) == pytest.approx(25.79)


def test_probe_starts_inside_sand_remeasures():
    """앞 점 + 10 mm 가 이미 자갈 속(얕게)이어도 천천히 재는 구간에서 알아채고 다시 잼."""
    r = FakeRobot(lambda x: 21.0 if x < 565 else 10.0)
    pts = make(r).measure([570, 560], 153.0, 5.79, [8.5, -179.0, 8.8], "measure", "위쪽")
    assert abs(pts[1]["z_contact"] - 21.0) < 0.3


def test_cancel_while_planning_does_not_sweep(monkeypatch):
    """계획 계산 중 취소: 60 초를 다 기다리지 않고 그만두고, 한 번도 쓸지 않는다."""
    import time
    monkeypatch.setattr(fpr.fp, "PLAN_DEFAULTS", dict(fpr.fp.PLAN_DEFAULTS, flat_xs=[600.0, 500.0, 400.0]))
    r = FakeRobot(lambda x: 79.0 + (x - 361.0) / 100.0, step=0.05)
    pr, st, swept = make(r, prec_anneal_iters=10**9), {"cancel": False}, []

    class Cancelled(Exception):
        pass

    def gate():
        if st["cancel"]:
            raise Cancelled()

    def poll():
        st["cancel"] = True
        return True
    pr.gate, pr.poll = gate, poll
    pr.sweep = lambda *a: swept.append(1)
    t = time.monotonic()
    with pytest.raises(Cancelled):
        pr.run_area(-117.7, 74.2, [8.5, -179.0, 8.8], "아래쪽 인도", lambda k, d: None)
    assert not swept and time.monotonic() - t < 30
