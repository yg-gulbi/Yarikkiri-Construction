"""roller_map 순서 시험 (가짜 로봇). 핵심: 어떤 끝(정상·부호 반대·힘 한계·Ctrl+C)이든 힘제어 → 순응제어 순서로 해제."""
import pytest

from paving_flatten import roller_map as rm
from paving_flatten import roller_profile as rp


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
             vel=5.0, vel_down=1.0, vel_move=40.0, x_end=440.0, lanes=[0.0], repeat=1, hold_s=0.5,
             x_min=392.0, x_max=638.0, stop_n=1.0, n_stop=3, air_mm=2.0, force_max_n=20.0, sink_mm=4.0, lift_mm=3.0,
             floor_z=6.2, floor_margin=1.0, gap_s=0.1, gap_abort_s=5.0)
    c.update(kw)
    return c


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(rm.time, 'sleep', lambda s: None)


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
    lim = dict(fmax=20, sink=4, lift=3, z_low=7.2)
    assert rp.guard(12.0, 1.0, 12.0, lim) is None
    assert rp.guard(15.5, 1.0, 12.0, lim).startswith('lift')
    assert rp.guard(7.0, 1.0, 9.0, lim).startswith('z_low')
    assert rp.guard(12.0, 25.0, 12.0, lim).startswith('force')
    assert rp.bin_profile([1.04, 0.96, 2.2], [1.0, 3.0, 5.0]) == [dict(x=1.0, z=2.0, n=2), dict(x=2.0, z=5.0, n=1)]
