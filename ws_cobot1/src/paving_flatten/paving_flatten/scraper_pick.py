"""평탄화 진행 노드 (mode:=flatten, 기본). main() 은 단계 함수의 순서만 가진다:
   들기 pick_up → [action:=flatten] 측정 measure → 계획(계획쓸기 + 기본쓸기, flatten_steps.make_plan) → 승인
   → 쓸기(drag_probe 한 번) → 재측정 measure → 내려놓기 put_back. 계산은 flatten_steps.py, 설정은 params.py.
   스크래퍼 집기 반복 시험 (mode:=test): 벌림 → 집는 위치 → [다묾 → 들어 올림 → 다시 내려놓음 → 벌림 → 올림] × repeat
그리퍼: 다묾 DO1, 벌림 DO3 (TP 에 설정한 벌림 폭).

이동은 전부 직선(movel)이고 위치 사이는 수직 올림 → (제자리 자세 맞춤) → 수평 → 수직 내림. 대각선으로 내려가지 않고, 회전은 travel_z 에서 제자리로만 한다.
좌표는 공구 끝(스크래퍼 V5 날 끝: 플랜지에서 275.3 mm, 롤러 바퀴 바닥: 315.3 mm, 실기 정정) 기준이다.
툴·TCP (2026-12-15 사용자 결정): 컨트롤러 선택을 바꾸지 않는다 (바꾸면 좌표 해석이 바뀌어 위험, 수동↔자동 전환으로 통신 끊김).
  팀 고정 툴 무게 "Tool Weight"·TCP "GripperDA_v1"(Z 280) 인지 시작할 때 확인만 하고 (다르면 움직이지 않음),
  로봇과 주고받는 자세를 tool_frame 으로 공구 끝 기준으로 바꾼다 (V5 −4.7, 롤러 +35.3 mm, 공구 축 방향).
  공구 무게(V5 0.036, 롤러 0.050 kg)는 툴 무게에 없으므로 힘은 공중 기준 대비로 본다 (하위 측정 노드가 이미 그렇게 함).

옛 테이프 스크래퍼 집는 위치 (TP, BASE, 2026-12-12, 스크래퍼를 잡은 자세, FLAT PLATE 기준. V5 는 params pick_* = X480 받침, 자세 재티칭 필요):
  X 509.96 Y -226.99 Z 7.50 / A 171.80 B 179.02 C 172.32
  (J -24.11 28.97 63.31 -0.06 88.66 -24.04)
  관절 각도로 계산한 FLAT PLATE 위치 512.4, -226.7, 7.7 과 맞음 → 기록 당시 TCP 는 FLAT PLATE.

mode:=flatten 순서:
  1. 고정 툴·TCP 확인 → 수직 올림 → 집는 위치 위 → 벌림 → 접근 높이 → 내려가 다묾
  2. 들어 올림 → travel_z(80) → 시작점(620, −121.5) 위 → 시작점(start_z) 까지 수직 내림
  3. action:=sweep(기본): sweep_z 의 절대 높이마다 x 를 sweep_len 만큼 당김 (drag_probe 로 힘 감시·기록, 20 N 넘으면 정지)
     sweep 전에는 start_z 높이 그대로 sweep_far_x(655)까지 +X 수평 이동해 인도 먼 쪽 끝에 붙인다. 끝나면 x 620 으로 돌아와 올린다
     action:=probe: drag_probe 를 drag_args 그대로 실행 (4단계 깊이 시험, 줄 사이 Enter 는 이 터미널에서)
     action:=flatten: 평탄화 (계산은 flatten_steps.py)
       ① surface_probe 로 flat_xs 27점 윗면 측정 → ② 지도·T → ③ 계획(plan_sweep, flat_planner 기본 robust)
       → ④ 계획·예상 출력, Enter 승인 (Ctrl+C = 쓸지 않고 반납) → ⑤ drag_probe 로 쓸기 → ⑥ 다시 27점 재고 전후 비교
       쓸기 중 재측정·재계획은 하지 않는다 (비전 없음, 재측정이 오래 걸림, 사용자 2026-12-13).
     action:=surface: 윗면 측정만
  4. return_scraper 이면: 수직 올림 → 집는 위치 위 → 내려놓음 → 벌림 → 접근 높이

실행 (실물, ws_dsr·ws_cobot1 source 후):
  ros2 run paving_flatten scraper_pick
  ros2 run paving_flatten scraper_pick --ros-args -p mode:=test
로그: logs/flatten/<시각>_scr_<mode>/ (events.log, run.json)
가상 로봇 (네임스페이스 dsr_sim):
  DSR_ROBOT_ID=dsr_sim ros2 run paving_flatten scraper_pick --ros-args -p run_drag:=false
"""
import math
import os
import shlex
import subprocess
import sys
import time

import rclpy
from rclpy.signals import SignalHandlerOptions
import DR_init

from paving_flatten import core
from paving_flatten import flatten_steps as fs
from paving_flatten import plan_roller as pr
from paving_flatten import tool_frame as tf
from paving_flatten.run_log import RunLog

ROBOT_ID = os.environ.get("DSR_ROBOT_ID", "dsr01")   # 가상 로봇은 DSR_ROBOT_ID=dsr_sim 처럼 네임스페이스를 바꿔 실제 로봇과 섞이지 않게
ROBOT_MODEL = "m0609"
DR_init.__dsr__id = ROBOT_ID
DR_init.__dsr__model = ROBOT_MODEL

from paving_flatten.params import PARAMS  # noqa: E402,F401  (설정값, 다른 도구가 scraper_pick.PARAMS 로도 읽음)


def probe_xs(p):
    """점 측정 x: flat_xs 에 양쪽 맨 끝(flat_far_x, flat_end_x)을 반드시 넣고 먼 쪽부터 (사용자 2026-12-14)."""
    return sorted({round(float(v), 1) for v in p["flat_xs"]} | {float(p["flat_far_x"]), float(p["flat_end_x"])}, reverse=True)


def check_start(p):
    """로봇을 움직이기 전에 설정 검사 (거부 사유 또는 None). action:=flatten 은 쓸기 범위, action:=sweep 은 drag_probe 인자도 만든다."""
    if p["mode"] != "flatten" or not p["run_drag"]:
        return None
    if p["action"] == "roll" and p["tool"] != "roller":
        return "action:=roll 은 tool:=roller 와 함께"
    if p["action"] == "flatten":   # 인도 전체 길이
        if not (360.0 <= p["flat_end_x"] < p["flat_mid_x"] < p["flat_far_x"] <= 660.0):
            return f"360 ≤ flat_end_x {p['flat_end_x']} < flat_mid_x {p['flat_mid_x']} < flat_far_x {p['flat_far_x']} ≤ 660"
        p["sweep_far_x"], p["sweep_end_x"] = p["flat_far_x"], p["flat_end_x"]
        p["flat_xs"] = probe_xs(p)   # 측정·전후 비교 모두 양 끝 포함
        if p["flat_roll_dir"]:       # 가운데는 롤러가 쟀으므로 끝점만
            if not os.path.isfile(os.path.join(os.path.expanduser(p["flat_roll_dir"]), "summary.json")):
                return f"flat_roll_dir 에 summary.json 없음: {p['flat_roll_dir']}"
            p["flat_xs"] = [float(v) for v in p["roll_point_xs"]]
    if p["action"] == "sweep":     # 단계 실험: 절대 높이 sweep_z 마다 먼 쪽 끝에서 한 번 당김
        zs = [float(v) for v in p["sweep_z"]]
        z_lo = p["floor_z"] + p["floor_margin"]
        bad = [z for z in zs if z < z_lo or z > p["start_z"]]
        x0 = max(p["start_x"], p["sweep_far_x"])
        if not zs or bad or x0 > 660.0 or x0 - p["sweep_end_x"] <= 0:
            return f"sweep_z {bad or zs} ({z_lo:.1f} ≤ z ≤ {p['start_z']:.1f}), 시작 x {x0} ≤ 660, 끝 x {p['sweep_end_x']} < 시작 x"
        depths = [round(p["start_z"] - z, 3) for z in zs]
        p["drag_args"] = (f'-p floor_z:={p["floor_z"]} -p floor_margin:={p["floor_margin"]} -p length_mm:={x0 - p["sweep_end_x"]:.1f} '
                          f'-p max_depth_mm:={max(depths) + 0.01:.2f} -p depths:="{depths}" -p test_id:=EXP-F06-SWEEP -p pause_between:=false '
                          f'-p labels:="[{", ".join(f"sweep_z{z:g}" for z in zs)}]"')
    return None


def apply_tool(p):
    """tool:=roller 면 집는 위치·시작 x·TCP·툴 무게를 roller_* 값으로 바꾼다 (자세 pick_a/b/c 는 같음: 둘 다 손가락 Y 닫힘). 오류 사유 또는 None."""
    if p["tool"] == "scraper":
        return None
    if p["tool"] != "roller":
        return f"tool 은 scraper | roller: {p['tool']!r}"
    p.update(pick_x=p["roller_pick_x"], pick_y=p["roller_pick_y"], pick_z=p["roller_pick_z"], start_x=p["roller_start_x"],
             tcp_name=p["roller_tcp_name"], tcp_pos=p["roller_tcp_pos"],
             tool_held=p["roller_tool_name"], tool_held_kg=p["roller_tool_kg"], tool_held_cog=p["roller_tool_cog"])
    return None


def register_tool_tcp(p, api):
    """F1_ 이름 TCP·툴 무게를 컨트롤러에 등록. api: add_tcp·del_tcp·add_tool·del_tool (DSR_ROBOT2, 0 = 성공).
    같은 이름이 이미 있어 만들기가 실패하면 지우고 다시 만든다. 문제 없으면 None, 아니면 사유."""
    tcp = dict(name=p["tcp_name"], pos=[float(v) for v in p["tcp_pos"]])
    tool = dict(name=p["tool_held"], weight=float(p["tool_held_kg"]),
                cog=[float(v) for v in p["tool_held_cog"]], inertia=[float(v) for v in p["tool_held_inertia"]])
    bad = core.tool_tcp_problem(tool, tcp)
    if bad:
        return bad
    jobs = [("TCP", tcp["name"], lambda: api["add_tcp"](tcp["name"], tcp["pos"]), api["del_tcp"]),
            ("툴 무게", tool["name"], lambda: api["add_tool"](tool["name"], tool["weight"], tool["cog"], tool["inertia"]), api["del_tool"])]
    for kind, name, add, delete in jobs:
        if add() != 0:
            delete(name)
            if add() != 0:
                return f"{kind} {name!r} 등록 실패 (지우고 다시 만들어도 실패)"
    return None


def main(args=None):
    # Ctrl+C 뒤에도 서비스를 부를 수 있게 rclpy 신호 처리를 끈다 (기본은 Ctrl+C 때 context 를 닫아 정지·반납 명령이 안 감)
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node("scraper_pick", namespace=ROBOT_ID)
    DR_init.__dsr__node = node
    p = {k: node.declare_parameter(k, v).value for k, v in PARAMS.items()}
    mode = p["mode"]
    err = apply_tool(p) or check_start(p)
    if err:   # 로봇을 움직이기 전에 거부
        print(f"[scr] 거부: {err}")
        rclpy.shutdown()
        sys.exit(2)
    d_tip = tf.tip_d(p["tool"])   # TCP(GripperDA_v1) → 공구 끝, 공구 축 mm
    log = RunLog(os.path.expanduser(p["log_root"]), "scr", mode, "EXP-F06-SCR", " ".join(sys.argv), {**p, "robot_id": ROBOT_ID})
    out = node.get_logger()

    def say(level, msg):
        log.event(level, msg)
        if level == "ERROR":   # rclpy 는 한 호출 위치에서 심각도를 바꾸면 예외 → 줄을 나눈다
            out.error(msg)
        elif level == "WARN":
            out.warning(msg)
        else:
            out.info(msg)

    say("INFO", f"로그 폴더: {log.dir}")
    if mode not in ("flatten", "test", "return"):
        say("ERROR", f"mode 는 flatten | test: {mode}")
        log.finish("error: mode")
        return

    try:
        import DSR_ROBOT2
        from DSR_ROBOT2 import (
            movel, wait, get_current_posx, set_digital_output, get_tcp, get_tool,
            check_motion, DR_BASE, DR_MV_MOD_ABS,
        )
        from DR_common2 import posx
    except ImportError as e:
        say("ERROR", f"DSR_ROBOT2 import 실패: {e}")
        log.finish(f"error: import {e}")
        return

    # 서비스가 발견되기 전에 부르면 요청이 사라져 영원히 기다린다 → 먼저 기다린다
    need = ["movel", "get_current_posx", "set_digital_output", "check_motion",
            "get_current_tcp", "get_current_tool"]   # 툴·TCP 는 읽기만 (2026-12-15)
    say("INFO", "로봇 컨트롤러 서비스 기다리는 중 (안 뜨면 bringup·dson·도메인 확인)")
    missing = [n for n in need if not getattr(DSR_ROBOT2, "_ros2_" + n).wait_for_service(timeout_sec=10.0)]
    if missing:
        say("ERROR", f"로봇 컨트롤러 서비스를 찾지 못했습니다: {missing}")
        log.finish(f"error: 서비스 없음 {missing}")
        node.destroy_node(); rclpy.shutdown(); return

    def run_node(node_name, args_, suffix, fmax=None):
        """하위 노드를 이 터미널에서 실행하고 (종료 코드, 새로 생긴 로그 폴더)를 돌려준다. fmax: 힘 한계 (기본 force_max_n)."""
        root = os.path.expanduser(p["log_root"])
        t0 = time.time()
        cmd = ["ros2", "run", "paving_flatten", node_name, "--ros-args", *shlex.split(args_),
               "-p", f"log_root:={root}", "-p", f"force_max_n:={float(fmax or p['force_max_n'])}"]   # 힘 한계는 params 한 곳에서   # 하위 노드 로그도 같은 곳에 (다른 PC·폴더에서 실행할 때, 2026-12-13)
        say("INFO", f"{node_name} 실행: {' '.join(cmd)}")
        proc = subprocess.Popen(cmd)   # 줄 사이 Enter 는 이 터미널에서 받는다
        try:
            rc = proc.wait()
        except KeyboardInterrupt:   # Ctrl+C 는 하위 노드에도 간다 → 하위 노드가 로봇을 멈추고 끝날 때까지 기다린다
            say("WARN", f"{node_name} 중단 → 하위 노드가 로봇을 멈출 때까지 기다림")
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            raise
        new = [os.path.join(root, n) for n in os.listdir(root) if n.endswith(suffix)
               and os.path.getmtime(os.path.join(root, n)) >= t0 - 1.0]
        d = max(new, key=os.path.getmtime) if new else None
        say("INFO" if rc == 0 else "WARN", f"{node_name} 끝 (rc={rc}). 로그 {d}")
        return rc, d

    r = [p["pick_a"], p["pick_b"], p["pick_c"]]
    x, y, z = p["pick_x"], p["pick_y"], p["pick_z"]
    z_app = z + p["approach_dz"]
    z_lift = z + p["lift_dz"]
    z_slow = z + p["dock_slow_dz"]

    def cur():
        """지금 공구 끝 자세 (로봇은 GripperDA_v1 자세를 줌)."""
        return tf.tip_from_tcp(get_current_posx(DR_BASE)[0], d_tip)

    def line(pos, vel, what):
        """직선 이동. 거부되면(-1) 바로 멈춘다.
        가상 로봇(2026-12-12)에서 movel 이 success 로 돌아왔는데 실행되지 않거나(0.1 s 반환, 위치 그대로),
        끝나기 전에 돌아오는 경우가 있었다 → 목표 1 mm 안 도착 + 정지를 확인한 뒤에만 넘어가고,
        로봇이 멈춰 있는데 목표에 없으면 같은 명령을 다시 보낸다 (최대 3번)."""
        say("INFO", f"{what} → X {pos[0]:.1f} Y {pos[1]:.1f} Z {pos[2]:.1f} ({vel:.0f} mm/s)")
        start = cur()
        t_max = math.dist(start[:3], pos[:3]) / vel * 2.0 + 10.0
        for attempt in range(1, 4):
            if movel(posx(tf.tcp_from_tip(pos, d_tip)), vel=vel, acc=vel * 2, ref=DR_BASE, mod=DR_MV_MOD_ABS) != 0:
                raise RuntimeError(f"직선 이동 거부: {[round(v, 1) for v in pos]} (특이점·작업 범위 확인)")
            t0, idle = time.monotonic(), 0
            while True:
                c = cur()
                moving = check_motion() != 0
                if not moving and math.dist(c[:3], pos[:3]) < 1.0:
                    return
                idle = 0 if moving else idle + 1
                if idle >= 5:   # 0.5 s 넘게 멈춰 있는데 목표에 없음 → 명령이 실행되지 않음
                    say("WARN", f"이동 명령이 실행되지 않음 ({attempt}/3), 현재 {[round(v, 1) for v in c[:3]]} → 다시 보냄")
                    break
                if time.monotonic() - t0 > t_max:
                    raise RuntimeError(f"도착 확인 실패 ({t_max:.0f} s): 목표 {[round(v, 1) for v in pos[:3]]}, 현재 {[round(v, 1) for v in c[:3]]}")
                wait(0.1)
        raise RuntimeError(f"이동 명령이 3번 모두 실행되지 않음: 목표 {[round(v, 1) for v in pos[:3]]}")

    def gripper(close):
        # 다묾 = close_do ON, 벌림 = open_do ON (나머지 그리퍼 출력 DO1~3 은 끔)
        on = int(p["close_do"] if close else p["open_do"])
        say("INFO", f"그리퍼 {'다묾' if close else '벌림'} (DO{on})")
        for d in (1, 2, 3):
            set_digital_output(d, 0)
        set_digital_output(on, 1)
        wait(p["grip_settle"])

    def transit(tx, ty, tz, vel_down, slow_dz=0.0, vel=None):
        """지금 위치 → 수직으로 travel_z (위든 아래든) → 수평 → 수직 내림 (마지막 slow_dz 는 vel_down).
        지금 위치가 더 높아도 travel_z 로 맞춘다: 높은 채로 수평 이동하면 먼 쪽에서 특이점에 걸린다."""
        vel = vel or p["move_vel"]
        c = cur()
        x_far = max(p["start_x"], 620.0)   # 롤러(start_x 570)로 받침(x 572)에서 출발할 때 낮게 수평 이동하던 것 막음 (20261216_073101)
        if c[0] > x_far + 1.0 and c[2] < p["travel_z"] - 1.0:
            # 먼 쪽(x > 620)에서 바로 travel_z 로 올리면 이동 거부 (실기 133746: x 650 z 21 → 80 이 3번 모두 실행 안 됨)
            # → 자갈 위 높이(start_z 이상)에서 x 620 까지 수평으로 먼저 온다
            zs_ = max(c[2], p["start_z"])
            if zs_ - c[2] > 0.5:
                line([c[0], c[1], zs_, *c[3:]], p["down_vel"], "먼 쪽: 자갈 위로 올림")
            line([x_far, c[1], zs_, *c[3:]], vel, "먼 쪽: x 620 으로 수평 이동")
            c = cur()
        zt = max(tz + slow_dz, p["travel_z"])
        if abs(zt - c[2]) > 1.0:
            line([c[0], c[1], zt, *c[3:]], vel, "수직으로 올림" if zt > c[2] else "수직으로 이동 높이까지 내림")
        if any(abs(a - b) > 0.5 for a, b in zip(c[3:], r)):
            line([c[0], c[1], zt, *r], vel, "제자리에서 자세 맞춤")   # 회전은 안전 높이·제자리에서만
        if math.dist(c[:2], [tx, ty]) > 1.0:
            line([tx, ty, zt, *r], vel, "수평 이동")
        if zt - (tz + slow_dz) > 1.0:
            line([tx, ty, tz + slow_dz, *r], vel, "수직으로 내림")
        if slow_dz > 0:
            line([tx, ty, tz, *r], vel_down, "천천히 내림")

    held = {"v": False}   # 스크래퍼를 쥐고 있는지 (중단 시 반납 판단)

    # ===== 단계: 들기 =====
    def to_pick_open():
        """빈 그리퍼로 집는 위치 위(접근 높이) → 벌림."""
        transit(x, y, z_app, p["down_vel"], vel=p["empty_vel"])
        gripper(False)

    def pick_up():
        """들기: 내려가 다묾 → 들어 올림 → 시작점(620, start_y, start_z). 툴 무게는 바꾸지 않음 (2026-12-15)."""
        line([x, y, z_slow, *r], p["empty_vel"], "1. 받침 바로 위까지 내려감")
        line([x, y, z, *r], p["down_vel"], "1. 수직으로 천천히 내려감")
        gripper(True)
        held["v"] = True
        line([x, y, z_slow, *r], p["down_vel"], "2. 집고 받침에서 천천히 뺌")   # 그 위는 transit 이 travel_z 까지 빠르게
        z0 = p["flat_probe_z"] if p["action"] == "flatten" and p["flat_roll_dir"] else p["start_z"]   # 모래 높이를 알기 전이라 더 높게
        transit(p["start_x"], p["start_y"], z0, p["down_vel"], p["start_slow_dz"])
        say("INFO", "3. 평탄화 시작점 도착")

    def grip_test():
        """mode:=test: 집기 → 들어 올림 → 내려놓기 → 벌림 × repeat."""
        n = int(p["repeat"])
        for k in range(1, n + 1):
            say("INFO", f"--- {k}/{n}번째 ---")
            line([x, y, z, *r], p["down_vel"], "수직으로 천천히 내려감")
            gripper(True)
            line([x, y, z_lift, *r], p["down_vel"], "집고 들어 올림")
            wait(p["hold_time"])
            line([x, y, z, *r], p["down_vel"], "다시 내려놓음")
            gripper(False)
            line([x, y, z_app, *r], p["down_vel"], "벌린 채 올림")
        return n

    # ===== 단계: 측정 =====
    def measure():
        """측정: flat_probe_z 로 올린 뒤 surface_probe 로 flat_xs 윗면 → start_z 로 내림 → (rc, 로그 폴더, 요약).
        surface_probe 는 지금 높이에서 내려가기 시작한다 (사용자 2026-12-14: 점 찍을 때 더 높게, 쓸기 시작 높이는 그대로)."""
        c = cur()
        if p["flat_probe_z"] - c[2] > 0.5:
            line([c[0], c[1], p["flat_probe_z"], *c[3:]], p["down_vel"], "점 측정 높이로 올림")
        rc, d = run_node("surface_probe", f'-p xs:="{[float(v) for v in p["flat_xs"]]}" -p floor_z:={p["floor_z"]}', "s04_surf")
        c = cur()
        if c[2] - p["start_z"] > 0.5 and not p["flat_roll_dir"]:
            line([c[0], c[1], p["start_z"], *c[3:]], p["down_vel"], "쓸기 시작 높이(start_z)로 내림")
        return rc, d, fs.summarize_surface(d, p["floor_z"])

    # ===== 단계: 쓸기 (계획쓸기 + 기본쓸기를 drag_probe 한 번으로) =====
    def to_far_end():
        """자갈 위 start_z 높이 그대로 인도 먼 쪽 끝으로 (x 620 위로는 높은 곳에서 수직 접근 불가)."""
        line([p["sweep_far_x"], p["start_y"], p["start_z"], *r], p["down_vel"], "3-1. 인도 먼 쪽 끝으로 수평 이동")

    def back_to_start(dz):
        """먼 쪽에서 바로 z 80 으로 올리면 특이점 → start_z + dz 높이로 x 620 까지 돌아온 뒤 start_z 로."""
        c = cur()
        z_ret = p["start_z"] + dz
        if c[2] < z_ret - 0.5:
            line([c[0], c[1], z_ret, *r], p["down_vel"], "복귀 높이로 올림")
        line([p["start_x"], p["start_y"], z_ret, *r], p["move_vel"], "x 620 으로 수평 복귀")
        if z_ret > p["start_z"] + 0.5:
            line([p["start_x"], p["start_y"], p["start_z"], *r], p["down_vel"], "start_z 로 내림")

    def confirm_start(text=None, far=False):
        if not p["interactive"]:
            say("INFO", "시작점 확인 생략 (interactive:=false, 자동 진행)")
            return
        input(text or ("[scr] 날 양옆 벽 틈(각 약 2.5 mm)" + (", 먼 쪽 끝 벽과의 틈" if far else "") + ", 높이 확인 후 Enter (Ctrl+C 중단) "))
        say("INFO", "사용자 시작점 확인")

    # ===== 평탄화 (action:=flatten): 측정 → 계획(계획쓸기 + 기본쓸기) → 승인 → 쓸기 → 재측정 =====
    def flatten():
        flat = {}
        if p["pause_at_start"]:
            confirm_start("[scr] 날 양옆 벽 틈(각 약 2.5 mm), 높이 확인 후 Enter → 윗면 재기·쓸기 자동 진행 (Ctrl+C 중단) ")
        if p["flat_surf_dir"]:   # 이미 잰 값 사용 (그 뒤 자갈을 건드리지 않았어야 함)
            d = os.path.abspath(os.path.expanduser(p["flat_surf_dir"]))
            rc = 0 if os.path.isfile(os.path.join(d, "summary.json")) else 1
            say("INFO", f"처음 재기 건너뜀 → 기존 윗면 로그 사용: {d} ({'있음' if rc == 0 else 'summary.json 없음'})")
            before = fs.summarize_surface(d, p["floor_z"])
        else:
            rc, d, before = measure()
        flat["before"] = before
        if rc != 0 or before is None or before["n"] < 3:   # 쓸지 않고 바로 반납 단계로
            say("ERROR", f"윗면 재기 실패 (rc={rc}, 유효 점 {before and before['n']}) → 쓸기 안 함")
            return "skip"
        rolled = bool(p["flat_roll_dir"])
        if rolled:   # 롤러 지도 + 스크래퍼 끝점 → 90° 쓸기 + 길이 쓸기
            say("INFO", "계획 계산 중 (약 20초)")
            try:
                pl = pr.plan(*pr.load(os.path.expanduser(p["flat_roll_dir"]), d, p), p)
            except (ValueError, OSError, KeyError) as e:
                say("ERROR", f"계획 실패 ({e}) → 쓸기 안 함")
                return "skip"
            p["start_z"] = pl["start_z"]   # 높은 더미가 있으면 쓸기 시작 높이를 올림
            pl["drag_args"] = pr.drag_args(pl, p, pause=p["flat_pause"])
            pr.plot(pl, os.path.join(log.dir, "plan.png"))
            say("INFO", f"계획 그림 {log.dir}/plan.png")
        else:
            pl = fs.make_plan(d, p)   # 지도·T → 계획쓸기 + 기본쓸기
        flat["plan"] = dict(pl["info"], sweeps=pl["sweeps"], y_sweeps=pl.get("y_sweeps", []), T=round(pl["T_plan"], 3), predict=pl["predict"],
                            warnings=pl.get("warnings", []))
        flat.update(target=pl["T"], passes_z=[s_["z"] for s_ in pl["sweeps"]])
        for ln_ in ([] if rolled else fs.plan_lines(pl, before, p)):
            print(ln_)
        log.set_info(flatten=flat)   # live_view 가 승인 전에 계획·예상을 그린다
        say("INFO", f"윗면 T(사다리꼴 평균) {pl['T']:.2f}, 단순 평균 {before['mean']:.2f} (범위 {before['min']:.2f}~{before['max']:.2f}, "
                    f"σ {before['sd']:.2f}, {before['n']}점) → 계획 {pl['info']['planner']}, 쓸기 {len(pl['sweeps'])}번, 날 z {flat['passes_z']}")
        if p["approve_plan"]:   # 승인 (사용자 지시 2026-12-13): 처음 잰 높이 지도를 보여 주고 승인받은 뒤에만 쓴다
            for ln_ in (pr.lines(pl) if rolled else fs.approval_lines(pl, d)):
                print(ln_)
            try:   # Enter = 진행, Ctrl+C = 쓸지 않고 반납 (사용자 지시 2026-12-13)
                if p["interactive"]:
                    input("[scr] 이대로 쓸까요? Enter = 진행, Ctrl+C = 쓸지 않고 스크래퍼 반납: ")
                    say("INFO", "사용자 쓸기 계획 승인 (Enter)")
                else:
                    say("INFO", "쓸기 계획 자동 승인 (interactive:=false, 승인은 호출한 쪽 책임)")
            except (KeyboardInterrupt, EOFError):
                print()
                say("WARN", "사용자가 쓸기 계획 거부 (Ctrl+C) → 쓸지 않고 반납")
                return "skip"
        far = not rolled and p["sweep_far_x"] > p["start_x"] + 0.5   # sweep_far_x = flat_far_x (check_start)
        if far:
            to_far_end()
        if rolled:   # 90° 쓸기는 시작점에서 z 80 으로 올리므로 x 620 에서 시작 (먼 쪽에서는 높이 올리기 거부)
            c = cur()
            line([c[0], c[1], p["flat_probe_z"], *r], p["down_vel"], "모래 위로 올림")
            line([p["start_x"], p["start_y"], p["flat_probe_z"], *r], p["move_vel"], "쓸기 시작점으로 수평 이동")
            line([p["start_x"], p["start_y"], p["start_z"], *r], p["down_vel"], "start_z 로 내림")
        rc, flat["drag_dir"] = run_node("drag_probe", pl["drag_args"], "s04_drag")
        if far:
            back_to_start(10.0)   # 가운데 더미 위로 지나가게 10 mm 더 높이
        if rolled:   # 롤러 구간은 flatten_all 이 롤러로 다시 잼. 롤러가 못 가는 양 끝은 반납 전에 스크래퍼로 (사용자 2026-12-16)
            flat["drag_rc"], flat["surf_dir"] = rc, d
            if rc == 0 and p["flat_after"]:
                c = cur()                # 쓸린 더미 위로 올린 뒤, 처음 잴 때와 같은 길·자세로 시작점에 (90° 쓸기로 끝났어도 안전 높이에서 자세 맞춤)
                if p["flat_probe_z"] - c[2] > 0.5:
                    line([c[0], c[1], p["flat_probe_z"], *c[3:]], p["down_vel"], "더미 위로 올림")
                transit(p["start_x"], p["start_y"], p["flat_probe_z"], p["down_vel"], p["start_slow_dz"])
                rc, flat["surf_after_dir"], flat["after"] = measure()
                flat["after_rc"] = rc
            log.set_info(flatten=flat)
            return f"rc={rc}"
        if rc == 0:           # 다시 재서 전후 비교
            _, _, flat["after"] = measure()
            if flat["after"] and flat["after"].get("n"):
                for ln_ in fs.compare_lines(flat["before"], flat["after"], p["flat_xs"]):
                    say("INFO", ln_)
            log.set_info(flatten=flat)
        return f"rc={rc}"

    # ===== 단계 실험 (action:=sweep / probe / surface) =====
    def experiment(action):
        far = action == "sweep" and p["sweep_far_x"] > p["start_x"] + 0.5
        if far:
            to_far_end()
        if p["pause_at_start"]:
            confirm_start(far=far)
        if action == "surface":
            rc, _ = run_node("surface_probe", p["surface_args"], "s04_surf")
        elif action == "roll":   # 롤러 측정 (ROLL 시험). roller_map 도 고정 툴·TCP 확인만, 자세는 바퀴 맨 아래 기준
            rc, _ = run_node("roller_map", p["roll_args"], "s05_roll",
                             fmax=p["roll_force_max_n"])
        else:
            rc, _ = run_node("drag_probe", p["drag_args"], "s04_drag")
        if far:
            back_to_start(0.0)
        return f"rc={rc}"

    # ===== 단계: 내려놓기 =====
    def put_back():
        """내려놓기: 집는 위치 위 → 내려놓음 → 벌림 → 올림."""
        transit(x, y, z_slow, p["down_vel"])
        line([x, y, z, *r], p["down_vel"], "5. 수직으로 내려놓음")
        gripper(False)
        held["v"] = False
        line([x, y, z_slow, *r], p["down_vel"], "6. 벌린 채 올림")   # 손잡이에서 빠지는 구간은 천천히
        line([x, y, p["travel_z"], *r], p["empty_vel"], "7. 이동 높이로 올림")

    def recover():
        """사용자 중단(Ctrl+C) 뒤 반납 (사용자 지시 2026-12-13): 멈춤 확인 → 수직으로 자갈 위로 뺌 →
        먼 쪽이면 x 620 으로 수평 이동(높은 채로 먼 쪽에서 올리면 특이점) → 평소 반납 순서."""
        say("WARN", "중단 → 스크래퍼 반납 시작 (반납 중 다시 Ctrl+C 하면 그 자리에서 멈춤)")
        try:   # DSR_ROBOT2 에는 stop 이 없음 (실기 191216 import 실패) → motion/move_stop 직접 (stop_mode 1 = QSTOP, robot.py 와 같음)
            from dsr_msgs2.srv import MoveStop
            cli = node.create_client(MoveStop, "dsr_controller2/motion/move_stop")   # 노드 이름공간 dsr01 기준 (DSR_ROBOT2 접두사와 같음, 실기 212658: motion/move_stop 은 없음)
            if not cli.wait_for_service(timeout_sec=1.0):
                raise RuntimeError("dsr_controller2/motion/move_stop 서비스 없음")
            fut = cli.call_async(MoveStop.Request(stop_mode=1))
            rclpy.spin_until_future_complete(node, fut, timeout_sec=1.0)
            say("INFO", f"정지 명령 (QSTOP) 결과 {fut.result() and fut.result().success}")
        except Exception as e:  # noqa: BLE001
            say("WARN", f"정지 명령 실패 ({e}) → 멈춤 확인만 함")
        t0 = time.monotonic()
        while check_motion() != 0 and time.monotonic() - t0 < 10.0:
            wait(0.2)
        c = cur()
        z1 = max(c[2], p["start_z"])   # 먼 쪽에서 확인된 높이(start_z)까지만 올림 (133746: x 650 에서 높이 올리기 거부)
        if z1 - c[2] > 0.5:
            line([c[0], c[1], z1, *c[3:]], p["down_vel"], "중단: 자갈 위로 수직으로 뺌")
        if c[0] > p["start_x"] + 1.0:
            line([p["start_x"], c[1], z1, *c[3:]], p["move_vel"], "중단: x 620 으로 수평 이동")
        put_back()

    def check_fixed():
        """움직이기 전 검사 (읽기만, 모드 전환 없음): 툴·TCP 이름이 팀 고정값이고 TCP 가 플랜지에서 [0, 0, 280] 인지.
        플랜지 자세는 read_data_rt 의 actual_flange_position (DSR_ROBOT2 get_current_tool_flange_posx 는 이 드라이버에서 TCP 자세를 줌)."""
        info = tf.fixed_info(p["tool"])
        bad = tf.names_problem((get_tool(), get_tcp()))
        if bad:
            return bad, info
        from dsr_msgs2.srv import ReadDataRt
        cli = node.create_client(ReadDataRt, "dsr_controller2/realtime/read_data_rt")   # 노드 이름공간 dsr01 기준 (move_stop 과 같음)
        pair = None
        if cli.wait_for_service(timeout_sec=5.0):
            for _ in range(3):
                fut = cli.call_async(ReadDataRt.Request())
                rclpy.spin_until_future_complete(node, fut, timeout_sec=2.0)
                if fut.done() and fut.result() is not None:
                    dd = fut.result().data
                    pair = ([float(v) for v in dd.actual_tcp_position], [float(v) for v in dd.actual_flange_position])
                    break
        return tf.check_pair(pair, info), info

    # ===== 순서 =====
    result = "error"
    try:
        bad, info = check_fixed()
        log.set_info(fixed_frame=info)
        say("INFO", f"고정 툴·TCP 확인: {info}")
        if bad:
            raise RuntimeError(bad)
        say("INFO", f"시작 위치 (공구 끝 {p['tool']}) {[round(v, 1) for v in cur()]}")
        if mode == "return":   # 오류로 스크래퍼를 쥔 채 멈췄을 때 (사용자 지시 2026-12-13). 그리퍼를 열기 전에 먼저 이 경로를 탄다
            if p["interactive"]:
                input("[scr] 지금 그리퍼가 스크래퍼를 쥐고 있는지 눈으로 확인 후 Enter (아니면 Ctrl+C) ")
            else:
                say("WARN", "쥐고 있는지 확인 생략 (interactive:=false) → 쥐고 있다고 보고 반납")
            held["v"] = True
            recover()
            result = "ok"
            say("INFO", "결과: 반납만 완료 (mode:=return)")
            return
        to_pick_open()
        if mode == "test":
            n = grip_test()
            result = "ok"
            say("INFO", f"결과: 완료 ({n}번)")
            return
        pick_up()                                   # 들기
        if not p["run_drag"]:                       # 시작점까지만
            if p["pause_at_start"]:
                confirm_start()
            drag = "skip"
        elif p["action"] == "flatten":              # 측정 → 계획쓸기 + 기본쓸기 → 재측정
            drag = flatten()
        else:                                       # 단계 실험
            drag = experiment(p["action"])
        if p["return_scraper"]:                     # 내려놓기
            put_back()
        result = "ok"
        say("INFO", f"결과: 완료 (drag {drag}, 반납 {bool(p['return_scraper'])})")
    except KeyboardInterrupt:
        result = "user_stop"
        say("WARN", "결과: 사용자 중단")
        if held["v"] and p["return_scraper"]:
            try:
                recover()
                result = "user_stop_returned"
                say("INFO", "중단 후 스크래퍼 반납 완료")
            except KeyboardInterrupt:
                say("WARN", "반납 중 다시 중단 → 그 자리에서 멈춤. 펜던트로 회수")
            except Exception as e:  # noqa: BLE001
                say("ERROR", f"중단 후 반납 실패 ({e}) → 펜던트로 회수")
    except Exception as e:
        result = f"error: {e}"
        say("ERROR", f"결과: 정지 ({e})")
        try:   # 멈춘 위치 기록 (184421: 거부된 내림이 어디서 멈췄는지 알 수 없었음)
            say("INFO", f"멈춘 위치 {[round(v, 2) for v in cur()]}, 움직임 {check_motion()}")
        except Exception as e2:  # noqa: BLE001
            say("WARN", f"멈춘 위치 읽기 실패 ({e2})")
    finally:
        log.finish(result)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
