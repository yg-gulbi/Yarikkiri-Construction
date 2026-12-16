"""다짐판 요청 대기 (tamp_serve, 12-16 chan) 로봇·ROS 없이 시험: 상태가 스크래퍼처럼 나오는지, 정지면 판을 반납하는지."""
import json

from paving_common.fake_robot import FakeRobotIO
from paving_inspect import tamp_serve
from paving_inspect.tamp_serve import TampServer

from test_tamp_flat import WS, bed, cfg, sink


class Pub:
    def __init__(self):
        self.msgs = []

    def publish(self, m):
        self.msgs.append(json.loads(m.data))


class Node:
    def __init__(self):
        self.pub = Pub()

    def create_publisher(self, *a):
        return self.pub

    def create_subscription(self, *a):
        return None


class Log:
    def info(self, m):
        pass

    warn = error = info


def server(robot=None):
    s = bed()
    robot = robot or FakeRobotIO(WS, s, on_tap=sink(s, 1.0))
    robot.ensure_tcp = lambda name: None
    node = Node()
    return TampServer(node, robot, cfg(), Log(), ([0, 0, 90, 0, 90, 0], 30, 30)), node.pub.msgs, robot


def test_run_reports_spots_tool_and_done():
    srv, msgs, robot = server()
    srv.run(7, ['upper'])
    last = msgs[-1]
    assert last['state'] == 'done' and last['id'] == 7 and last['progress'] == 1.0
    assert last['tool'] == '보관' and not last['holding']
    assert [d['spot'] for d in last['done']] == [1, 2, 3, 4, 5, 6]
    assert all(d['settle_mm'] == 1.0 for d in last['done'])
    assert any(m['holding'] and m['tool'] == '사용 중' for m in msgs)            # 쥔 동안 사용 중
    assert any(m.get('spot') == 3 and m['state'] == 'running' for m in msgs)
    assert [m['seq'] for m in msgs] == sorted(m['seq'] for m in msgs)            # seq 는 늘기만


def test_cancel_returns_plate_and_stops():
    srv, msgs, robot = server()
    orig = robot.movel
    n = {'k': 0}

    def movel(pos, v, a):
        n['k'] += 1
        if n['k'] == 12:
            srv.cancel = True                    # 관제 [정지] (다지는 중간)
        return orig(pos, v, a)
    robot.movel = movel
    srv.run(1, ['upper'])
    last = msgs[-1]
    assert last['state'] == 'stopped'
    g = [e[1] for e in robot.log if e[0] == 'gripper']
    assert g == ['open', 'close', 'open', 'close']   # 그래도 판 반납
    assert len(last['done']) < 6


def test_request_parsing_and_busy_ignored():
    srv, msgs, robot = server()

    class M:
        data = json.dumps({'id': 3, 'areas': ['lower', 'bogus']})
    srv.on_req(M)
    assert srv.pending == [(3, ['lower'])]
    srv.st['state'] = 'running'
    srv.on_req(M)
    assert len(srv.pending) == 1
    assert tamp_serve.STATUS_TOPIC == '/paving/tamp_status'
