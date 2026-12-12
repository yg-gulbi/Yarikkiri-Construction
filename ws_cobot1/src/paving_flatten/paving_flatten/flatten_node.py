"""평탄화 노드: /flatten/cmd (JSON) 를 받아 동작하고 결과를 /flatten/<종류> (JSON String) 로 보낸다.

ros2 run paving_flatten flatten_node --ros-args -p backend:=sim              # 모의 (로봇 없이)
ros2 run paving_flatten flatten_node --ros-args -p backend:=real             # 실기 (미검증, 4단계부터)
ros2 run paving_flatten flatten_node --ros-args -p backend:=sim -p run:=auto # 시작하자마자 자동 반복 후 종료

명령 예: ros2 topic pub --once /flatten/cmd std_msgs/String "{data: '{\"cmd\": \"scan\"}'}"
  floor {x,y,z_start,z_min} · baseline · scan · plan · execute · auto · stroke {x_from,x_to,z,yaw} · stop · reset(모의)
"""
import copy
import json
import os
import sys
import threading

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from paving_flatten import core
from paving_flatten.run_log import RunLog
from paving_flatten.runner import SAMPLE_COLUMNS, Runner, SafetyStop, touch_point

TOPICS = ('sample', 'stroke', 'map', 'plan', 'event', 'status', 'truth')


class FlattenNode(Node):
    def __init__(self):
        super().__init__('flatten_node')
        p = self.declare_parameter
        self.backend = p('backend', 'sim').value
        cfg_path = p('config', '').value or None
        self.seed = int(p('sim_seed', 0).value)
        self.speed = float(p('sim_speed', 1.0).value)
        self.test_id = p('test_id', 'EXP-F06-SIM').value
        self.run_once = p('run', '').value
        self.log_root = os.path.expanduser(p('log_root', '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten').value)
        self.cfg0 = core.load_config(cfg_path)
        self.cfg = copy.deepcopy(self.cfg0)
        self.pubs = {t: self.create_publisher(String, f'/flatten/{t}', 10) for t in TOPICS}
        self.create_subscription(String, '/flatten/cmd', self.on_cmd, 10)
        self.busy = False
        self.job = None
        self.state = 'idle'
        self.msg = ''
        real = self.backend == 'real'
        errs = core.validate(self.cfg, real)
        self.log = RunLog(self.log_root, 's04', self.backend, self.test_id, ' '.join(sys.argv),
                          {'backend': self.backend, 'sim_seed': self.seed, 'sim_speed': self.speed, 'cfg': self.cfg})
        self.log.open_samples(SAMPLE_COLUMNS)
        for e in errs:
            self.log.event('WARN' if not real else 'ERROR', f'config: {e}')
        if real and errs:
            raise RuntimeError('실기 설정 검사 실패: ' + '; '.join(errs))
        if real:
            from paving_flatten.robot import RealRobot
            self.robot = RealRobot(self.cfg['srv_prefix'])
            missing = self.robot.wait()
            if missing:
                raise RuntimeError(f'서비스 없음: {missing}')
        else:
            self._new_sim()
        self.runner = Runner(self.robot, self.cfg, self.log, self.publish, real=real)
        self.status('idle', f'backend={self.backend} log={self.log.dir}')
        self.get_logger().info(f'flatten_node ready ({self.backend}) log: {self.log.dir}')
        self.timer = self.create_timer(1.0, self._heartbeat)
        if self.run_once:
            self.start_job({'cmd': self.run_once}, exit_after=True)

    def _new_sim(self):
        from paving_flatten.sim import SimRobot
        self.robot = SimRobot(self.cfg, seed=self.seed, speed=self.speed)

    # ---------- 출력 ----------
    def publish(self, topic, msg):
        t = topic if topic in self.pubs else 'event'
        if t != topic:
            msg = {'kind': topic, **msg}
        self.pubs[t].publish(String(data=json.dumps(msg, ensure_ascii=False, default=float)))

    def status(self, state, msg=None):
        self.state = state
        if msg is not None:
            self.msg = msg
        msg = self.msg
        self.publish('status', {'state': state, 'busy': self.busy, 'backend': self.backend, 'msg': msg,
                                'floor': self.cfg['z']['floor'], 'area': self.cfg['area'],
                                'plate_width': self.cfg['plate']['width'], 'tol': self.cfg['plan']['tol_mm'],
                                'log_dir': self.log.dir})

    def _heartbeat(self):
        self.status(self.state)
        if self.backend == 'sim' and not self.busy:
            self.publish('truth', {'cells': self.robot.truth(), 'grid': self.robot.grid()})

    # ---------- 명령 ----------
    def on_cmd(self, msg):
        try:
            cmd = json.loads(msg.data)
        except ValueError:
            cmd = {'cmd': msg.data.strip()}
        self.log.event('INFO', f'cmd {cmd}')
        if cmd.get('cmd') == 'stop':
            self.runner.stop_req = True
            self.robot.stop(1)
            self.status(self.state, '정지 요청')
            return
        self.start_job(cmd)

    def start_job(self, cmd, exit_after=False):
        if self.busy:
            self.status(self.state, f"바쁨: {cmd.get('cmd')} 무시")
            return
        self.busy = True
        self.runner.stop_req = False
        self.job = threading.Thread(target=self._run, args=(cmd, exit_after), daemon=True)
        self.job.start()

    def _run(self, cmd, exit_after):
        c = cmd.get('cmd')
        r, cfg = self.runner, self.cfg
        self.status(c, f'{c} 실행 중')
        saved = None
        result = 'ok'
        try:
            if self.backend == 'real' and c != 'reset':
                saved = (self.robot.get_tool(), self.robot.get_tcp())
                self.log.event('INFO', f'saved tool/tcp {saved}')
                if not (self.robot.set_tool(cfg['plate']['tool_name']) and self.robot.set_tcp(cfg['plate']['tcp_name'])):
                    raise SafetyStop('툴·TCP 설정 실패 (펜던트에 이름이 있는지 확인)')
            truth = (lambda: {'cells': self.robot.truth(), 'grid': self.robot.grid()}) if self.backend == 'sim' else None
            if c == 'floor':
                x, y = touch_point(cfg)
                cur = self.robot.get_pose()
                z_start = float(cmd.get('z_start', cur[2]))
                z_min = float(cmd['z_min']) if 'z_min' in cmd else (self.robot.floor - 10 if self.backend == 'sim' else None)
                if z_min is None:
                    raise SafetyStop('실기 floor 는 z_min 을 꼭 줘야 함')
                r.floor_touch(float(cmd.get('x', x)), float(cmd.get('y', y)), z_start, z_min)
            elif c == 'baseline':
                r.baseline()
            elif c == 'scan':
                r.scan(truth=truth() if truth else None)
            elif c == 'plan':
                r.make_plan()
            elif c == 'execute':
                r.execute()
            elif c == 'auto':
                if cfg['z']['floor'] is None and self.backend == 'sim':
                    x, y = touch_point(cfg)
                    r.floor_touch(x, y, self.robot.floor + 40, self.robot.floor - 10)
                result = r.auto(truth_fn=truth)
            elif c == 'stroke':
                r.stroke(float(cmd['x_from']), float(cmd['x_to']), float(cmd['z']), float(cmd.get('yaw', 0.0)), tag='manual')
            elif c == 'reset' and self.backend == 'sim':
                self.seed = int(cmd.get('seed', self.seed + 1))
                self.cfg.clear()
                self.cfg.update(copy.deepcopy(self.cfg0))
                self._new_sim()
                self.runner = Runner(self.robot, self.cfg, self.log, self.publish)
                self.log.event('INFO', f'sim reset seed={self.seed}')
            else:
                raise SafetyStop(f'모르는 명령: {c}')
        except SafetyStop as e:
            result = f'stopped: {e}'
            self.log.event('WARN', result)
        except Exception as e:  # noqa: BLE001 - 기록 후 계속
            result = f'error: {type(e).__name__}: {e}'
            self.log.event('ERROR', result)
        finally:
            if saved and all(saved):
                ok = self.robot.set_tool(saved[0]) and self.robot.set_tcp(saved[1])
                self.log.event('INFO' if ok else 'ERROR', f'restore tool/tcp {saved} ok={ok}')
            self.busy = False
            self.log.event('INFO', f'job {c} result={result}')
            self.status('idle', f'{c}: {result}')
            if self.backend == 'sim':
                self.publish('truth', {'cells': self.robot.truth(), 'grid': self.robot.grid()})
            if exit_after:
                self.exit_result = result
                rclpy.try_shutdown()

    def close(self):
        self.runner.stop_req = True
        if self.job and self.job.is_alive():
            self.job.join(timeout=5.0)
        summary = {'history': self.runner.history, 'strokes': self.runner.stroke_no, 'floor': self.cfg['z']['floor'],
                   'map': self.runner.map}
        if self.backend == 'sim':
            summary['truth_final'] = self.robot.truth()
        self.log.finish(getattr(self, 'exit_result', 'ok'), summary)
        if self.backend == 'real':
            self.robot.close()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = FlattenNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    except Exception as e:  # noqa: BLE001
        print(f'[flatten_node] 시작 실패: {e}')
    finally:
        if node is not None:
            node.close()
            print(f'[flatten_node] 로그: {node.log.dir}')
            node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
