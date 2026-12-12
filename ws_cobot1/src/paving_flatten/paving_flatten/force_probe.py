"""1단계: 힘·토크 읽기와 기록 (EXP-F06-00 읽기 속도, EXP-F06-01 정지 잡음·누름 확인).

로봇을 움직이지 않는다. 서비스를 최대 속도로 반복 조회해 docs/parts/flatten/logging.md 형식으로 기록한다.
  경로 A: <prefix>/realtime/read_data_rt (RobotStateRt 전체) + get_tool_force(ref=tool)
  대체 : read_data_rt가 응답하지 않으면 get_joint_torque + get_external_torque + get_tool_force

ros2 run paving_flatten force_probe --ros-args -p mode:=static -p duration_s:=15.0 -p test_id:=EXP-F06-01
ros2 run paving_flatten force_probe --ros-args -p mode:=press -p axis:=+x
"""
import os
import sys
import time

import rclpy
from rclpy.node import Node
from dsr_msgs2.srv import GetExternalTorque, GetJointTorque, GetToolForce, ReadDataRt

from paving_flatten.run_log import RunLog
from paving_flatten.stats import press_response, summarize

J = [f'j{i}' for i in range(1, 7)]
FT = ['fx', 'fy', 'fz', 'mx', 'my', 'mz']
POSE = ['x', 'y', 'z', 'rx', 'ry', 'rz']
# (CSV 접두어, RobotStateRt 필드, 축 이름, 단위)
RT_ARRAYS = [
    ('tcp', 'actual_tcp_position', POSE, 'mm,deg'),
    ('q', 'actual_joint_position', J, 'deg'),
    ('qd', 'actual_joint_velocity', J, 'deg/s'),
    ('ext_tcp', 'external_tcp_force', FT, 'N,Nm (좌표계 1단계에서 확인)'),
    ('raw_ft', 'raw_force_torque', FT, 'N,Nm'),
    ('tq_actual_joint', 'actual_joint_torque', J, 'Nm'),
    ('tq_raw_joint', 'raw_joint_torque', J, 'Nm'),
    ('tq_external_joint', 'external_joint_torque', J, 'Nm'),
    ('tq_actual_motor', 'actual_motor_torque', J, 'Nm'),
    ('tq_target_motor', 'target_motor_torque', J, 'Nm'),
    ('tq_gravity', 'gravity_torque', J, 'Nm'),
    ('temp', 'joint_temperature', J, 'degC'),
]
RT_SCALARS = ['time_stamp', 'robot_mode', 'robot_state', 'control_mode', 'operation_speed_rate']


class ForceProbe(Node):
    def __init__(self):
        super().__init__('flatten_force_probe')
        p = self.declare_parameter
        self.mode = p('mode', 'static').value              # static | press
        self.axis = p('axis', '+z').value                  # press 방향 (로봇 베이스 기준)
        self.duration = float(p('duration_s', 15.0).value)
        self.test_id = p('test_id', 'EXP-F06-01').value
        self.prefix = p('srv_prefix', '/dsr01/dsr_controller2').value
        self.log_root = os.path.expanduser(p('log_root', '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten').value)
        self.press_start = float(p('press_start_s', 5.0).value)
        self.press_end = float(p('press_end_s', 8.0).value)
        self.timeout = float(p('call_timeout_s', 0.5).value)
        mk = self.create_client
        self.cli = {
            'rt': mk(ReadDataRt, f'{self.prefix}/realtime/read_data_rt'),
            'tool': mk(GetToolForce, f'{self.prefix}/aux_control/get_tool_force'),
            'jts': mk(GetJointTorque, f'{self.prefix}/aux_control/get_joint_torque'),
            'ext': mk(GetExternalTorque, f'{self.prefix}/aux_control/get_external_torque'),
        }

    def call(self, name, req):
        fut = self.cli[name].call_async(req)
        rclpy.spin_until_future_complete(self, fut, timeout_sec=self.timeout)
        if not fut.done():
            fut.cancel()
            return None
        return fut.result()


def _arr(v):
    return [float(x) for x in v]


def main(args=None):
    rclpy.init(args=args)
    node = ForceProbe()
    config = {k: getattr(node, k) for k in ('mode', 'axis', 'duration', 'test_id', 'prefix', 'press_start', 'press_end', 'timeout')}
    config['environment'] = 'real (로봇은 움직이지 않음)'
    log = RunLog(node.log_root, 's01', node.mode, node.test_id, ' '.join(sys.argv), config)
    print(f'[force_probe] 로그 폴더: {log.dir}')
    result, unavailable, t_mono, cols = 'error', [], [], {}
    try:
        for name, c in node.cli.items():
            if not c.wait_for_service(timeout_sec=5.0):
                unavailable.append(c.srv_name)
                log.event('WARN', f'service unavailable: {c.srv_name}')
        if node.cli['tool'].srv_name in unavailable:
            raise RuntimeError('get_tool_force 서비스가 없다. bringup과 srv_prefix를 확인')
        from paving_flatten import core
        from paving_flatten.robot import RealRobot
        plate = core.load_config(None)['plate']
        bad = RealRobot(node.prefix).check_tool_tcp(plate['tool_name'], plate['tcp_name'])
        if bad:
            raise RuntimeError(bad)
        log.event('INFO', f"tool/tcp ok: {plate['tool_name']!r}, {plate['tcp_name']!r}")

        rt_ok = False
        if node.cli['rt'].srv_name not in unavailable:
            for attempt in range(1, 4):  # 첫 호출이 늦게 오는 경우가 있어 2 s씩 3회 시도
                fut = node.cli['rt'].call_async(ReadDataRt.Request())
                rclpy.spin_until_future_complete(node, fut, timeout_sec=2.0)
                rt_ok = fut.done() and fut.result() is not None
                log.event('INFO' if rt_ok else 'WARN', f'read_data_rt probe {attempt}/3: {"ok" if rt_ok else "no response"}')
                if rt_ok:
                    break
                fut.cancel()
        path = 'A: read_data_rt + get_tool_force(tool)' if rt_ok else 'fallback: get_joint_torque + get_external_torque + get_tool_force(tool)'
        log.set_info(collection_path=path, frames={'tool_fx..tool_mz': 'tool (get_tool_force ref=1)',
                                                     'ext_tcp_*': '미확인 — 누름 확인으로 판정'},
                     units={'force': 'N', 'moment': 'Nm', 'torque': 'Nm', 'position': 'mm', 'angle': 'deg'})
        log.event('INFO', f'collection path: {path}')

        head = ['seq', 't_wall', 't_mono', 't_rel', 'phase']
        if rt_ok:
            for pre, _, axes, _ in RT_ARRAYS:
                head += [f'{pre}_{a}' for a in axes]
            head += ['t_robot' if s == 'time_stamp' else s for s in RT_SCALARS]
        else:
            head += [f'jts_{a}' for a in J] + [f'ext_torque_{a}' for a in J]
            unavailable += ['RobotStateRt 필드 전체 (read_data_rt 응답 없음)']
        head += [f'tool_{a}' for a in FT] + ['call_fail']
        log.open_samples(head)

        if node.mode == 'press':
            print(f'[force_probe] {node.press_start:.0f}초 뒤 "누르세요"가 나오면 툴을 {node.axis} 방향(베이스 기준)으로 살짝 밀고, "떼세요"에서 놓으세요.')
        t0 = time.monotonic()
        phase, seq = 'base', 0
        while rclpy.ok():
            t_rel = time.monotonic() - t0
            if t_rel >= node.duration:
                break
            if node.mode == 'press':
                new = 'base' if t_rel < node.press_start else ('press' if t_rel < node.press_end else 'release')
                if new != phase:
                    phase = new
                    msg = {'press': f'누르세요 ({node.axis})', 'release': '떼세요'}[phase]
                    print(f'[force_probe] t={t_rel:4.1f}s {msg}')
                    log.event('INFO', f'phase={phase} t_rel={t_rel:.3f}')
            else:
                phase = 'static'
            row = [seq, time.time(), time.monotonic(), t_rel, phase]
            fail = 0
            if rt_ok:
                r = node.call('rt', ReadDataRt.Request())
                if r is None:
                    fail += 1
                    row += [''] * (sum(len(a[2]) for a in RT_ARRAYS) + len(RT_SCALARS))
                else:
                    d = r.data
                    for _, field, axes, _ in RT_ARRAYS:
                        row += _arr(getattr(d, field))
                    row += [float(getattr(d, s)) for s in RT_SCALARS]
            else:
                for name, attr in (('jts', 'jts'), ('ext', 'ext_torque')):
                    r = node.call(name, GetJointTorque.Request() if name == 'jts' else GetExternalTorque.Request())
                    if r is None or not r.success:
                        fail += 1
                        row += [''] * 6
                    else:
                        row += _arr(getattr(r, attr))
            r = node.call('tool', GetToolForce.Request(ref=1))
            if r is None or not r.success:
                fail += 1
                row += [''] * 6
            else:
                row += _arr(r.tool_force)
            row.append(fail)
            if fail:
                log.event('WARN', f'seq={seq} call failures={fail}')
            log.add(row)
            t_mono.append(row[2])
            for k, v in zip(head, row):
                if k.startswith(('tool_', 'ext_tcp_', 'tq_', 'jts_', 'ext_torque_')):
                    cols.setdefault(k, []).append(v if v != '' else None)
            seq += 1
        result = 'ok'
    except KeyboardInterrupt:
        result = 'user_stop'
    except Exception as e:  # noqa: BLE001 - 기록 후 종료
        log.event('ERROR', f'{type(e).__name__}: {e}')
        print(f'[force_probe] 오류: {e}')
    finally:
        summary = summarize(t_mono, cols)
        if node.mode == 'press' and t_mono:
            t_rel = [t - t_mono[0] for t in t_mono]
            force_cols = {k: v for k, v in cols.items() if k.startswith(('tool_', 'ext_tcp_'))}
            summary['press'] = {'axis_pushed': node.axis,
                                'response': press_response(t_rel, force_cols, node.press_start - 0.5,
                                                           node.press_start + 0.5, node.press_end)}
        log.finish(result, summary, unavailable=unavailable, last_seq=len(t_mono) - 1)
        print(f"[force_probe] 결과={result} 샘플={summary.get('samples')} 주기={summary.get('rate_hz', 0):.1f} Hz "
              f"간격초과={summary.get('gaps_over_factor')}")
        for k in ('tool_fx', 'tool_fy', 'tool_fz', 'tool_mx', 'tool_my', 'tool_mz'):
            a = summary.get('axes', {}).get(k)
            if a:
                print(f"  {k:8s} 평균 {a['mean']:8.3f}  σ {a['std']:7.4f}  범위 {a['min']:8.3f} ~ {a['max']:8.3f}")
        if 'press' in summary:
            print('  누름 반응 상위 3:', ', '.join(f"{r['axis']} {r['delta']:+.2f}" for r in summary['press']['response'][:3]))
        print(f'[force_probe] 로그: {log.dir}')
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
