"""drag_probe 90° 쓸기 (가짜 로봇): 안전 높이에서만 돌리고, 벽 안에서만 내려가고, 시작 자세로 돌아온 뒤 x 쓸기."""
import glob
import json
import math

import pytest

rclpy = pytest.importorskip('rclpy')
pytest.importorskip('dsr_msgs2')

from paving_flatten import drag_probe as dp   # noqa: E402
from paving_flatten import robot as rb        # noqa: E402

START = [620.0, -118.5, 21.2, 171.8, 179.02, 82.32]


def test_y_problem():
    ok = (544.0, 33.6, -34.4, 12.33)
    assert dp.y_problem([ok], 21.2, 8.2, -118.5) is None
    assert abs(dp.y_gap(-118.5 + 33.6, 12.33) - 1.5) < 0.1
    for bad in ((630.0, 32.0, -30.0, 13.6), (544.0, 35.0, -30.0, 13.6), (544.0, 32.0, -30.0, 8.0), (544.0, 33.6, -30.0, 9.0), (544.0, 32.0, 30.0, 13.6)):
        assert dp.y_problem([bad], 21.2, 8.2, -118.5)


class Fake:
    stuck = False
    force_at = None     # 이 phase 좌표(y 쓸기 중)에서 큰 힘

    def __init__(self, prefix):
        from paving_flatten import tool_frame as tf
        self.p, self.path, self.left = tf.tcp_from_tip(START, tf.tip_d('scraper')), [], 0
        Fake.last = self

    def wait(self, sec=5.0):
        return []

    def check_tool_tcp(self, *a):
        return None

    def _read_tcp_flange(self):
        return None

    def get_pose(self):
        return list(self.p)

    def read(self, timeout=None):
        f = 50.0 if Fake.force_at and Fake.force_at(self.p) and self.left else 0.0
        return list(self.p), [0.0, f, 0.0, 0.0, 0.0, 0.0]

    def move_line(self, pos, vel, acc, wait=True):
        pos = list(pos)
        if Fake.stuck:
            pos[3:] = self.p[3:]
        self.a, self.b, self.left = list(self.p), pos, 6
        self.path.append((self.a, self.b))

    def is_moving(self):
        if self.left:
            self.left -= 1
            u = 1 - self.left / 6
            self.p = [a + (b - a) * u for a, b in zip(self.a, self.b)]
        return self.left > 0

    def stop(self, mode=2):
        self.left = 0

    def close(self):
        pass


def run(tmp_path, monkeypatch, extra=()):
    from paving_flatten import tool_frame as tf
    monkeypatch.setattr(rb, 'RealRobot', Fake)
    monkeypatch.setattr(tf, 'check_robot', lambda *a: (None, {}))
    monkeypatch.setattr(dp.time, 'sleep', lambda s: None)
    a = ['x', '--ros-args']
    for kv in ('y_xc:=[544.0, 547.0]', 'y_from:=[32.0, -32.0]', 'y_to:=[-30.0, -15.0]', 'y_z:=[13.6, 14.1]', 'floor_z:=6.2',
               'floor_margin:=2.0', 'depths:=[6.1]', 'starts_x:=[590.0]', 'lengths:=[-60.0]', 'x_end_min:=355.0',
               'pause_between:=false', 'tare_s:=0.001', 'force_max_n:=30.0', f'log_root:={tmp_path}', *extra):
        a += ['-p', kv]
    code = 0
    try:
        dp.main(a)
    except SystemExit as e:
        code = e.code
    d = glob.glob(f'{tmp_path}/*_s04_drag')[0]
    return code, Fake.last, json.load(open(d + '/run.json'))


@pytest.fixture(autouse=True)
def clean():
    Fake.stuck, Fake.force_at = False, None
    yield


def moves(f):
    from paving_flatten import tool_frame as tf
    d = tf.tip_d('scraper')
    return [(tf.tip_from_tcp(a, d), tf.tip_from_tcp(b, d)) for a, b in f.path]


def turned(p):
    return abs(p[3] - START[3] + 90.0) < 1e-6


def test_full(tmp_path, monkeypatch):
    code, f, run_ = run(tmp_path, monkeypatch)
    assert code == 0
    mv = moves(f)
    y_drag = [(a, b) for a, b in mv if turned(a) and turned(b) and abs(a[1] - b[1]) > 1 and a[2] < 60]
    assert [(round(a[0]), round(a[1], 1), round(b[1], 1), round(a[2], 1)) for a, b in y_drag] == [
        (544, -86.5, -148.5, 13.6), (547, -150.5, -133.5, 14.1)]
    for a, b in mv:
        if abs(a[3] - b[3]) > 1e-6:                      # 돌림: 안전 높이, 제자리
            assert min(a[2], b[2]) > 79 and math.dist(a[:2], b[:2]) < 0.1
        if turned(a) and min(a[2], b[2]) < 60:          # 벽 안: 수직 또는 y 로만
            assert abs(a[0] - b[0]) < 0.1
            assert abs(a[1] + 118.5) <= 32.1 and abs(b[1] + 118.5) <= 32.1
    last = [(a, b) for a, b in mv if not turned(a) and not turned(b) and abs(b[0] - a[0] - 60) < 0.1 and b[2] < 20]
    assert len(last) == 1 and abs(last[0][0][2] - 15.1) < 0.05   # x 쓸기는 원래 자세로


def test_dry(tmp_path, monkeypatch):
    code, f, _ = run(tmp_path, monkeypatch, ('y_dry:=true',))
    assert code == 0
    assert min(min(a[2], b[2]) for a, b in moves(f)) > 21.1
    assert math.dist(moves(f)[-1][1][:3], START[:3]) < 0.1


def test_not_turned_never_goes_down(tmp_path, monkeypatch):
    Fake.stuck = True
    code, f, r = run(tmp_path, monkeypatch)
    assert code == 1
    assert min(b[2] for _, b in moves(f)) > 79


def test_force_stop(tmp_path, monkeypatch):
    Fake.force_at = lambda p: p[2] < 19 and abs(p[0] - 544) < 1 and p[1] < -110
    code, f, r = run(tmp_path, monkeypatch)
    assert code == 1
    a, b = moves(f)[-1]
    assert turned(b) and abs(a[1] - b[1]) < 0.1 and abs(b[2] - 31.2) < 0.1   # 그 자리에서 수직으로 뺌
