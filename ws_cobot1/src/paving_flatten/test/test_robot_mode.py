"""RealRobot 툴·TCP 등록·선택이 수동 모드 안에서 되는지 (실기 212654: 자동 모드 등록 실패, 2026-12-14)."""
import pytest

robot = pytest.importorskip('paving_flatten.robot')


class Resp:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def fake(mode_back=1, create_ok=True):
    r = object.__new__(robot.RealRobot)
    r.log = []
    r.mode = 1

    def ccall(name, req):
        r.log.append((name, r.mode))
        if name == 'set_mode':
            r.mode = req.robot_mode if req.robot_mode == 0 else mode_back
            return True
        return create_ok and r.mode == 0          # 컨트롤러: 수동 모드에서만 만들기·지우기 성공
    r._ccall = ccall
    r._call_c = lambda name, req: Resp(robot_mode=r.mode)
    r._call = lambda name, req, t=None: (r.log.append((name, r.mode)), Resp(success=r.mode == 0))[1]
    return r


def test_register_in_manual_then_auto(monkeypatch):
    monkeypatch.setattr(robot.time, 'sleep', lambda s: None)
    r = fake()
    err = r.register_tool_tcp(dict(name='F1_ROLL_W', weight=1.22, cog=[6.962, 10.377, 50.951], inertia=[0.0] * 6),
                              dict(name='F1_ROLL_TCP', pos=[0, 0, 315.3, 0, 0, 0]))
    assert err is None
    assert [m for n, m in r.log if n != 'set_mode'] == [0, 0, 0, 0]   # 만들기·선택 모두 수동
    assert r.mode == 1                                                # 끝나면 자동


def test_set_tool_manual(monkeypatch):
    monkeypatch.setattr(robot.time, 'sleep', lambda s: None)
    r = fake()
    assert r.set_tool('Tool Weight') and r.mode == 1


def test_auto_back_fail_raises(monkeypatch):
    monkeypatch.setattr(robot.time, 'sleep', lambda s: None)
    with pytest.raises(robot.ServiceError):
        fake(mode_back=0).set_tcp('F1_V5_TCP')
