"""scraper_pick 단계 함수 정리 전(커밋 f3db587)·후 로봇 동작 순서 비교 — 가짜 로봇 (2026-12-13).

가짜 rclpy / DR_init / DSR_ROBOT2 / subprocess.Popen / input 으로 main() 을 돌리고,
movel 목표·속도, 그리퍼 DO, TCP·툴 선택, 하위 노드 명령, 입력 프롬프트를 순서대로 기록해 두 판을 비교한다.
하위 노드: surface_probe 는 실측 로그(처음 155043, 다시 113721)를 복사해 새 폴더로, drag_probe 는 빈 폴더.
실행: python3 flow_compare.py   (ROS·ws_cobot1 install source 뒤)
"""
import builtins
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.dirname(HERE)
SURF = [os.path.join(LOGS, '20261213_155043_s04_surf'), os.path.join(LOGS, '20261213_113721_s04_surf')]
REC = []


class Robot:
    def __init__(self):
        self.pos = [500.0, -200.0, 150.0, 171.8, 179.02, 172.32]
        self.tool, self.tcp = 'Tool Weight', 'GripperDA_v1'


R = Robot()


def fake_modules(over):
    rclpy = types.ModuleType('rclpy')
    sig = types.ModuleType('rclpy.signals')
    sig.SignalHandlerOptions = types.SimpleNamespace(NO=0)

    class Node:
        def declare_parameter(self, k, v):
            return types.SimpleNamespace(value=over.get(k, v))

        def get_logger(self):
            return types.SimpleNamespace(info=lambda m: None, warning=lambda m: None, error=lambda m: None)

        def destroy_node(self):
            pass
    rclpy.init = lambda **k: None
    rclpy.create_node = lambda *a, **k: Node()
    rclpy.ok = lambda: True
    rclpy.shutdown = lambda: None
    rclpy.signals = sig
    dr_init = types.ModuleType('DR_init')
    dsr = types.ModuleType('DSR_ROBOT2')

    def movel(pos, vel, acc, ref, mod):
        REC.append(('movel', [round(v, 2) for v in pos], round(vel, 2)))
        R.pos = list(pos)
        return 0

    def setdo(n, v):
        REC.append(('do', n, v))

    def set_tool(n):
        REC.append(('tool', n))
        R.tool = n
        return 0

    def set_tcp(n):
        REC.append(('tcp', n))
        R.tcp = n
        return 0
    for k, v in dict(movel=movel, wait=lambda t: None, get_current_posx=lambda ref: (list(R.pos), 0), set_digital_output=setdo,
                     set_tcp=set_tcp, set_tool=set_tool, get_tcp=lambda: R.tcp, get_tool=lambda: R.tool,
                     set_robot_mode=lambda m: 0, get_robot_mode=lambda: 1, check_motion=lambda: 0, DR_BASE=0, DR_MV_MOD_ABS=0,
                     stop=lambda m: REC.append(('stop', m)), DR_QSTOP=1).items():
        setattr(dsr, k, v)
    for n in ["movel", "get_current_posx", "set_digital_output", "check_motion", "set_current_tcp", "set_current_tool",
              "get_current_tcp", "get_current_tool", "set_robot_mode", "get_robot_mode"]:
        setattr(dsr, '_ros2_' + n, types.SimpleNamespace(wait_for_service=lambda timeout_sec: True))
    common = types.ModuleType('DR_common2')
    common.posx = lambda l: list(l)
    sys.modules.update({'rclpy': rclpy, 'rclpy.signals': sig, 'DR_init': dr_init, 'DSR_ROBOT2': dsr, 'DR_common2': common})


def run(path, name, over, inputs, rcs, root):
    REC.clear()
    R.__init__()
    fake_modules(dict(over, log_root=root))
    surf_i = iter(SURF)
    rc_i = iter(rcs)

    class Popen:
        def __init__(self, cmd):
            node = cmd[3]
            REC.append(('run', node, ' '.join(c for c in cmd[4:] if not c.startswith('log_root:='))))
            d = os.path.join(root, f"{time.time_ns()}_{'s04_surf' if node == 'surface_probe' else 's04_drag'}")
            if node == 'surface_probe':
                shutil.copytree(next(surf_i), d)
            else:
                os.makedirs(d)
            os.utime(d)
            self.rc = next(rc_i)

        def wait(self, timeout=None):
            return self.rc
    subprocess.Popen = Popen
    ins = iter(inputs)

    def fake_input(prompt=''):
        REC.append(('input', prompt))
        v = next(ins)
        if v == '^C':
            raise KeyboardInterrupt
        return v
    builtins.input = fake_input
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.argv = ['scraper_pick']
    try:
        m.main()
    except SystemExit as e:
        REC.append(('exit', e.code))
    return list(REC)


CASES = [
    ('flatten_승인', dict(action='flatten', flat_planner='ot'), ['', ''], [0, 0, 0]),
    ('flatten_거부', dict(action='flatten', flat_planner='ot'), ['', '^C'], [0]),
    ('flatten_측정실패', dict(action='flatten', flat_planner='ot'), [''], [1]),
    ('flatten_쓸기실패', dict(action='flatten', flat_planner='ot'), ['', ''], [0, 1]),
    ('flatten_승인없음', dict(action='flatten', flat_planner='ot', approve_plan=False, pause_at_start=False), [], [0, 0, 0]),
    ('flatten_저장지도', dict(action='flatten', flat_planner='ot', flat_surf_dir=SURF[0]), ['', ''], [0, 0]),
    ('sweep', dict(action='sweep'), [''], [0]),
    ('probe', dict(action='probe'), [''], [0]),
    ('surface', dict(action='surface'), [''], [0]),
    ('run_drag_false', dict(action='flatten', run_drag=False), [''], []),
    ('test', dict(mode='test', repeat=2), [], []),
    ('return', dict(mode='return'), [''], []),
    ('flatten_범위거부', dict(action='flatten', flat_far_x=700.0), [], []),
]


def main():
    log = open(os.path.join(HERE, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} flow_compare start, cases {len(CASES)}\n")
    old = os.path.join(HERE, 'scraper_pick_f3db587.py')
    new = os.path.join(os.path.expanduser('~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/ws_cobot1/src/paving_flatten/paving_flatten'), 'scraper_pick.py')
    bad = 0
    out = []
    real_input, real_popen = builtins.input, subprocess.Popen
    try:
        for name, over, inputs, rcs in CASES:
            with tempfile.TemporaryDirectory() as r1, tempfile.TemporaryDirectory() as r2:
                a = run(old, 'scr_old', over, inputs, rcs, r1)
                b = run(new, 'scr_new', over, inputs, rcs, r2)
            same = a == b
            bad += not same
            out.append(f"{name}: {'same' if same else 'DIFF'} (기록 {len(a)} / {len(b)}, movel {sum(e[0] == 'movel' for e in b)}, "
                       f"run {[e[1] for e in b if e[0] == 'run']})")
            if not same:
                for k, (x, y) in enumerate(zip(a + [None] * len(b), b + [None] * len(a))):
                    if x != y:
                        out.append(f"   첫 차이 #{k}: 전 {x}\n                후 {y}")
                        break
    finally:
        builtins.input, subprocess.Popen = real_input, real_popen
    out.append(f"diff {bad} / {len(CASES)}")
    txt = '\n'.join(out)
    print(txt)
    open(os.path.join(HERE, 'flow_compare.txt'), 'w', encoding='utf-8').write(txt + '\n')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} flow_compare end, diff {bad}\n")
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
