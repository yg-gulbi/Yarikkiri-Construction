"""tool_frame 시험: 고정 TCP(GripperDA_v1 280) + 공구 끝 변환이 예전 등록 TCP 방식과 같은 플랜지 자세를 만드는지, 시작 검사가 막는지."""
import pytest

from paving_flatten import tool_frame as tf

ROT0 = [0.0, 180.0, 0.0]               # 공구가 바로 아래
ROT1 = [171.8, 179.02, 82.32]          # 실기 시작점 자세 (약 1° 기울어짐)


def close(a, b, tol):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_d_values():
    assert tf.tip_d('roller') == pytest.approx(35.3)
    assert tf.tip_d('scraper') == pytest.approx(-4.7)
    with pytest.raises(ValueError):
        tf.tip_d('brush')


def test_vertical_tool_only_changes_z():
    p = [620.0, -119.5, 66.5, *ROT0]
    assert close(tf.tip_from_tcp(p, 35.3), [620.0, -119.5, 31.2, *ROT0], 1e-9)


@pytest.mark.parametrize('rot', [ROT0, ROT1])
@pytest.mark.parametrize('tool', ['roller', 'scraper'])
def test_round_trip(rot, tool):
    d = tf.tip_d(tool)
    tip = [620.0, -119.5, 31.2, *rot]
    assert close(tf.tip_from_tcp(tf.tcp_from_tip(tip, d), d), tip, 1e-9)


@pytest.mark.parametrize('rot', [ROT0, ROT1])
@pytest.mark.parametrize('tool', ['roller', 'scraper'])
def test_same_flange_as_old_registered_tcp(rot, tool):
    """예전: 공구 끝 목표를 등록 TCP(플랜지 → 공구 끝)로 보냄. 지금: GripperDA_v1(280) 자세로 바꿔 보냄. 플랜지가 같아야 한다."""
    tip = [572.2, -220.0, 7.5, *rot]
    old_flange = tf.tcp_from_tip(tip, tf.TIP_FROM_FLANGE[tool])
    new_tcp = tf.tcp_from_tip(tip, tf.tip_d(tool))
    new_flange = tf.tcp_from_tip(new_tcp, tf.FIXED_TCP_Z)
    assert close(old_flange, new_flange, 0.01)


def test_tilt_moves_xy():
    """1° 기울면 35.3 mm 에서 x·y 가 약 0.6 mm 움직인다 → z 만 빼면 안 되는 이유."""
    tip = tf.tip_from_tcp([620.0, -119.5, 66.5, *ROT1], 35.3)
    assert 0.4 < ((tip[0] - 620.0) ** 2 + (tip[1] + 119.5) ** 2) ** 0.5 < 0.8


def test_matches_robot_log():
    """실기 20261215_100414_scr_flatten: TCP 없음(플랜지) [513.6, −201.8, 393.1, 171.7, 179.0, 82.2] 에서
    F1_ROLL_TCP(315.3) 선택 뒤 같은 자리를 X 508.2 Y −201.0 으로 읽고 수직 이동 (z 78.0 은 목표값이라 비교 안 함).
    로그 반올림 0.1 → 허용 0.15."""
    tip = tf.tip_from_tcp([513.6, -201.8, 393.1, 171.7, 179.0, 82.2], 315.3)
    assert close(tip[:2], [508.2, -201.0], 0.15)


def test_tcp_offset_ok_and_bad():
    flange = [500.0, -200.0, 400.0, *ROT1]
    tcp = tf.tip_from_tcp(flange, 280.0)
    local, ang = tf.tcp_offset(tcp, flange)
    assert close(local, [0.0, 0.0, 280.0], 1e-6) and ang < 1e-4
    assert tf.offset_problem(local, ang) is None
    local, ang = tf.tcp_offset(tf.tip_from_tcp(flange, 281.0), flange)     # 펜던트 값이 281 이면
    assert 'GripperDA_v1' in tf.offset_problem(local, ang)
    local, ang = tf.tcp_offset([*tcp[:3], ROT1[0], ROT1[1], ROT1[2] + 5.0], flange)   # TCP 에 회전이 있으면
    assert tf.offset_problem(local, ang) is not None


class Fake:
    """RealRobot 모양. TCP 기준으로 자세를 주고받고, 툴·TCP 를 바꾸는 함수는 부르면 실패."""

    def __init__(self, names=('Tool Weight', 'GripperDA_v1')):
        self.p = [620.0, -119.5, 66.5, *ROT1]
        self.names, self.sent = names, []

    def read(self, timeout=None):
        return list(self.p), [0.0] * 6

    def get_pose(self):
        return list(self.p)

    def move_line(self, pos, vel, acc, wait=True):
        self.sent.append(list(pos))
        return True

    def check_tool_tcp(self, tool, tcp, tries=3):
        return None if (tool, tcp) == self.names else f'툴/TCP 불일치: 현재 {self.names}'

    def stop(self, mode=2):
        return 'stopped'

    def _forbidden(self, *a, **k):
        raise AssertionError('툴·TCP 를 바꾸는 호출')

    set_tool = set_tcp = select = register_tool_tcp = manual = _forbidden


def test_tip_robot_converts_and_passes_through():
    f = Fake()
    r = tf.TipRobot(f, 'roller')
    tip = r.get_pose()
    assert close(r.read()[0], tip, 1e-9)
    assert tip[2] == pytest.approx(66.5 - 35.3, abs=0.01)
    r.move_line(tip, 10.0, 20.0)
    assert close(f.sent[-1], f.p, 1e-9)          # 읽은 공구 끝을 그대로 보내면 TCP 자세는 제자리
    assert r.stop(1) == 'stopped'                # 나머지는 그대로 넘김


def test_check_fixed():
    flange = [500.0, -200.0, 400.0, *ROT1]
    good = lambda: (tf.tip_from_tcp(flange, 280.0), flange)   # noqa: E731
    bad, info = tf.TipRobot(Fake(), 'roller').check_fixed(good)
    assert bad is None and info['tcp_offset_mm'][2] == pytest.approx(280.0) and info['tip_d'] == pytest.approx(35.3)
    bad, _ = tf.TipRobot(Fake(('Tool Weight', 'F1_ROLL_TCP')), 'roller').check_fixed(good)
    assert '불일치' in bad
    bad, _ = tf.TipRobot(Fake(), 'roller').check_fixed(lambda: (tf.tip_from_tcp(flange, 279.0), flange))
    assert 'GripperDA_v1' in bad
    bad, _ = tf.TipRobot(Fake(), 'roller').check_fixed(lambda: None)
    assert '읽기 실패' in bad
