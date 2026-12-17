"""정밀 모드 로봇 동작 (flat_precise) — 가짜 로봇으로 재기·쓸기 판정 확인. 로봇·ROS 없이 돈다."""
import pytest

from paving_scraper import flat_precise as fpr
from paving_scraper.flat_precise import PRECISE_PARAMS, ForceLimit, Precise
from paving_scraper.flat_plan import PLAN_DEFAULTS


class FakeRobot:
    """amovel 목표로 호출마다 step mm 씩 다가간다. 모래 윗면(surface(x)) 아래로 들어가면 Fz 가 k N/mm 로 오른다.
    air(z): 모래와 상관없이 공중에서 더해지는 Fz (천천히 변하는 힘 시험용)."""

    def __init__(self, surface, k=2.0, step=0.02, fx_drag=0.0, air=None):
        self.pos = [654.0, -117.7, 94.2, 8.5, -179.0, 8.8]
        self.target, self.surface, self.k, self.step, self.fx_drag = None, surface, k, step, fx_drag
        self.air = air or (lambda z: 0.0)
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
            return [r.fx_drag if r.target else 0.0, 0.0, r.k * pen + r.air(r.pos[2]), 0.0, 0.0, 0.0]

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


# ===== 12-17 flat 브랜치(feat/part1-flatten-v2-scraper-integration-anneal 2ce046e)와 같게 =====
#   시험 계획: docs/parts/flatten/정밀모드_flat맞춤_2026-12-17.md (UT-PF-01 ~ 04, ST-PF-01)

ORI = [PRECISE_PARAMS["prec_pick_a"], PRECISE_PARAMS["prec_pick_b"], PRECISE_PARAMS["prec_pick_c"]]
# flat 브랜치 날끝 = GripperDA_v1 + d·공구 축 z, d = 275.3 − 280 (tool_frame), 공구 축 z = cos B (긁는 자세 B 179.02°) → 약 +4.70
TIP_D = (275.3 - 280.0) * __import__("math").cos(__import__("math").radians(PRECISE_PARAMS["prec_pick_b"]))
BRANCH_TIP = dict(floor=6.2, probe=26.2, entry=21.2, wall=21.2, probe_low=7.2, sweep_low=8.2)   # flat 브랜치 params (날끝 z)


@pytest.mark.parametrize("key", ["prec_floor_z", "upper_prec_floor_z"])
def test_heights_match_flat_branch(key):
    """UT-PF-01: 바닥과 바닥에서 재는 높이가 flat 브랜치 날끝 값 − 4.70 (12-17 사용자: 2.62 는 버리고 판단대로)."""
    P = PRECISE_PARAMS
    fz = P[key]
    c = fpr.fp.flat_config(fz, start_dz=P["prec_entry_dz"])
    got = dict(floor=fz, probe=fz + P["prec_probe_dz"], entry=c["start_z"], wall=c["flat_wall_top_z"],
               probe_low=fz + P["prec_floor_margin"], sweep_low=c["floor_z"] + c["floor_margin"])
    for k, tip in BRANCH_TIP.items():
        assert got[k] == pytest.approx(tip - TIP_D, abs=0.01), k


Z = [26.0 - 0.01 * i for i in range(1001)]   # flat 브랜치 test_surface_rising 과 같은 입력 (26 → 16)


def test_rising_drift_is_not_contact():
    """UT-PF-02 (1/3): 6 mm 동안 1.2 N 까지 천천히 늘고 그대로 → 닿음 아님."""
    f = [1.2 * min(1.0, i / 600) for i in range(1001)]
    assert not fpr.rising(Z, f, 0.0, 1.0, 0.4)


def test_rising_sudden_rise_is_contact():
    """UT-PF-02 (2/3)."""
    assert fpr.rising(Z, [0.0] * 1000 + [1.05], 0.0, 1.0, 0.4)


def test_rising_large_force_always_contact():
    """UT-PF-02 (3/3): 기준보다 2·stop_n 크면 천천히 늘었어도 닿음."""
    assert fpr.rising(Z, [2.1 * i / 1000 for i in range(1001)], 0.0, 1.0, 5.0)


def test_probe_ignores_slow_air_drift():
    """UT-PF-03: 공중에서 힘이 0.12 N/mm 로 천천히 늘어도(12-16 184257 x 570 같은 경우) 모래 윗면 80 에서 멈춤.
    고치기 전(공중 기준 + 1 N 만 봄)은 약 84.4 공중에서 멈췄다."""
    r = FakeRobot(lambda x: 80.0, air=lambda z: 0.12 * max(0.0, 94.2 - z))
    pt = make(r).probe_point(600.0, -117.7, 94.2, 75.2, [8.5, -179.0, 8.8])
    assert pt["stop_reason"] == "stop_n" and abs(pt["z_contact"] - 80.0) < 0.3


def test_sweep_drags_at_chosen_speed():
    """UT-PF-04: 쓸기 이동은 30 mm/s (12-18 사용자 결정. 그 전에는 flat 브랜치 vel_drag 10)."""
    r = FakeRobot(lambda x: 0.0, step=1.0)
    api, vels = r.api(), []
    am = api["amovel"]
    api["amovel"] = lambda pos, **kw: (vels.append((list(pos), kw["vel"])), am(pos, **kw))
    pr = Precise(dict(PRECISE_PARAMS, prec_tare_s=0.0), api, r.line, lambda: None, lambda **kw: None, r.stop, Log())
    pr.sweep([dict(x0=654.0, x1=400.0, z=80.0, label="a")], -117.7, 74.2, [8.5, -179.0, 8.8], "아래", lambda k, d: None)
    assert [v for pos, v in vels if pos[0] == 400.0] == [30.0]


# flat 브랜치 12-17 21:36 실측 아래쪽 인도 (20261217_213604_s04_surf, 날끝 z, x 652 → 362). 450 은 빈 곳(바닥 + 1)
BRANCH_2136 = {652: 16.66, 640: 14.76, 630: 11.30, 620: 9.79, 610: 9.69, 600: 14.23, 590: 15.20, 580: 18.28, 570: 16.92,
               560: 12.52, 550: 11.34, 540: 8.48, 530: 10.61, 520: 12.14, 510: 14.94, 500: 16.80, 490: 18.01, 480: 16.16,
               470: 13.31, 460: 9.51, 450: 6.70, 440: 8.90, 430: 13.85, 420: 18.01, 410: 16.63, 400: 15.10, 390: 14.57,
               380: 10.13, 370: 10.79, 362: 13.82}


def test_run_area_on_flat_branch_surface():
    """ST-PF-01: 기본 설정(바닥 1.50)으로 flat 브랜치가 잰 모래(− 4.70)를 재고 → 계획 → 쓸고 → 다시 잼.
    잰 높이는 브랜치 값 − 4.70 (±0.3), 450 은 빈 곳, 날 z 는 바닥 + 2 ~ 진입 − 1, 쓸기 속도 = prec_drag_vel (12-18 부터 30)."""
    xs = sorted(BRANCH_2136)

    def surface(x):   # 잰 점 사이 직선
        for a, b in zip(xs, xs[1:]):
            if a <= x <= b:
                za, zb = BRANCH_2136[a] - TIP_D, BRANCH_2136[b] - TIP_D
                return za + (zb - za) * (x - a) / (b - a)
        return BRANCH_2136[xs[0] if x < xs[0] else xs[-1]] - TIP_D
    r = FakeRobot(surface)   # 한 걸음 0.02 mm (0.05 면 되짚어 찾은 닿음이 0.3 mm 넘게 깊어짐)
    api, vels = r.api(), []
    am = api["amovel"]
    api["amovel"] = lambda pos, **kw: (vels.append((list(pos), kw["vel"])), am(pos, **kw))
    p = dict(PRECISE_PARAMS, prec_tare_s=0.0, prec_anneal_iters=20000)
    pr = Precise(p, api, r.line, lambda: None, lambda **kw: None, r.stop, Log())
    fz = p["prec_floor_z"]
    res = pr.run_area(p["prec_start_y"], fz, ORI, "아래쪽 인도", lambda k, d: None)
    got = {q["x"]: q for q in res["before_points"]}
    assert len(got) == 30 and res["after"]["n"] == 30
    ends = {652: PLAN_DEFAULTS["flat_far_x"], 362: PLAN_DEFAULTS["flat_end_x"]}   # 양 끝은 지금 끝 x 에서 잼 (그 밖은 끝 값 그대로)
    for x, tip in BRANCH_2136.items():
        if x == 450:
            assert got[x]["stop_reason"] == "floor"
        else:
            assert got[ends.get(x, x)]["z_contact"] == pytest.approx(tip - TIP_D, abs=0.3), x
    sw = res["plan"]["sweeps"]
    assert sw and all(fz + 2.0 <= s["z"] <= fz + p["prec_entry_dz"] - 1.0 for s in sw)
    drags = [v for pos, v in vels if any(abs(pos[0] - s["x1"]) < 1e-6 and abs(pos[2] - s["z"]) < 1e-6 for s in sw)]
    # 어떤 쓸기의 "날 높이로 내림"(prec_z_vel) 위치가 다른 쓸기 끝점과 같을 수 있어 그 속도는 빼고 센다 (12-18, 끝 656/359)
    v = p["prec_drag_vel"]
    assert drags and set(drags) <= {v, p["prec_z_vel"]} and drags.count(v) >= len(sw)
