"""실기 어댑터: dsr_controller2 서비스를 직접 부른다 (DSR_ROBOT2 를 쓰지 않음).

실기 사용 중: surface_probe(윗면 측정)·drag_probe(쓸기) 등이 이 어댑터로 실기에서 돌았다 (2026-12-12 부터, logs/flatten/*_s04_surf·*_s04_drag).
  - move_line 은 sync_type=1(ASYNC) 으로 보내고 check_motion 으로 끝을 본다 (동기 호출은 다른 서비스를 막는다)
  - 정지는 motion/move_stop (stop_mode 2 = SSTOP, 1 = QSTOP)
  - 자세·힘은 realtime/read_data_rt 한 번으로 actual_tcp_position + external_tcp_force (베이스 좌표, 1단계 확인)
"""
import time

import rclpy
from rclpy.node import Node
from dsr_msgs2.srv import (CheckMotion, ConfigCreateTcp, ConfigCreateTool, ConfigDeleteTcp, ConfigDeleteTool,
                           GetCurrentTcp, GetCurrentTool, GetRobotMode, MoveLine, MoveStop, ReadDataRt,
                           ReleaseComplianceCtrl, ReleaseForce, SetCurrentTcp, SetCurrentTool, SetDesiredForce, SetRobotMode,
                           TaskComplianceCtrl)


class ServiceError(RuntimeError):
    pass


class RealRobot:
    def __init__(self, prefix='/dsr01/dsr_controller2', timeout=0.5):
        self.node = Node('flatten_robot_client')   # 이 노드만 이 객체 안에서 돌린다 (다른 실행기와 섞지 않음)
        self.timeout = timeout
        mk = self.node.create_client
        self.cli = {
            'move_line': mk(MoveLine, f'{prefix}/motion/move_line'),
            'check_motion': mk(CheckMotion, f'{prefix}/motion/check_motion'),
            'move_stop': mk(MoveStop, f'{prefix}/motion/move_stop'),
            'rt': mk(ReadDataRt, f'{prefix}/realtime/read_data_rt'),
            'get_tool': mk(GetCurrentTool, f'{prefix}/tool/get_current_tool'),
            'set_tool': mk(SetCurrentTool, f'{prefix}/tool/set_current_tool'),
            'get_tcp': mk(GetCurrentTcp, f'{prefix}/tcp/get_current_tcp'),
            'set_tcp': mk(SetCurrentTcp, f'{prefix}/tcp/set_current_tcp'),
        }
        # 순응·힘제어 (2026-12-13 롤러 측정용, 실기 미검증). wait() 가 기다리지 않도록 따로 둔다 (다른 노드는 안 씀)
        self.fcli = {
            'compliance': mk(TaskComplianceCtrl, f'{prefix}/force/task_compliance_ctrl'),
            'release_compliance': mk(ReleaseComplianceCtrl, f'{prefix}/force/release_compliance_ctrl'),
            'force': mk(SetDesiredForce, f'{prefix}/force/set_desired_force'),
            'release_force': mk(ReleaseForce, f'{prefix}/force/release_force'),
        }
        # 툴 무게·TCP 코드 등록 (2026-12-14, 실기 미검증). 이름이 F1_ 로 시작하는 우리 항목만 만들고 지운다 (팀 항목 보호)
        self.ccli = {
            'create_tool': mk(ConfigCreateTool, f'{prefix}/tool/config_create_tool'),
            'delete_tool': mk(ConfigDeleteTool, f'{prefix}/tool/config_delete_tool'),
            'create_tcp': mk(ConfigCreateTcp, f'{prefix}/tcp/config_create_tcp'),
            'delete_tcp': mk(ConfigDeleteTcp, f'{prefix}/tcp/config_delete_tcp'),
            # 컨트롤러는 툴·TCP 등록·선택을 수동 모드에서만 받는다 (실기 212654: 자동 모드 등록 실패, scraper_pick 은 수동→등록→자동)
            'set_mode': mk(SetRobotMode, f'{prefix}/system/set_robot_mode'),
            'get_mode': mk(GetRobotMode, f'{prefix}/system/get_robot_mode'),
        }
        self.fails = 0

    def now(self):
        return time.monotonic()

    def wait(self, sec=5.0):
        return [c.srv_name for c in self.cli.values() if not c.wait_for_service(timeout_sec=sec)]

    def wait_force(self, sec=5.0):
        return [c.srv_name for c in self.fcli.values() if not c.wait_for_service(timeout_sec=sec)]

    def _fcall(self, name, req):
        fut = self.fcli[name].call_async(req)
        rclpy.spin_until_future_complete(self.node, fut, timeout_sec=2.0)
        return bool(fut.done() and fut.result() is not None and fut.result().success)

    def compliance_on(self, stx, ref=0, t=0.2):
        """순응제어: stx = 병진 3 (N/m) + 회전 3 (N·m/rad), ref 0 = 베이스 좌표."""
        return self._fcall('compliance', TaskComplianceCtrl.Request(stx=[float(v) for v in stx], ref=int(ref), time=float(t)))

    def compliance_off(self):
        return self._fcall('release_compliance', ReleaseComplianceCtrl.Request())

    def force_on(self, fd, axes, ref=0, t=0.3, mod=0):
        """힘제어 (순응제어가 켜진 뒤에만): fd 목표 힘 6, axes 1 = 힘제어 축, mod 0 = 절대값."""
        return self._fcall('force', SetDesiredForce.Request(fd=[float(v) for v in fd], dir=[int(v) for v in axes],
                                                            ref=int(ref), time=float(t), mod=int(mod)))

    def force_off(self, t=0.3):
        return self._fcall('release_force', ReleaseForce.Request(time=float(t)))

    def _call(self, name, req, timeout=None):
        fut = self.cli[name].call_async(req)
        rclpy.spin_until_future_complete(self.node, fut, timeout_sec=timeout or self.timeout)
        if not fut.done() or fut.result() is None:
            fut.cancel()
            self.fails += 1
            return None
        return fut.result()

    def get_tool(self):
        r = self._call('get_tool', GetCurrentTool.Request(), 2.0)
        return r.info if r and r.success else None

    def get_tcp(self):
        r = self._call('get_tcp', GetCurrentTcp.Request(), 2.0)
        return r.info if r and r.success else None

    def check_tool_tcp(self, tool, tcp, tries=3):
        """펜던트에서 선택된 툴 무게·TCP 이름이 설정과 같으면 None, 다르면 오류 문구. 바꾸지는 않는다.
        읽기가 None(응답 없음·실패)이면 0.5 s 쉬고 tries 번까지 다시 읽는다 (실기 105033: 툴만 None → 불일치로 오판)."""
        cur = (None, None)
        for i in range(tries):
            cur = (self.get_tool(), self.get_tcp())
            if None not in cur:
                break
            time.sleep(0.5)
        if None in cur:
            return f'툴/TCP 읽기 실패 ({tries}회): 툴 {cur[0]!r}, TCP {cur[1]!r} — 서비스 응답 없음 또는 success=false'
        if cur != (tool, tcp):
            return f'툴/TCP 불일치: 현재 툴 {cur[0]!r}, TCP {cur[1]!r} — 필요 툴 {tool!r}, TCP {tcp!r}. 펜던트에서 선택'
        return None

    def set_tool(self, name):
        return self.manual(lambda: self._set('set_tool', SetCurrentTool, name))

    def set_tcp(self, name):
        return self.manual(lambda: self._set('set_tcp', SetCurrentTcp, name))

    def select(self, tool_name=None, tcp_name=None):
        """툴 무게·TCP 선택을 수동 모드 한 번 안에서. 이미 선택된 것은 건너뜀 (모두 선택돼 있으면 모드 전환 없음). 문제 없으면 None."""
        todo = [(k, n) for k, n in (('tool', tool_name), ('tcp', tcp_name))
                if n and (self.get_tool() if k == 'tool' else self.get_tcp()) != n]
        if not todo:
            return None
        def job():
            bad = [n for k, n in todo if not self._set(f'set_{k}', SetCurrentTool if k == 'tool' else SetCurrentTcp, n)]
            return f'선택 실패: {bad}' if bad else None
        return self.manual(job)

    def manual(self, fn, settle=1.0):
        """수동 모드(0)로 바꿔 fn() 을 하고 자동 모드(1)로 되돌린 뒤 settle 초 기다린다 (바로 move_line 하면 무시됨, params mode_settle).
        자동으로 못 돌리면 ServiceError."""
        if not self._ccall('set_mode', SetRobotMode.Request(robot_mode=0)):
            raise ServiceError('수동 모드 전환 실패 (툴·TCP)')
        try:
            return fn()
        finally:
            back = self._ccall('set_mode', SetRobotMode.Request(robot_mode=1))
            r = self._call_c('get_mode', GetRobotMode.Request())
            if not back or r is None or r.robot_mode != 1:
                raise ServiceError('자동 모드로 되돌리기 실패 — 펜던트에서 자동 모드 확인')
            time.sleep(settle)

    def _call_c(self, name, req):
        cli = self.ccli[name]
        if not cli.wait_for_service(timeout_sec=2.0):
            return None
        fut = cli.call_async(req)
        rclpy.spin_until_future_complete(self.node, fut, timeout_sec=2.0)
        return fut.result() if fut.done() else None

    def _ccall(self, name, req):
        cli = self.ccli[name]
        if not cli.wait_for_service(timeout_sec=2.0):
            return False
        fut = cli.call_async(req)
        rclpy.spin_until_future_complete(self.node, fut, timeout_sec=2.0)
        return bool(fut.done() and fut.result() is not None and fut.result().success)

    def register_tool_tcp(self, tool=None, tcp=None):
        """tool = {name, weight kg, cog mm 3, inertia 6} / tcp = {name, pos mm·deg 6} 를 등록하고 선택. 문제 없으면 None, 있으면 오류 문구.
        같은 이름이 이미 있어 만들기가 실패하면 지우고 다시 만든다 (F1_ 이름만). 값 검사는 core.tool_tcp_problem."""
        from paving_flatten.core import tool_tcp_problem
        bad = tool_tcp_problem(tool, tcp)
        if bad:
            return bad
        def job():   # 등록·선택을 한 번의 수동 모드 안에서
            if tool:
                req = ConfigCreateTool.Request(name=tool['name'], weight=float(tool['weight']),
                                               cog=[float(v) for v in tool['cog']], inertia=[float(v) for v in tool['inertia']])
                ok = self._ccall('create_tool', req)
                if not ok and self._ccall('delete_tool', ConfigDeleteTool.Request(name=tool['name'])):
                    ok = self._ccall('create_tool', req)
                if not ok:
                    return f'툴 등록 실패: {tool["name"]!r}'
                if not self._set('set_tool', SetCurrentTool, tool['name']):
                    return f'툴 선택 실패: {tool["name"]!r}'
            if tcp:
                req = ConfigCreateTcp.Request(name=tcp['name'], pos=[float(v) for v in tcp['pos']])
                ok = self._ccall('create_tcp', req)
                if not ok and self._ccall('delete_tcp', ConfigDeleteTcp.Request(name=tcp['name'])):
                    ok = self._ccall('create_tcp', req)
                if not ok:
                    return f'TCP 등록 실패: {tcp["name"]!r}'
                if not self._set('set_tcp', SetCurrentTcp, tcp['name']):
                    return f'TCP 선택 실패: {tcp["name"]!r}'
            return None
        return self.manual(job)

    def _set(self, cli, typ, name):
        r = self._call(cli, typ.Request(name=name), 2.0)
        return bool(r and r.success)

    def read(self, timeout=None):
        """(자세 6, ext_tcp_force 6). 응답이 없으면 (None, None). timeout 기본 self.timeout(0.5 s)."""
        r = self._call('rt', ReadDataRt.Request(), timeout)
        if r is None:
            return None, None
        d = r.data
        self.last_joint = [float(v) for v in (*d.actual_joint_position, *d.actual_joint_velocity, *d.external_joint_torque)]
        return [float(v) for v in r.data.actual_tcp_position], [float(v) for v in r.data.external_tcp_force]

    def get_pose(self):
        for _ in range(3):
            p, _ = self.read()
            if p is not None:
                return p
        raise ServiceError('read_data_rt 응답 없음')

    def move_line(self, pos, vel, acc, wait=True):
        req = MoveLine.Request(pos=[float(v) for v in pos], vel=[float(vel), 30.0], acc=[float(acc), 60.0],
                               ref=0, mode=0, sync_type=1)
        r = self._call('move_line', req, 2.0)
        if not (r and r.success):
            raise ServiceError('move_line 실패')
        if wait:
            while self.is_moving():
                pass
        return True

    def is_moving(self):
        r = self._call('check_motion', CheckMotion.Request(), 1.0)
        if r is None:
            return True     # 모르면 움직이는 중으로 본다
        return r.status != 0

    def stop(self, mode=2):
        r = self._call('move_stop', MoveStop.Request(stop_mode=int(mode)), 1.0)
        return bool(r and r.success)

    def wait_speed(self, sec=5.0):
        """속도 명령(speedl_stream) 받는 쪽이 붙을 때까지. 안 붙으면 이름 목록 (roller_rt 전용, 실기 미확인)."""
        from dsr_msgs2.msg import SpeedlStream
        if not hasattr(self, 'speed_pub'):
            self.speed_pub = self.node.create_publisher(SpeedlStream, self.cli['move_line'].srv_name.replace('/motion/move_line', '/speedl_stream'), 10)
        t = time.monotonic()
        while self.speed_pub.get_subscription_count() < 1:
            if time.monotonic() - t > sec:
                return [self.speed_pub.topic_name]
            time.sleep(0.05)
        return []

    def speed_line(self, vx, vy, vz, acc):
        """베이스 좌표 직선 속도 mm/s 를 보냄 (응답을 기다리지 않음). 멈추려면 0 을 보낸다."""
        from dsr_msgs2.msg import SpeedlStream
        self.speed_pub.publish(SpeedlStream(vel=[float(vx), float(vy), float(vz), 0.0, 0.0, 0.0], acc=[float(acc), 30.0], time=0.0))

    def close(self):
        self.node.destroy_node()
