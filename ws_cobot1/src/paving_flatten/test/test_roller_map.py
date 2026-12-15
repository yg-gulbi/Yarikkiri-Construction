"""roller_map 순서 시험 (가짜 로봇). 핵심: 어떤 끝(정상·부호 반대·힘 한계·Ctrl+C)이든 힘제어 → 순응제어 순서로 해제."""
import types

import pytest

from paving_flatten import roller_map as rm
from paving_flatten import roller_profile as rp


CLOCK = [0.0]   # 가짜 시계: read() 한 번 = 0.1 s


class FakeLog:
    def add(self, row):
        pass

    def event(self, lv, m):
        pass

    def set_info(self, **kw):
        pass


class FakeRobot:
    """read() 한 번 = 0.1 s. 바닥 높이 surface(x), 닿으면 Fz = 5 N/mm × 파고든 깊이. 힘제어 중 z 는 목표 힘을 따름."""

    def __init__(self, surface=lambda x: 12.0, lift_when_force=False, bump=None, interrupt_at=None):
        self.p = [450.0, -118.9, 30.0, 0.0, 180.0, 0.0]
        self.target, self.vel = list(self.p), 0.0
        self.surface, self.lift, self.bump, self.interrupt_at = surface, lift_when_force, bump, interrupt_at
        self.calls, self.fd, self.n = [], None, 0

    def wait(self, sec=5.0):
        return []

    wait_force = wait

    def check_tool_tcp(self, tool, tcp):
        return None

    def get_pose(self):
        return list(self.p)

    def move_line(self, pos, vel, acc, wait=True):
        self.target, self.vel = list(pos), vel
        if wait:
            self.p = list(pos)

    def is_moving(self):   # 힘제어 축(z)은 명령 궤적과 달라도 동작은 x·y 로 끝남
        n = 2 if self.fd else 3
        return any(abs(a - b) > 1e-6 for a, b in zip(self.p[:n], self.target[:n]))

    def stop(self, mode=2):
        self.target = list(self.p)
        self.calls.append('stop')
        return True

    def compliance_on(self, stx, ref=0, t=0.2):
        self.calls.append('comp_on')
        return True

    def compliance_off(self):
        self.calls.append('comp_off')
        return True

    def force_on(self, fd, axes, ref=0, t=0.3, mod=0):
        self.calls.append('force_on')
        self.fd = fd
        return True

    def force_off(self, t=0.3):
        self.calls.append('force_off')
        self.fd = None
        return True

    def read(self, timeout=None):
        self.n += 1
        CLOCK[0] += 0.1
        if self.interrupt_at and self.fd and self.n >= self.interrupt_at:
            raise KeyboardInterrupt
        step = self.vel * 0.1
        for i in (0, 1) if self.fd else (0, 1, 2):
            d = self.target[i] - self.p[i]
            self.p[i] += max(-step, min(step, d))
        s = self.surface(self.p[0])
        if self.fd:
            if self.lift:
                self.p[2] += 1.0
            else:
                self.p[2] = s + self.fd[2] / 5.0    # fd z 음수 → 0.2 mm 파고듦
        fz = 5.0 * max(0.0, s - self.p[2])
        if self.bump and self.fd and abs(self.p[0] - self.bump) < 1.0:
            fz = 30.0
        return list(self.p), [0.0, 0.0, fz, 0.0, 0.0, 0.0]


def cfg(**kw):
    c = dict(tool_name='R', tcp_name='T', force_n=1.0, fz_sign=-1.0, stx=[3000, 3000, 500, 200, 200, 200],
             vel=5.0, vel_down=1.0, vel_move=40.0, vel_up=60.0, x_end=440.0, lanes=[0.0], repeat=1, hold_s=0.5,
             x_min=392.0, x_max=638.0, stop_n=1.0, n_stop=3, air_mm=2.0, force_max_n=20.0, sink_mm=4.0, lift_mm=3.0,
             settle_mm=0.05, settle_max_s=10.0, floor_z=6.2, floor_margin=1.0, gap_s=0.1, gap_abort_s=5.0)
    c.update(kw)
    return c


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    def sleep(s):
        CLOCK[0] += s
    monkeypatch.setattr(rm, 'time', types.SimpleNamespace(sleep=sleep, monotonic=lambda: CLOCK[0]))


def released_in_order(calls):
    return calls.index('force_off') > calls.index('force_on') and calls.index('comp_off') > calls.index('force_off')


def test_roll_ok_profile_and_release():
    r = FakeRobot(surface=lambda x: 12.0 + 0.1 * (450 - x))
    res, rows = rm.run(r, FakeLog(), cfg(repeat=2), 'roll', say=lambda m: None)
    assert res == 'ok' and len(rows) == 2 and released_in_order(r.calls)
    row = rows[0]
    assert abs(row['z_contact'] - 12.0) < 0.6 and row['stop'] == 'done' and row['x_reached'] == 440.0
    prof = row['profile']
    assert prof[0]['x'] == 440.0 and abs(prof[0]['z'] - (13.0 - 0.2)) < 0.05   # x 440: 바닥 13.0, 0.2 파고듦


def test_wrong_sign_lifts_and_stops():
    r = FakeRobot(lift_when_force=True)
    res, rows = rm.run(r, FakeLog(), cfg(), 'hold', say=lambda m: None)
    assert res.startswith('error') and 'lift' in res and released_in_order(r.calls)


def test_force_limit_stops_and_releases():
    r = FakeRobot(bump=445.0)
    res, _ = rm.run(r, FakeLog(), cfg(), 'roll', say=lambda m: None)
    assert res.startswith('error') and 'force' in res and released_in_order(r.calls)


def test_ctrl_c_releases():
    r = FakeRobot(interrupt_at=1)   # 힘제어가 켜진 뒤 첫 읽기에서 Ctrl+C
    res, _ = rm.run(r, FakeLog(), cfg(), 'roll', say=lambda m: None)
    assert res == 'user_stop' and released_in_order(r.calls)


def test_x_range_refused_before_moving():
    r = FakeRobot()
    res, _ = rm.run(r, FakeLog(), cfg(x_end=380.0), 'roll', say=lambda m: None)
    assert res.startswith('error') and 'force_on' not in r.calls and 'comp_on' not in r.calls


def test_air_mode_toggles_compliance_only():
    r = FakeRobot()
    res, rows = rm.run(r, FakeLog(), cfg(), 'air', say=lambda m: None)
    assert res == 'ok' and r.calls == ['comp_on', 'comp_off'] and rows[0]['dz_comp'] == 0.0


def test_roll_timeout_when_motion_never_ends():
    r = FakeRobot()
    r.is_moving = lambda: True
    res, _ = rm.run(r, FakeLog(), cfg(vel=50.0), 'roll', say=lambda m: None)   # 예상 0.2 s → 한계 10.4 s
    assert res.startswith('error') and 'timeout' in res and released_in_order(r.calls)


def test_guard_and_bins():
    lim = dict(fmax=20, sink=4, lift=3)
    assert rp.guard(12.0, 1.0, 12.0, lim) is None
    assert rp.guard(15.5, 1.0, 12.0, lim).startswith('lift')
    assert rp.guard(6.0, 1.0, 9.0, lim) is None   # 바닥 한계 없음 (사용자 2026-12-16)
    assert rp.guard(12.0, 25.0, 12.0, lim).startswith('force')
    assert rp.bin_profile([1.04, 0.96, 2.2], [1.0, 3.0, 5.0]) == [dict(x=1.0, z=2.0, n=2), dict(x=2.0, z=5.0, n=1)]


# ---------- 툴 무게·TCP 코드 등록 (2026-12-14) ----------
from paving_flatten.core import tool_tcp_problem  # noqa: E402


class RegRobot(FakeRobot):
    """등록·선택 호출을 기록. fail=True 면 등록 실패."""

    def __init__(self, fail=False, known=(), **kw):
        super().__init__(**kw)
        self.fail, self.sel = fail, ['Sk Weight', 'FLAT PLATE']
        self.known = {'Sk Weight', 'FLAT PLATE', *known}   # 컨트롤러에 이미 있는 이름

    def select(self, tool_name=None, tcp_name=None):
        self.calls.append(('select', tool_name, tcp_name))
        bad = [n for n in (tool_name, tcp_name) if n and n not in self.known]
        if bad:
            return f'선택 실패: {bad}'
        self.sel = [tool_name or self.sel[0], tcp_name or self.sel[1]]
        return None

    def get_tool(self):
        return self.sel[0]

    def get_tcp(self):
        return self.sel[1]

    def register_tool_tcp(self, tool=None, tcp=None):
        self.calls.append(('register', tool and tool['name'], tcp and tcp['name']))
        if self.fail:
            return '툴 등록 실패'
        self.known |= {tool['name'] if tool else None, tcp['name'] if tcp else None}
        self.sel = [tool['name'] if tool else self.sel[0], tcp['name'] if tcp else self.sel[1]]
        return None

    def set_tool(self, name):
        self.sel[0] = name
        return True

    def set_tcp(self, name):
        self.sel[1] = name
        return True


SPEC = dict(tool_name='F1_ROLLER_W', tcp_name='F1_ROLLER', tool_weight_kg=1.2, tool_cog_mm=[0.0, 0.0, 90.0],
            tool_inertia=[0.0] * 6, tcp_pos=[0.0, 0.0, 300.0, 0.0, 0.0, 0.0])


def test_tool_tcp_problem_checks():
    ok_tool = dict(name='F1_A', weight=1.0, cog=[0, 0, 50], inertia=[0] * 6)
    ok_tcp = dict(name='F1_T', pos=[0, 0, 300, 0, 0, 0])
    assert tool_tcp_problem(ok_tool, ok_tcp) is None
    assert '이름' in tool_tcp_problem(dict(ok_tool, name='Sk Weight'), None)      # 팀·기존 항목 덮어쓰기 막음
    assert '이름' in tool_tcp_problem(None, dict(ok_tcp, name='FLAT PLATE'))
    assert '무게' in tool_tcp_problem(dict(ok_tool, weight=7.0), None)
    assert 'cog' in tool_tcp_problem(dict(ok_tool, cog=[0, 0]), None)
    assert 'pos' in tool_tcp_problem(None, dict(ok_tcp, pos=[0, 0, 300]))
    assert 'TCP z' in tool_tcp_problem(None, dict(ok_tcp, pos=[0, 0, 900, 0, 0, 0]))


@pytest.mark.parametrize('mode', ['air', 'hold', 'roll'])
def test_never_selects_or_registers(mode):
    """2026-12-15: 툴·TCP 는 팀 고정값 그대로. 등록 값을 줘도 선택·등록·되돌리기를 하지 않는다."""
    r = RegRobot(known=('F1_ROLLER_W', 'F1_ROLLER'))
    res, _ = rm.run(r, FakeLog(), cfg(register=True, select=True, **SPEC), mode, say=lambda m: None)
    assert res == 'ok' and not [c for c in r.calls if isinstance(c, tuple)] and r.sel == ['Sk Weight', 'FLAT PLATE']


def test_fixed_check_fail_stops_before_motion():
    """실기 TipRobot 의 고정 툴·TCP 검사가 실패하면 움직이기·순응제어 전에 끝난다."""
    from paving_flatten import tool_frame as tf

    class Tip(tf.TipRobot):
        def _read_tcp_flange(self):
            flange = [500.0, -200.0, 400.0, 0.0, 180.0, 0.0]
            return tf.tip_from_tcp(flange, 290.0), flange     # 펜던트 TCP 가 280 이 아님

    log = InfoLog()
    r = FakeRobot()
    res, _ = rm.run(Tip(r, 'roller'), log, cfg(), 'hold', say=lambda m: None)
    assert res.startswith('error') and 'GripperDA_v1' in res and 'comp_on' not in r.calls and r.target == r.p
    assert log.info['fixed_frame']['tcp_offset_mm'][2] == pytest.approx(290.0)


class InfoLog(FakeLog):
    def __init__(self):
        self.info = {}

    def set_info(self, **kw):
        self.info.update(kw)


# ---------- 로그에 관절 각도·B 힘 (2026-12-14) ----------
class RowLog(FakeLog):
    def __init__(self):
        self.rows = []

    def add(self, row):
        self.rows.append(row)


class JointRobot(FakeRobot):
    """read 때마다 last_joint 를 채움 (x 600 근처 IK 자세, 관절 외력 토크는 Fz 2 N 에 해당하는 값)."""
    Q = [-11.76, 38.32, 46.06, 0.21, 96.6, -11.62]

    def read(self, timeout=None):
        out = super().read(timeout)
        import numpy as np
        from paving_flatten import core
        # joint_wrench(τ) 는 τ 에 선형 → 단위 τ 6개로 행렬을 만들어 Fz = 2 N 이 되는 τ 를 푼다
        A = np.array([core.joint_wrench(self.Q, np.eye(6)[i], 307.4) for i in range(6)]).T
        t = np.linalg.solve(A, np.array([0, 0, 2.0, 0, 0, 0]))
        self.last_joint = [*self.Q, *([0.0] * 6), *t]
        return out


def test_log_has_joint_and_b_columns():
    log = RowLog()
    res, _ = rm.run(JointRobot(), log, cfg(), 'air', say=lambda m: None)
    assert res == 'ok' and log.rows and all(len(r) == len(rm.COLS) for r in log.rows)
    row = dict(zip(rm.COLS, log.rows[-1]))
    assert row['q3'] == 46.06 and abs(row['jw_fz'] - 2.0) < 1e-3 and abs(row['jw_fx']) < 1e-3


def test_log_blank_when_no_joint():
    log = RowLog()
    res, _ = rm.run(FakeRobot(), log, cfg(), 'air', say=lambda m: None)
    row = dict(zip(rm.COLS, log.rows[-1]))
    assert res == 'ok' and len(log.rows[-1]) == len(rm.COLS) and row['q1'] == '' and row['jw_fz'] == ''


# ---------- ROLL-1c 공중 굴리기 (2026-12-14) ----------
from paving_flatten import roller_profile as rp  # noqa: E402


class StepRobot(FakeRobot):
    """공중에서 A Fz 가 x < 565 에서 +3 N (관절3 계단 흉내). hit_x 근처면 30 N (부딪힘), stop_at 번째 읽기에서 Ctrl+C."""

    def __init__(self, hit_x=None, stop_at=None, z=30.0):
        super().__init__()
        self.p[0], self.p[2] = 600.0, z
        self.target = list(self.p)
        self.hit_x, self.stop_at = hit_x, stop_at

    def read(self, timeout=None):
        pose, ext = super().read(timeout)
        if self.stop_at and self.n >= self.stop_at:
            raise KeyboardInterrupt
        ext[2] = 3.0 if pose[0] < 565 else 0.0
        if self.hit_x and abs(pose[0] - self.hit_x) < 1.0:
            ext[2] = 30.0
        return pose, ext


def test_step_size():
    xs = [600 - i for i in range(71)]
    assert rp.step_size(xs, [3.0 if x < 565 else 0.0 for x in xs]) == 3.0
    assert rp.step_size(xs[:10], [0.0] * 10) is None   # 계단 뒤 구간 없음


def test_air_roll_ok():
    r = StepRobot()
    res, rows = rm.run(r, FakeLog(), cfg(air_x_from=600.0, air_x_to=530.0, air_repeat=2, air_clear_mm=10.0,
                                         tcp_mm=307.4), 'air_roll', say=lambda m: None)
    assert res == 'ok' and len(rows) == 4 and all(w['stop'] == 'done' for w in rows)
    assert all(w['step_a'] == 3.0 and w['step_b'] is None for w in rows)
    assert 'comp_on' not in r.calls and 'force_on' not in r.calls and abs(r.p[0] - 600.0) < 1e-6 and r.p[2] == 30.0


def test_air_roll_rejects_low_start_and_range():
    c = dict(air_x_from=600.0, air_x_to=530.0, air_repeat=1, air_clear_mm=10.0, tcp_mm=307.4)
    res, _ = rm.run(StepRobot(z=15.0), FakeLog(), cfg(**c), 'air_roll', say=lambda m: None)
    assert res.startswith('error') and '낮음' in res
    res, _ = rm.run(StepRobot(), FakeLog(), cfg(**dict(c, air_x_to=380.0)), 'air_roll', say=lambda m: None)
    assert res.startswith('error') and '안이어야' in res


def test_air_roll_hit_and_ctrl_c_go_up():
    c = dict(air_x_from=600.0, air_x_to=530.0, air_repeat=1, air_clear_mm=10.0, tcp_mm=307.4)
    r = StepRobot(hit_x=560.0)
    res, _ = rm.run(r, FakeLog(), cfg(**c), 'air_roll', say=lambda m: None)
    assert res.startswith('error') and 'force' in res and 'stop' in r.calls and r.p[2] >= 30.0
    r = StepRobot(stop_at=40)
    res, _ = rm.run(r, FakeLog(), cfg(**c), 'air_roll', say=lambda m: None)
    assert res == 'user_stop' and r.p[2] >= 30.0


# ---------- 힘 보정·상대값 방식 (2026-12-15) ----------
class ModRobot(FakeRobot):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.mods, self.moves = [], []

    def force_on(self, fd, axes, ref=0, t=0.3, mod=0):
        self.mods.append((list(fd), mod, self.p[2]))
        return super().force_on(fd, axes, ref, t, mod)

    def move_line(self, pos, vel, acc, wait=True):
        self.moves.append(list(pos))
        return super().move_line(pos, vel, acc, wait)


def test_force_bias_added_abs_default():
    r = ModRobot()
    res, _ = rm.run(r, FakeLog(), cfg(force_n=2.0, force_bias_n=0.7), 'hold', say=lambda m: None)
    fd, mod, _ = r.mods[0]
    assert res == 'ok' and fd[2] == pytest.approx(-2.7) and mod == 0


def test_rel_mode_engages_in_air_above_contact():
    r = ModRobot()
    res, rows = rm.run(r, FakeLog(), cfg(force_mode='rel'), 'hold', say=lambda m: None)
    fd, mod, z_on = r.mods[0]
    z_c = rows[0]['z_contact']
    assert res == 'ok' and mod == 1 and fd[2] == pytest.approx(-1.0)
    assert z_on == pytest.approx(z_c + 2.0, abs=0.05)                 # 닿은 z + air_mm 공중에서 켬
    assert any(abs(m[2] - (z_c + 2.0)) < 0.05 for m in r.moves)


# ---------- 닿음 판정 0점·출발 대기 (2026-12-15) ----------
class DriftRobot(FakeRobot):
    """내려가기 시작하면 닿지 않아도 Fz 가 drift N 올라간다. 힘제어를 켜면 z 가 sink_v mm/s 로 천천히 내려간다."""

    def __init__(self, drift=1.6, sink_v=None, **kw):
        super().__init__(**kw)
        self.drift, self.sink_v, self.up, self.z_start = drift, sink_v, 0.0, None

    def force_on(self, *a, **kw):
        self.z_force = self.p[2]
        return super().force_on(*a, **kw)

    def move_line(self, pos, vel, acc, wait=True):
        if self.fd and self.z_start is None:
            self.z_start = self.p[2]   # 굴리기 출발 순간의 z
        super().move_line(pos, vel, acc, wait)

    def read(self, timeout=None):
        pose, ext = super().read(timeout)
        if self.fd and self.sink_v:
            self.z_force = max(pose[2], self.z_force - self.sink_v * 0.1)
            pose[2] = self.p[2] = self.z_force
        moving = not self.fd and self.p[2] > self.target[2] + 1e-6
        self.up = min(self.drift, self.up + self.drift / 8) if moving else 0.0   # 0.8 s 에 걸쳐 올라감
        ext[2] += self.up
        return pose, ext


def test_moving_drift_is_not_contact():
    r = DriftRobot(drift=1.6)   # 정지 0점만 쓰면 1.5 N 기준을 공중에서 넘는다
    res, rows = rm.run(r, FakeLog(), cfg(stop_n=1.5, repeat=3), 'roll', say=lambda m: None)
    assert res == 'ok' and len(rows) == 3 and all(abs(x['z_contact'] - 12.0) < 0.6 for x in rows)


def test_contact_before_rezero_is_caught():
    r = DriftRobot(drift=0.0, surface=lambda x: 29.7)   # 시작 30.0: 0점을 다시 잡기 전(1 s)에 닿음
    res, rows = rm.run(r, FakeLog(), cfg(stop_n=1.5), 'roll', say=lambda m: None)
    assert rows and rows[0]['z_contact'] > 28.0


def test_waits_until_settled_before_rolling():
    r = DriftRobot(drift=0.0, sink_v=0.5)
    res, rows = rm.run(r, FakeLog(), cfg(force_mode='rel'), 'roll', say=lambda m: None)
    assert res == 'ok' and abs(r.z_start - 11.8) < 0.05   # 바닥 12.0 − 0.2 까지 내려간 뒤 출발


def test_not_settled_stops_without_rolling():
    r = DriftRobot(drift=0.0, sink_v=0.15)   # 10 s 안에 다 못 내려감
    res, _ = rm.run(r, FakeLog(), cfg(force_mode='rel'), 'roll', say=lambda m: None)
    assert 'not_settled' in res and r.z_start is None and released_in_order(r.calls)


def test_lane_end_lifts_straight_then_returns():
    """줄 끝에서 그 자리(x 440) 수직으로 뺀 뒤에만 시작 x 로 돌아온다 (비스듬히 나오면 모래를 스침)."""
    r = ModRobot()
    res, _ = rm.run(r, FakeLog(), cfg(force_mode='rel'), 'roll', say=lambda m: None)
    z_top = r.moves[0][2]
    i = next(k for k, m in enumerate(r.moves) if abs(m[0] - 440.0) < 0.5 and m[2] == z_top)
    assert res == 'ok' and r.moves[i + 1][0] == r.moves[0][0] and r.moves[i + 1][2] == z_top


def test_press_n_follows_fake_force_table(monkeypatch):
    """press_n: x FORCE_STEP_MM 마다 멈춘 채 지시 힘 = 누를 힘 + 그 자리의 가짜 힘, 항상 절대값 힘제어, 공중에서 켬."""
    monkeypatch.setattr(rm, "FORCE_STEP_MM", 10.0)   # 시험 줄이 30 mm 라 여러 번 바뀌도록
    table = [[450.0, 1.0], [440.0, 2.0]]
    r = ModRobot()
    moving = []
    on = r.force_on
    r.force_on = lambda *a, **k: (moving.append(r.is_moving()), on(*a, **k))[1]
    res, rows = rm.run(r, FakeLog(), cfg(press_n=1.5, fake_fz=table, force_n=9.0, force_mode='rel', x_end=420.0), 'roll', say=lambda m: None)
    assert res == 'ok' and released_in_order(r.calls)
    assert all(mod == 0 for _, mod, _ in r.mods) and r.mods[0][2] > rows[0]['z_contact'] + 1.0
    cmd = rows[0]['force_cmd']
    assert [round(x) for x, *_ in cmd] == [450, 440, 430] and all(ok for *_, ok in cmd) and not any(moving)
    assert rows[0]['stop'] == 'done' and rows[0]['x_reached'] == pytest.approx(420.0, abs=0.1)
    assert all(n == pytest.approx(1.5 + rp.interp(table, x), abs=0.02) for x, n, _ in cmd)
    assert max(n for _, n, _ in cmd) == pytest.approx(3.5) and [f[0][2] for f in r.mods[1:]] == pytest.approx([-n for _, n, _ in cmd], abs=0.01)


def test_fake_force_table_covers_lane():
    from paving_flatten.params import PARAMS, ROLL_FAKE_FZ as t
    assert not any(isinstance(v, list) and v and isinstance(v[0], list) for v in PARAMS.values())   # PARAMS 는 모두 ROS 파라미터로 선언됨 (이중 목록 불가)
    assert min(x for x, _ in t) <= 400 and max(x for x, _ in t) >= 560 and all(1.0 < f < 2.0 for _, f in t)


def test_press_n_stop_count_fixed():
    """실기 줄 570 → 395: 시작 x 가 조금 달라도 힘은 늘 6번. press_n 이 없으면 나누지 않음."""
    for x0 in (569.9, 570.0, 570.4):
        r = FakeRobot()
        r.p[0] = x0
        assert len(rm.Session(r, FakeLog(), cfg(press_n=1.5)).stops(395.0)) == 6
        assert rm.Session(r, FakeLog(), cfg()).stops(395.0) == [395.0]


def test_press_n_stuck_midway_aborts():
    """구간 중간에서 멈춰 버리면 완료로 보지 않고 중단 + 힘제어 해제."""
    class Stuck(ModRobot):
        def read(self, timeout=None):
            if self.fd and self.p[0] < 435.0:
                self.target[0] = self.p[0]
            return super().read(timeout)
    r = Stuck()
    r.p[0] = 450.0
    res, rows = rm.run(r, FakeLog(), cfg(press_n=1.5, fake_fz=[[450.0, 1.0], [400.0, 1.0]], x_end=395.0), 'roll', say=lambda m: None)
    assert 'stopped' in res and released_in_order(r.calls)
