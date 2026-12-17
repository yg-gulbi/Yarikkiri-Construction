"""실시간 롤러 (roller_rt) 시험: 지연·가짜 힘·잡음이 있는 가짜 로봇과 모래."""
import math
import random
import types

import pytest

from paving_flatten import roller_map as rm
from paving_flatten import roller_rt as rt
from test_roller_map import FakeLog, cfg

CLOCK = [0.0]


class Sand:
    """read() 한 번 = 2 ms. 속도 명령은 delay s 늦게, tau 로 따라감. 힘 = k × 파고든 깊이 + 가짜 힘(움직일 때, 시간에 따라 변함) + 잡음."""

    def __init__(self, surface, k=3.0, delay=0.08, fake=1.4, drift=0.0, noise=0.1, tilt=0.0, shake_frame=False, cut=None, mu=0.15, fx_err=0.0):
        self.p = [570.0, -118.5, 40.0, 0.0, 180.0, 0.0]
        self.surface, self.k, self.delay, self.fake, self.drift, self.noise = surface, k, delay, fake, drift, noise
        self.swap, self.cut, self.gap_end, self.fault = shake_frame, cut, 0.0, False
        self.mu, self.fx_err = mu, fx_err                # 평지에서도 앞에서 미는 비율, 닿았을 때만 생기는 Fx 오차 N
        self.q, self.cmd, self.v, self.t_cmd = [], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0.0
        self.target, self.rnd, self.calls, self.depth = None, random.Random(0), [], 0.0

    def wait(self, sec=5.0):
        return []

    wait_force = wait_speed = wait

    def check_tool_tcp(self, tool, tcp):
        return None

    def get_pose(self):
        return list(self.p)

    def move_line(self, pos, vel, acc, wait=True):
        assert max(map(abs, self.v)) < 0.05, '속도 명령이 남은 채 이동 명령'
        if wait:
            self.p = list(pos)
        else:
            self.target, self.tv = list(pos), vel

    def is_moving(self):
        return self.target is not None

    def stop(self, mode=2):
        self.target, self.q, self.cmd, self.v = None, [], [0.0] * 3, [0.0] * 3
        self.calls.append('stop')
        return True

    def speed_line(self, vx, vy, vz, acc):
        self.calls.append((vx, vz))
        self.q.append((CLOCK[0] + self.delay, [vz, vy, vx] if self.swap else [vx, vy, vz]))

    def read(self, timeout=None):
        dt = 0.002
        CLOCK[0] += dt
        if self.cut and self.cut[0] < self.p[0] < self.cut[1] and not self.target and self.v[0] < -0.1 and self.depth > 0:
            self.cut, self.gap_end = None, CLOCK[0] + 0.15
        while self.q and self.q[0][0] <= CLOCK[0]:
            self.t_cmd, self.cmd = self.q.pop(0)
        if CLOCK[0] - self.t_cmd > 0.1 and any(self.cmd):    # 두산 규칙: 움직이는 중 0.1 s 안에 명령이 없으면 오류 + 정지
            self.fault = True
        if self.fault:
            self.cmd = [0.0] * 3
        if CLOCK[0] < self.gap_end:
            CLOCK[0] += timeout
            return None, None
        if self.target:
            d = self.target[2] - self.p[2]
            self.p[2] += max(-self.tv * dt, min(self.tv * dt, d))
            v = [0.0, 0.0, -self.tv]
            if abs(d) < 1e-6:
                self.target = None
        else:
            for i in range(3):
                self.v[i] += (self.cmd[i] - self.v[i]) * dt / 0.03
                self.p[i] += self.v[i] * dt
            v = self.v
        x = self.p[0]
        self.depth = max(0.0, self.surface(x) - self.p[2])
        n = self.k * self.depth
        tan = -(self.surface(x + 0.5) - self.surface(x - 0.5))          # 앞(−x)으로 오르막이면 +
        go = math.tanh(math.hypot(*v) / 0.3) * (self.fake + self.drift * CLOCK[0])
        g = lambda: self.rnd.gauss(0, self.noise)  # noqa: E731
        return list(self.p), [2.0 + go + n * (tan + self.mu) + (self.fx_err if n else 0.0) + g(), g(), 0.5 + go + n + g(), 0.0, 0.0, 0.0]


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    CLOCK[0] = 0.0

    def sleep(s):
        CLOCK[0] += s
    fake = types.SimpleNamespace(sleep=sleep, monotonic=lambda: CLOCK[0])
    monkeypatch.setattr(rm, 'time', fake)
    monkeypatch.setattr(rt, 'time', fake)


def rc(**kw):
    c = cfg(x_end=440.0, vel=1.5, press_n=2.0, b_ns=12.0, seg_mm=30.0, rt_air=False, sink_mm=8.0, lift_mm=8.0, stop_n=1.5, n_stop=10)
    c.update(kw)
    return c


def wave(x):     # 높이 폭 6 mm, 최대 경사 약 13°
    return 13.0 + 3.0 * math.sin((570.0 - x) / 13.0)


def errs(r, row):
    return [p['z'] - r.surface(p['x']) for p in row['profile']]


@pytest.mark.parametrize('k', [3.0, 10.0, 60.0])     # 무른 모래 ~ 단단한 바닥
def test_follows_sand_with_drifting_fake_force(k):
    r = Sand(wave, k=k, drift=0.006)                  # 100 s 에 0.6 N 변함
    res, rows = rm.run(r, FakeLog(), rc(), 'rt', say=lambda m: None)
    assert res == 'ok', res
    e = sorted(errs(r, rows[0]))
    want = -2.0 / k                                   # 2 N 만큼 파고든 깊이
    assert abs(e[len(e) // 2] - want) < 0.3 and e[-1] < 0.5 and e[0] > want - 0.7   # 안 뜨고, 더 안 파임
    xs = [p['x'] for p in rows[0]['profile']]
    assert max(b - a for a, b in zip(xs, xs[1:])) <= 6.0
    assert not any(q.get('float') for q in rows[0]['checks'])


def test_steep_step_goes_up_instead_of_pushing():
    def surf(x):                                      # x 500 에서 45° 로 4 mm 턱
        return 12.0 + max(0.0, min(4.0, 502.0 - x))
    r = Sand(surf)
    res, rows = rm.run(r, FakeLog(), rc(), 'rt', say=lambda m: None)
    assert res == 'ok', res
    assert min(errs(r, rows[0])) > -2.0 and abs(errs(r, rows[0])[0]) < 1.2


def test_speed_is_zero_after_every_end():
    for kw, over in ((dict(), {}), (dict(), dict(force_max_n=2.5)), (dict(cut=(500, 520)), {})):
        r = Sand(wave, **kw)
        res, _ = rm.run(r, FakeLog(), rc(**over), 'rt', say=lambda m: None)
        assert (res == 'ok') == (not over), res
        v = [x for x in r.calls if x != 'stop']
        assert v[-1] == (0.0, 0.0) and max(map(abs, r.v)) < 0.05


def test_ctrl_c_stops():
    r = Sand(wave)
    n, read = [0], r.read

    def read2(t=None):
        n[0] += 1
        if n[0] > 30000:
            raise KeyboardInterrupt
        return read(t)
    r.read = read2
    assert rm.run(r, FakeLog(), rc(), 'rt', say=lambda m: None)[0] == 'user_stop'
    assert [x for x in r.calls if x != 'stop'][-1] == (0.0, 0.0)


def test_wrong_frame_refused_in_air():
    r = Sand(wave, shake_frame=True)
    res, _ = rm.run(r, FakeLog(), rc(), 'rt', say=lambda m: None)
    assert '속도 명령 확인 실패' in res and r.p[2] > 30.0


def test_air_mode_reports_delay_and_command_gap():
    r = Sand(wave)
    res, rows = rm.run(r, FakeLog(), rc(rt_air=True), 'rt_air', say=lambda m: None)
    assert res == 'ok' and 0.05 < rows[0]['delay_s'] < 0.3 and rows[0]['send_gap_max_s'] < 0.05
    assert max(map(abs, r.v)) < 0.05 and not r.fault


def test_commands_keep_going_while_values_are_late():
    r = Sand(wave, cut=(500, 520))                    # 굴리는 중 값이 0.15 s 안 옴
    res, _ = rm.run(r, FakeLog(), rc(), 'rt', say=lambda m: None)
    assert res == 'ok' and r.gap_end > 0 and not r.fault


def test_robot_fault_is_noticed():
    r = Sand(wave)
    read = r.read

    def read2(t=None):
        r.fault = r.fault or r.p[0] < 540
        return read(t)
    r.read = read2
    res, _ = rm.run(r, FakeLog(), rc(), 'rt', say=lambda m: None)
    assert '움직이지 않음' in res and r.p[0] > 535


def test_oscillation_is_caught():
    r = Sand(wave, k=80.0, delay=0.15)
    res, _ = rm.run(r, FakeLog(), rc(b_ns=0.5), 'rt', say=lambda m: None)
    assert res.startswith('error')


def test_drops_finds_floating_segment_only():
    f = lambda x: wave(x)  # noqa: E731
    seg = lambda a, b, up=0.0: [(a - 0.1 * i, f(a - 0.1 * i) + up) for i in range(int((a - b) * 10))]  # noqa: E731
    d = rt.drops([seg(570, 540), seg(536, 510, 1.5), seg(506, 480)])       # 둘째 구간만 1.5 mm 뜸
    assert d[0] is None and d[1] > 1.0 and d[2] < -1.0
    assert all(abs(v) < 0.4 for v in rt.drops([seg(570, 540), seg(536, 510), seg(506, 480)])[1:])


@pytest.mark.parametrize('deg', [0, 15, 40])
def test_moves_perpendicular_to_force_and_presses_less_uphill(deg):
    a, c, flat = math.radians(deg), rc(), 0.15
    def force(n):                                     # 모래 면이 n 으로 밀 때 (평지 저항 포함)
        fz = n * math.cos(a)
        return n * math.sin(a) + flat * fz, fz
    fx, fz = force(2.0 * math.cos(a))                 # 오르막 기준 = 2 N × cos
    th = rt.force_angle(fx, fz, flat)
    v = rt.roll_speed(fx, fz, th, flat, c)
    assert th == pytest.approx(a) and v[0] > 0
    assert -v[0] * math.sin(a) + v[1] * math.cos(a) == pytest.approx(0.0, abs=1e-6)   # 힘 방향 성분 0 = 수직
    hard = rt.roll_speed(*force(4.0), th, flat, c)
    assert hard[1] > v[1] and (deg == 0 or hard[0] < v[0])                            # 세면 힘 방향으로 물러남


def test_learns_flat_resistance_and_keeps_it_for_next_lane():
    r = Sand(lambda x: 13.0, k=5.0, mu=0.3)
    res, rows = rm.run(r, FakeLog(), rc(repeat=2), 'rt', say=lambda m: None)
    assert res == 'ok', res
    assert rows[1]['checks'][0]['fx_flat'] > 0.25     # 둘째 줄은 첫 줄에서 배운 값으로 시작
    assert max(map(abs, (e + 0.4 for e in errs(r, rows[1])))) < 0.25


@pytest.mark.parametrize('err', [-0.6, 0.6])
def test_small_fx_error_does_not_lift_but_bump_uses_force(err):
    r = Sand(wave, k=5.0, fx_err=err)                 # 닿았을 때 Fx 가 0.6 N 틀림
    res, rows = rm.run(r, FakeLog(), rc(), 'rt', say=lambda m: None)
    assert res == 'ok' and max(abs(e + 0.4) for e in errs(r, rows[0])) < 0.5
    th = rt.force_angle(4.0, 2.0, 0.0)                # 턱: 힘에 수직 = 많이 위로
    up = rt.roll_speed(4.0, 2.0, th, 0.0, rc(), bump=True)
    assert up[1] > up[0] > 0


def test_contact_lost_goes_slow_and_down():
    v = rt.roll_speed(0.0, 0.1, 0.0, 0.15, rc(b_ns=32.0), lost=True)
    assert v[0] < 0.5 and v[1] <= -rt.LOST_DOWN
