"""스크래퍼 집기 → 평탄화 시작점 → drag_probe → 반납 (mode:=flatten, 기본)
   스크래퍼 집기 반복 시험 (mode:=test): 벌림 → 집는 위치 → [다묾 → 들어 올림 → 다시 내려놓음 → 벌림 → 올림] × repeat
그리퍼: 다묾 DO1, 벌림 DO3 (TP 에 설정한 벌림 폭).

이동은 전부 직선(movel)이고 위치 사이는 수직 올림 → (제자리 자세 맞춤) → 수평 → 수직 내림. 대각선으로 내려가지 않고, 회전은 travel_z 에서 제자리로만 한다.
좌표는 TCP "FLAT PLATE"(날 끝, 플랜지에서 453.5 mm) 기준이다. 시작할 때 코드가 TCP 를 FLAT PLATE 로 설정한다.
툴 무게: 스크래퍼를 안 쥐었을 때 "Tool Weight", 쥔 뒤 "Sk Weight" (팀 공용 이름은 선택만 하고 값은 바꾸지 않음).
"GripperDA_v1"은 툴 무게가 아니라 팀 공용 TCP(RG2 손가락 끝)다 (2026-12-12 실기: set_tool 로는 거부됨).

집는 위치 (TP, BASE, 2026-12-12, 스크래퍼를 잡은 자세, FLAT PLATE 기준):
  X 509.96 Y -226.99 Z 7.50 / A 171.80 B 179.02 C 172.32
  (J -24.11 28.97 63.31 -0.06 88.66 -24.04)
  관절 각도로 계산한 FLAT PLATE 위치 512.4, -226.7, 7.7 과 맞음 → 기록 당시 TCP 는 FLAT PLATE.

mode:=flatten 순서:
  1. TCP FLAT PLATE, 툴 무게 Tool Weight → 수직 올림 → 집는 위치 위 → 벌림 → 접근 높이 → 내려가 다묾
  2. 툴 무게 Sk Weight → 들어 올림 → travel_z(80) → 시작점(620, −121.5) 위 → 시작점(start_z) 까지 수직 내림
  3. action:=sweep(기본): sweep_z 의 절대 높이마다 x 를 sweep_len 만큼 당김 (drag_probe 로 힘 감시·기록, 20 N 넘으면 정지)
     sweep 전에는 start_z 높이 그대로 sweep_far_x(655)까지 +X 수평 이동해 인도 먼 쪽 끝에 붙인다. 끝나면 x 620 으로 돌아와 올린다
     action:=probe: drag_probe 를 drag_args 그대로 실행 (4단계 깊이 시험, 줄 사이 Enter 는 이 터미널에서)
     action:=flatten: 간단 평탄화 (2026-12-13 1차). surface_probe 로 flat_xs 윗면을 재서 평균 h 를 구하고
       h + flat_offset + flat_rel[i] 높이마다 양쪽에서 가운데로 쓴 뒤 다시 잰다 (사용자 지시: 한쪽으로만 쓸면 끝에만 쌓임).
         (2026-12-13 3차, 사용자 지시) 마지막 높이 전까지: 먼 쪽 벽에 붙여 flat_far_x 에 꽂고 −X 로 flat_end_x 까지
         flat_segments 구간으로 나눠 당김 (구간마다 들고, 다음 구간은 앞 구간 끝에 바로 꽂아 빈 곳 없음).
         마지막 높이: 가운데 flat_mid_x 에서 −X 로 flat_end_x 까지 당기고, 다시 flat_mid_x 에서 +X 로 flat_far_x 까지 밂.
  4. return_scraper 이면: 수직 올림 → 집는 위치 위 → 내려놓음 → 벌림 → 접근 높이 → 툴 무게 Tool Weight

실행 (실물, ws_dsr·ws_cobot1 source 후):
  ros2 run paving_flatten scraper_pick
  ros2 run paving_flatten scraper_pick --ros-args -p mode:=test
로그: logs/flatten/<시각>_scr_<mode>/ (events.log, run.json)
가상 로봇 (네임스페이스 dsr_sim):
  DSR_ROBOT_ID=dsr_sim ros2 run paving_flatten scraper_pick --ros-args -p run_drag:=false
"""
import json
import math
import os
import shlex
import subprocess
import sys
import time

import rclpy
from rclpy.signals import SignalHandlerOptions
import DR_init

from paving_flatten.run_log import RunLog

ROBOT_ID = os.environ.get("DSR_ROBOT_ID", "dsr01")   # 가상 로봇은 DSR_ROBOT_ID=dsr_sim 처럼 네임스페이스를 바꿔 실제 로봇과 섞이지 않게
ROBOT_MODEL = "m0609"
DR_init.__dsr__id = ROBOT_ID
DR_init.__dsr__model = ROBOT_MODEL

PARAMS = {
    "mode": "flatten",       # flatten | test | return (쥐고 있는 스크래퍼를 지금 위치에서 반납만)
    "pick_x": 504.96, "pick_y": -226.99, "pick_z": 7.50,     # 스크래퍼를 잡은 자세 (TP 사진 509.96 → 사용자 지시 −2.5 (12-12), −2.5 (12-13))
    "pick_a": 171.80, "pick_b": 179.02, "pick_c": 172.32,
    "approach_dz": 70.0,     # 접근 높이 = pick_z + approach_dz (77.5 ≤ travel_z). 여기서부터 수직으로 천천히 내려감
    "lift_dz": 70.0,         # 집은 뒤 들어 올리는 높이 (pick_z 기준, travel_z 보다 높으면 시작점 쪽에서 특이점)
    "travel_z": 80.0,        # 수평 이동 높이. 날 453.5 mm 를 든 채로는 높이 올리면 팔이 다 펴져 특이점에 걸린다
                             # (가상 로봇 2026-12-12, 실제 좌표 기준 최대 z: 거치대 150+, x 600→118, 620→97, 640→59, 659→37)
    "move_vel": 100.0,       # 스크래퍼를 쥐고 수평 이동·접근 높이까지 mm/s (60 → 100, 사용자 2026-12-13)
    "empty_vel": 150.0,      # 빈 그리퍼로 이동할 때 mm/s (집으러 갈 때·반납 후 올라갈 때)
    "down_vel": 10.0,        # 집으러 내려가기·들어 올리기·내려놓기·시작점 마지막 접근 mm/s
    "mode_settle": 1.0,      # 수동→자동 모드 전환 뒤 기다리는 시간 s (바로 movel 하면 무시됨)
    "grip_settle": 1.5,      # 그리퍼 열고 닫은 뒤 기다리는 시간 s
    "hold_time": 2.0,        # (test) 들어 올린 채 기다리는 시간 s
    "close_do": 1,           # 다무는 디지털 출력 번호 (DO1)
    "open_do": 3,            # 벌리는 디지털 출력 번호 (DO3: TP 에 설정한 벌림 폭)
    "repeat": 3,             # (test) 집기 → 들어 올림 → 내려놓기 반복 횟수
    "tcp_name": "FLAT PLATE",
    "tool_empty": "Tool Weight",    # 스크래퍼 안 쥠 (팀 공용 툴 무게)
    "tool_held": "Sk Weight",       # 스크래퍼 쥠
    "start_x": 620.0, "start_y": -121.5,   # 평탄화 시작점. 맵 가운데 −118.9 에서 날 +Y 면이 왼쪽 블록에 닿아 −2.6 (실기 2026-12-12). x 659 위로는 z 37 까지만 가능해 수직 접근 불가
    "start_z": 21.2,         # 계획 자갈 윗면(스터드 6.2 + 10) + 5 mm. 실측 윗면은 약 12 → 공중 약 9 mm
    "start_slow_dz": 30.0,   # 시작점 위 이 높이부터 down_vel 로 내려감
    "action": "sweep",       # sweep | probe | surface (자갈 윗면 높이 재기, surface_probe)
    "surface_args": '-p xs:="[610.0, 590.0, 545.0, 525.0]"',
    "flat_xs": [650.0, 640.0, 630.0, 620.0, 610.0, 600.0, 590.0, 580.0, 550.0, 540.0, 530.0, 520.0, 510.0, 500.0, 490.0, 480.0, 470.0, 460.0, 450.0, 440.0, 430.0, 420.0, 410.0, 400.0, 390.0, 380.0, 370.0],   # (flatten) 윗면 재는 x, 10 mm 간격 27점 (2026-12-13, 20 mm 14점에서 두 배로). 558~574 는 A 신호 계단 구간이라 560·570 뺌
    "flat_far_x": 658.0,     # (flatten) 쓸기 시작 x (먼 쪽 벽 666.9). IK(112703): x 665 에서 q3 14° 로 거의 펴짐 → 658
    "flat_mid_x": 507.0,     # (flatten) 마지막 높이에서 바깥으로 쓰기 시작하는 x. 실제 벽 354.6·659.4 의 가운데
    "flat_segments": 3,      # (flatten) 한 방향 쓸기를 나누는 구간 수 (사용자 지시 2026-12-13)
    "flat_end_x": 360.0,     # (flatten) 가까운 쪽 끝 x. 365 에서 벽까지 TCP 틈 약 10.4 (사용자 실측 2026-12-13) → 실제 벽 ≈ 354.6 (맵 x −7.5 어긋남). 360 = IK(112703) 확인 하한, 틈 약 5.4
                             # (맵 666.9) → 맵이 맞으면 벽 362.1 과 틈 2.9, 맵이 −7.5 어긋났으면 10.4. 두 경우 모두 안 닿는 값. IK: x 360 까지 해 있음
    "flat_surf_dir": "",     # (flatten) 이미 잰 윗면 로그 폴더(예 logs/flatten/20261213_155043_s04_surf). 주면 처음 재기를 건너뛰고 그 값으로 계획 (사용자 2026-12-13)
    "approve_plan": True,    # (flatten) 처음 잰 높이 지도와 쓸기 계획을 보여 주고 y 입력을 받은 뒤에만 쓴다
    "flat_fixed_z": [],      # (flatten) 쓸기 높이 z 를 직접 줄 때만 (예 [12.5, 11.0, 10.5]). 비우면 측정 T + flat_rel
    "flat_plan": True,       # (flatten) 높이 지도의 남는 곳·모자란 곳으로 경로 계획 (사용자 2026-12-13). False 면 예전 3번 쓸기
    "flat_plan_max": 6,      # (flatten) 계획 쓸기 최대 수
    "flat_plan_dz": 2.0,     # (flatten) 계획 쓸기 날 높이 = T + 이 값. 0.5 → 2.0 (사용자 2026-12-13: 돌이 커서 날 아래로 약 2 mm 끌려 나옴)
    "flat_finish_dz": 2.0,   # (flatten) 마무리 쓸기 날 높이 = T + 이 값. 0.0 → 2.0 (같은 이유)
    "flat_drag_mm": 2.0,     # (flatten) 날 아래로 끌려 나오는 깊이 추정. 계획 모델은 실제 깎이는 높이를 날 높이 − 이 값으로 본다
    "flat_finish_n": 2,      # (flatten) 마무리 쓸기 횟수. 왕복: 첫 번째는 많은 쪽 → 적은 쪽, 그다음은 번갈아 반대 방향 (사용자 2026-12-13, 이전 한 방향)
    "flat_end_margin": 20.0, # (flatten) 벽 쪽으로 밀고 나가는 쓸기는 끝 x 를 벽 쪽 끝에서 이만큼 덜 가서 든다 (쌓인 자갈이 벽 밖으로 넘치지 않게).
                             # 벽 쪽 끝에서 출발하는 쓸기는 끝에 정확히 꽂는다 (사용자 2026-12-13)
    "flat_rel": [0.0, 0.0, 0.0],   # (flatten) 측정 T 위 높이, 쓸기 높이마다. 사용자 결정(2026-12-13): 세 번 모두 측정 T 한 높이로. 이전 [2, 0.5, 0]   # (flatten) 쓸기마다 잰 평균 h 위 높이 mm, 차례대로 (항목 수 = 쓸기 횟수). 내리는 폭을 점점 줄임 (사용자 결정 2026-12-13). 이전 [2, 1, 0]
    "flat_offset": 0.0,      # (flatten) 마지막 쓸기 높이 = 잰 평균 + flat_offset
    "sweep_z": [18.2],       # sweep 마다 날 높이 (절대 z). 18.2 = 자갈 윗면(16.2) 2 mm 위, 닿지 않음 (2026-12-12 사용자)
    "sweep_far_x": 655.0,    # sweep 전 start_z 높이 그대로 +X 로 이 x 까지 가서 인도 먼 쪽 끝에 붙임 (≤ start_x 면 안 함)
                             # x 620 위로는 z 80 에서 수직으로 못 내려가서(특이점) 낮은 높이에서 수평으로 간다. 손으로 놓았던 끝 x 658.8~660
    "sweep_end_x": 520.0,    # sweep 끝 x (당기는 길이 = 시작 x − 끝 x)
    "floor_z": 6.2,          # 스터드 윗면 z
    "floor_margin": 2.0,     # sweep 은 floor_z + floor_margin (8.2) 아래로 내려가지 않음
    # 4단계 깊이 시험: 실측 자갈 윗면 z ≈ 11.3~12.7 (surface_probe 2026-12-12) 기준. 깊이 10.2/11.2 → z 11.0/10.0 (윗면 1~2 mm 아래)
    "drag_args": '-p floor_z:=6.2 -p max_depth_mm:=11.3 -p length_mm:=100.0 -p depths:="[0.0, 10.2, 11.2, 10.2, 11.2, 10.2, 11.2]"',
    "pause_at_start": True,  # 시작점에서 멈추고 Enter 를 기다림 (날 양옆 벽 틈 확인, Ctrl+C 면 중단)
    "run_drag": True,        # False 면 시작점에 두고 drag_probe 없이 반납 단계로
    "return_scraper": True,
    "log_root": "~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten",
}


def main(args=None):
    # Ctrl+C 뒤에도 서비스를 부를 수 있게 rclpy 신호 처리를 끈다 (기본은 Ctrl+C 때 context 를 닫아 정지·반납 명령이 안 감)
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node("scraper_pick", namespace=ROBOT_ID)
    DR_init.__dsr__node = node
    p = {k: node.declare_parameter(k, v).value for k, v in PARAMS.items()}
    mode = p["mode"]
    if mode == "flatten" and p["run_drag"] and p["action"] == "flatten":   # 인도 전체 길이
        if not (360.0 <= p["flat_end_x"] < p["flat_mid_x"] < p["flat_far_x"] <= 660.0) or not (1 <= p["flat_segments"] <= 6) \
                or len(p["flat_fixed_z"] or p["flat_rel"]) < 1:
            print(f"[scr] 거부: 360 ≤ flat_end_x {p['flat_end_x']} < flat_mid_x {p['flat_mid_x']} < flat_far_x {p['flat_far_x']} ≤ 660, "
                  f"1 ≤ flat_segments {p['flat_segments']} ≤ 6, flat_rel 1개 이상")
            rclpy.shutdown()
            sys.exit(2)
        p["sweep_far_x"], p["sweep_end_x"] = p["flat_far_x"], p["flat_end_x"]
    if mode == "flatten" and p["run_drag"] and p["action"] == "sweep":
        zs = [float(v) for v in p["sweep_z"]]
        z_lo = p["floor_z"] + p["floor_margin"]
        bad = [z for z in zs if z < z_lo or z > p["start_z"]]
        x0 = max(p["start_x"], p["sweep_far_x"])
        if not zs or bad or x0 > 660.0 or x0 - p["sweep_end_x"] <= 0:   # 로봇을 움직이기 전에 거부
            print(f"[scr] 거부: sweep_z {bad or zs} ({z_lo:.1f} ≤ z ≤ {p['start_z']:.1f}), 시작 x {x0} ≤ 660, 끝 x {p['sweep_end_x']} < 시작 x")
            rclpy.shutdown()
            sys.exit(2)
        depths = [round(p["start_z"] - z, 3) for z in zs]
        p["drag_args"] = (f'-p floor_z:={p["floor_z"]} -p floor_margin:={p["floor_margin"]} -p length_mm:={x0 - p["sweep_end_x"]:.1f} '
                          f'-p max_depth_mm:={max(depths) + 0.01:.2f} -p depths:="{depths}" -p test_id:=EXP-F06-SWEEP -p pause_between:=false '
                          f'-p labels:="[{", ".join(f"sweep_z{z:g}" for z in zs)}]"')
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
            movel, wait, get_current_posx, set_digital_output, set_tcp, set_tool, get_tcp, get_tool,
            set_robot_mode, get_robot_mode, check_motion, DR_BASE, DR_MV_MOD_ABS,
        )
        from DR_common2 import posx
    except ImportError as e:
        say("ERROR", f"DSR_ROBOT2 import 실패: {e}")
        log.finish(f"error: import {e}")
        return

    # 서비스가 발견되기 전에 부르면 요청이 사라져 영원히 기다린다 → 먼저 기다린다
    need = ["movel", "get_current_posx", "set_digital_output", "check_motion",
            "set_current_tcp", "set_current_tool", "get_current_tcp", "get_current_tool",
            "set_robot_mode", "get_robot_mode"]
    say("INFO", "로봇 컨트롤러 서비스 기다리는 중 (안 뜨면 bringup·dson·도메인 확인)")
    missing = [n for n in need if not getattr(DSR_ROBOT2, "_ros2_" + n).wait_for_service(timeout_sec=10.0)]
    if missing:
        say("ERROR", f"로봇 컨트롤러 서비스를 찾지 못했습니다: {missing}")
        log.finish(f"error: 서비스 없음 {missing}")
        node.destroy_node(); rclpy.shutdown(); return

    def run_node(node_name, args_, suffix):
        """하위 노드를 이 터미널에서 실행하고 (종료 코드, 새로 생긴 로그 폴더)를 돌려준다."""
        root = os.path.expanduser(p["log_root"])
        t0 = time.time()
        cmd = ["ros2", "run", "paving_flatten", node_name, "--ros-args", *shlex.split(args_),
               "-p", f"log_root:={root}"]   # 하위 노드 로그도 같은 곳에 (다른 PC·폴더에서 실행할 때, 2026-12-13)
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

    def surf_summary(d):
        """surface_probe summary.json → 점별 z 와 평균·σ·범위.
        하한(floor_z + 1)까지 내려가도 닿지 않은 점(stop_reason floor)은 자갈이 거의 없는 곳 → 하한 값으로 넣는다(위 한계).
        그 밖에 닿은 높이를 못 찾은 점은 뺀다. (실기 113131: x 585·545 가 빈 곳인데 빼서 평균이 높게 나옴)"""
        try:
            with open(os.path.join(d, "summary.json"), encoding="utf-8") as f:
                pts = json.load(f).get("points", [])
        except (OSError, TypeError, ValueError):
            return None
        empty = p["floor_z"] + 1.0
        zz = [q.get("z_contact") if q.get("z_contact") is not None else (empty if q.get("stop_reason") == "floor" else None)
              for q in pts]
        ok = [v for v in zz if v is not None]
        if not ok:
            return {"n": 0, "z": zz}
        m = sum(ok) / len(ok)
        return {"n": len(ok), "z": zz, "mean": m, "min": min(ok), "max": max(ok),
                "sd": (sum((v - m) ** 2 for v in ok) / len(ok)) ** 0.5}

    r = [p["pick_a"], p["pick_b"], p["pick_c"]]
    x, y, z = p["pick_x"], p["pick_y"], p["pick_z"]
    z_app = z + p["approach_dz"]
    z_lift = z + p["lift_dz"]

    def line(pos, vel, what):
        """직선 이동. 거부되면(-1) 바로 멈춘다.
        가상 로봇(2026-12-12)에서 movel 이 success 로 돌아왔는데 실행되지 않거나(0.1 s 반환, 위치 그대로),
        끝나기 전에 돌아오는 경우가 있었다 → 목표 1 mm 안 도착 + 정지를 확인한 뒤에만 넘어가고,
        로봇이 멈춰 있는데 목표에 없으면 같은 명령을 다시 보낸다 (최대 3번)."""
        say("INFO", f"{what} → X {pos[0]:.1f} Y {pos[1]:.1f} Z {pos[2]:.1f} ({vel:.0f} mm/s)")
        start = list(get_current_posx(DR_BASE)[0])
        t_max = math.dist(start[:3], pos[:3]) / vel * 2.0 + 10.0
        for attempt in range(1, 4):
            if movel(posx(list(pos)), vel=vel, acc=vel * 2, ref=DR_BASE, mod=DR_MV_MOD_ABS) != 0:
                raise RuntimeError(f"직선 이동 거부: {[round(v, 1) for v in pos]} (특이점·작업 범위 확인)")
            t0, idle = time.monotonic(), 0
            while True:
                c = list(get_current_posx(DR_BASE)[0])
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

    def select(kind, name):
        """TCP·툴 무게 선택. 컨트롤러가 수동 모드에서만 받아서 수동 → 선택 → 자동으로 돌린다
        (가상 로봇 2026-12-12 확인: 자동 모드에서 set_current_tcp/tool 은 success=False)."""
        setf, getf = (set_tcp, get_tcp) if kind == "tcp" else (set_tool, get_tool)
        if set_robot_mode(0) != 0:
            raise RuntimeError("수동 모드 전환 실패")
        rc_set = setf(name)
        now = getf()
        ok = rc_set == 0 and now == name
        if not ok:
            say("WARN", f"{kind} 선택: set 결과 {rc_set}, 다시 읽은 이름 {now!r}, 원한 이름 {name!r}")
        if set_robot_mode(1) != 0 or get_robot_mode() != 1:
            raise RuntimeError("자동 모드로 되돌리기 실패 — 펜던트에서 자동 모드 확인")
        wait(p["mode_settle"])   # 자동 모드로 돌린 직후 보낸 movel 은 success 로 돌아와도 실행되지 않았다 (가상 로봇 2026-12-12)
        if not ok:
            raise RuntimeError(f"{'TCP' if kind == 'tcp' else '툴 무게'} 선택 실패: {name!r} (펜던트에 이름이 있는지 확인)")
        say("INFO", f"{'TCP' if kind == 'tcp' else '툴 무게'} → {name!r}")

    def tool(name):
        select("tool", name)

    def transit(tx, ty, tz, vel_down, slow_dz=0.0, vel=None):
        """지금 위치 → 수직으로 travel_z (위든 아래든) → 수평 → 수직 내림 (마지막 slow_dz 는 vel_down).
        지금 위치가 더 높아도 travel_z 로 맞춘다: 높은 채로 수평 이동하면 먼 쪽에서 특이점에 걸린다."""
        vel = vel or p["move_vel"]
        c = list(get_current_posx(DR_BASE)[0])
        if c[0] > p["start_x"] + 1.0 and c[2] < p["travel_z"] - 1.0:
            # 먼 쪽(x > 620)에서 바로 travel_z 로 올리면 이동 거부 (실기 133746: x 650 z 21 → 80 이 3번 모두 실행 안 됨)
            # → 자갈 위 높이(start_z 이상)에서 x 620 까지 수평으로 먼저 온다
            zs_ = max(c[2], p["start_z"])
            if zs_ - c[2] > 0.5:
                line([c[0], c[1], zs_, *c[3:]], p["down_vel"], "먼 쪽: 자갈 위로 올림")
            line([p["start_x"], c[1], zs_, *c[3:]], vel, "먼 쪽: x 620 으로 수평 이동")
            c = list(get_current_posx(DR_BASE)[0])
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

    def put_back():
        transit(x, y, z_app, p["down_vel"])
        line([x, y, z, *r], p["down_vel"], "5. 수직으로 내려놓음")
        gripper(False)
        held["v"] = False
        line([x, y, z_app, *r], p["down_vel"], "6. 벌린 채 올림")   # 손잡이에서 빠지는 구간은 천천히
        tool(p["tool_empty"])

    def recover():
        """사용자 중단(Ctrl+C) 뒤 반납 (사용자 지시 2026-12-13): 멈춤 확인 → 수직으로 자갈 위로 뺌 →
        먼 쪽이면 x 620 으로 수평 이동(높은 채로 먼 쪽에서 올리면 특이점) → 평소 반납 순서."""
        say("WARN", "중단 → 스크래퍼 반납 시작 (반납 중 다시 Ctrl+C 하면 그 자리에서 멈춤)")
        try:
            from DSR_ROBOT2 import stop, DR_QSTOP
            stop(DR_QSTOP)
        except Exception as e:  # noqa: BLE001
            say("WARN", f"정지 명령 실패 ({e}) → 멈춤 확인만 함")
        t0 = time.monotonic()
        while check_motion() != 0 and time.monotonic() - t0 < 10.0:
            wait(0.2)
        c = list(get_current_posx(DR_BASE)[0])
        z1 = max(c[2], p["start_z"])   # 먼 쪽에서 확인된 높이(start_z)까지만 올림 (133746: x 650 에서 높이 올리기 거부)
        if z1 - c[2] > 0.5:
            line([c[0], c[1], z1, *c[3:]], p["down_vel"], "중단: 자갈 위로 수직으로 뺌")
        if c[0] > p["start_x"] + 1.0:
            line([p["start_x"], c[1], z1, *c[3:]], p["move_vel"], "중단: x 620 으로 수평 이동")
        put_back()

    result = "error"
    try:
        say("INFO", f"시작 툴 {get_tool()!r}, TCP {get_tcp()!r}, 위치 {[round(v, 1) for v in get_current_posx(DR_BASE)[0]]}")
        select("tcp", p["tcp_name"])
        if mode == "return":   # 오류로 스크래퍼를 쥔 채 멈췄을 때 (사용자 지시 2026-12-13). 그리퍼를 열기 전에 먼저 이 경로를 탄다
            input("[scr] 지금 그리퍼가 스크래퍼를 쥐고 있는지 눈으로 확인 후 Enter (아니면 Ctrl+C) ")
            tool(p["tool_held"])
            held["v"] = True
            recover()
            result = "ok"
            say("INFO", "결과: 반납만 완료 (mode:=return)")
            return
        tool(p["tool_empty"])

        transit(x, y, z_app, p["down_vel"], vel=p["empty_vel"])   # 빈 그리퍼
        gripper(False)

        if mode == "test":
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
            result = "ok"
            say("INFO", f"결과: 완료 ({n}번)")
            return

        # flatten: 집기 → 시작점
        line([x, y, z, *r], p["down_vel"], "1. 수직으로 천천히 내려감")
        gripper(True)
        held["v"] = True
        tool(p["tool_held"])
        line([x, y, z_lift, *r], p["down_vel"], "2. 집고 들어 올림")
        transit(p["start_x"], p["start_y"], p["start_z"], p["down_vel"], p["start_slow_dz"])
        say("INFO", "3. 평탄화 시작점 도착")
        far = p["run_drag"] and p["action"] in ("sweep", "flatten") and p["sweep_far_x"] > p["start_x"] + 0.5
        flat = {}
        if p["run_drag"] and p["action"] == "flatten":   # 1) 먼저 윗면을 재서 쓸기 높이를 정한다 (시작점 x 620 에서 출발)
            if p["pause_at_start"]:
                input("[scr] 날 양옆 벽 틈(각 약 2.5 mm), 높이 확인 후 Enter → 윗면 재기·쓸기 자동 진행 (Ctrl+C 중단) ")
                say("INFO", "사용자 시작점 확인")
            xs_arg = f'-p xs:="{[float(v) for v in p["flat_xs"]]}" -p floor_z:={p["floor_z"]}'
            if p["flat_surf_dir"]:   # 이미 잰 값 사용 (그 뒤 자갈을 건드리지 않았어야 함)
                d = os.path.abspath(os.path.expanduser(p["flat_surf_dir"]))
                rc = 0 if os.path.isfile(os.path.join(d, "summary.json")) else 1
                say("INFO", f"처음 재기 건너뜀 → 기존 윗면 로그 사용: {d} ({'있음' if rc == 0 else 'summary.json 없음'})")
            else:
                rc, d = run_node("surface_probe", xs_arg, "s04_surf")
            before = surf_summary(d)
            flat["before"] = before
            if rc != 0 or before is None or before["n"] < 3:   # 쓸지 않고 바로 반납 단계로
                say("ERROR", f"윗면 재기 실패 (rc={rc}, 유효 점 {before and before['n']}) → 쓸기 안 함")
                flat["fail"] = True
                far = False
        if flat and not flat.get("fail"):
            before = flat["before"]
            h = before["mean"]
            try:   # 사다리꼴 평균 T (surface_report 와 같은 값, 빈 곳 = floor_z + 1 포함) 를 쓴다
                from paving_flatten.surface_report import analyze
                h = analyze(d)["T"]
            except Exception as e:  # noqa: BLE001
                say("WARN", f"T 계산 실패 ({e}) → 단순 평균 {h:.2f} 사용")
            if p["flat_fixed_z"]:   # 직접 준 높이 (기본은 비어 있음)
                zs = [round(float(v), 2) for v in p["flat_fixed_z"]]
            else:
                zs = [round(h + p["flat_offset"] + float(r_), 2) for r_ in p["flat_rel"]]
            z_lo = p["floor_z"] + p["floor_margin"]
            zs = [min(max(z_, z_lo), p["start_z"] - 1.0) for z_ in zs]
            xf, xn = p["flat_far_x"], p["flat_end_x"]
            xm, nseg = p["flat_mid_x"], int(p["flat_segments"])
            depths, sx, ln, lb = [], [], [], []
            if p["flat_plan"] and not p["flat_fixed_z"]:   # 높이 지도 → 남는 곳에서 모자란 곳으로 (사용자 2026-12-13)
                from paving_flatten.plan_sweep import plan
                a_ = analyze(d)
                st_, e_left = plan([r_["x"] for r_ in a_["rows"]], [r_["z"] for r_ in a_["rows"]], h,
                                   x_min=xn, x_max=xf, max_strokes=int(p["flat_plan_max"]),
                                   cut_dz=max(0.0, p["flat_plan_dz"] - p["flat_drag_mm"]))   # 실제 깎이는 높이 = 날 높이 − 끌려 나오는 깊이
                zt = min(max(round(h + p["flat_plan_dz"], 2), z_lo), p["start_z"] - 1.0)   # 날이 생각보다 더 들어가서 T 보다 조금 위 (사용자 2026-12-13)
                dd = round(p["start_z"] - zt, 3)
                mg = float(p["flat_end_margin"])
                for s_ in st_:   # 벽 쪽 끝으로 가는 계획 쓸기도 끝 x 를 벽 앞 mg 에서 멈춤 (출발 x 는 그대로)
                    if s_["x1"] < s_["x0"]:
                        s_["x1"] = round(max(s_["x1"], xn + mg), 1)
                    else:
                        s_["x1"] = round(min(s_["x1"], xf - mg), 1)
                st_ = [s_ for s_ in st_ if abs(s_["x0"] - s_["x1"]) >= 5.0]
                for k, s_ in enumerate(st_, 1):
                    depths.append(dd)
                    sx.append(s_["x0"])
                    ln.append(round(s_["x0"] - s_["x1"], 1))
                    lb.append(f"plan{k}_{s_['from'][0]:.0f}-{s_['from'][1]:.0f}to{s_['to'][0]:.0f}-{s_['to'][1]:.0f}_z{zt:g}")
                zf = min(max(round(h + p["flat_finish_dz"], 2), z_lo), p["start_z"] - 1.0)   # 마무리: 남은 것을 T 로 정리
                df = round(p["start_z"] - zf, 3)
                from paving_flatten.plan_sweep import side_balance
                far_v, near_v = side_balance(sorted(r_["x"] for r_ in a_["rows"]), e_left, p["flat_mid_x"])
                pull = far_v >= near_v   # 첫 번째는 많은 쪽에서 적은 쪽으로 (사용자 2026-12-13)
                nf = int(p["flat_finish_n"])
                for j in range(nf):   # 왕복: 출발은 벽 쪽 끝에 정확히, 도착은 반대쪽 벽 앞 mg 에서 멈춤
                    pj = pull if j % 2 == 0 else not pull
                    depths.append(df)
                    if pj:   # −X 당기기: 먼 쪽 끝 xf 에서 출발 → 가까운 쪽 xn + mg 에서 듦
                        sx.append(xf)
                        ln.append(round(xf - (xn + mg), 1))
                    else:    # +X 밀기: 가까운 쪽 끝 xn 에서 출발 → 먼 쪽 xf − mg 에서 듦
                        sx.append(xn)
                        ln.append(round(-((xf - mg) - xn), 1))
                    lb.append(f"finish{j + 1}_{'pull' if pj else 'push'}_z{zf:g}")
                zs = [zt] * len(st_) + [zf] * nf
                flat["plan"] = {"strokes": st_, "e_after_plan": e_left, "z_plan": zt, "z_finish": zf,
                                "balance_far_near": [round(far_v, 1), round(near_v, 1)], "finish_first_dir": "-X" if pull else "+X",
                                "end_margin": mg}
                print(f"[scr] 계획 뒤 추정 남는 양: 먼 쪽(x > {p['flat_mid_x']:.0f}) {far_v:+.0f} mm², 가까운 쪽 {near_v:+.0f} mm² → "
                      f"마무리 {nf}번 왕복, 첫 번째 {'먼 쪽 → 가까운 쪽 (−X 당기기)' if pull else '가까운 쪽 → 먼 쪽 (+X 밀기)'}, z {zf:g}, "
                      f"벽 쪽 도착은 끝에서 {mg:g} mm 앞")
                for k, s_ in enumerate(st_, 1):
                    lo_ = f", 다 못 채움 {s_['left_over']:.0f} mm²" if s_["left_over"] else ""
                    print(f"[scr] 계획 {k}: 남는 곳 x {s_['from'][0]:.0f}~{s_['from'][1]:.0f} (양 {s_['vol']:.0f} mm²) → 모자란 곳 "
                          f"x {s_['to'][0]:.0f}~{s_['to'][1]:.0f}{lo_}")
                if not st_:
                    print("[scr] 계획 쓸기 없음 (남는 곳 또는 모자란 곳이 ±0.5 mm 안) → 마무리 왕복만")
            for i, z_ in enumerate([] if p["flat_plan"] and not p["flat_fixed_z"] else zs):
                dd = round(p["start_z"] - z_, 3)
                if i < len(zs) - 1:   # 한 방향: 먼 쪽 벽 → 가까운 쪽 벽, nseg 구간 (다음 구간은 앞 구간 끝에서 시작)
                    xb = [round(xf - (xf - xn) * k / nseg, 1) for k in range(nseg + 1)]
                    for k in range(nseg):
                        depths.append(dd)
                        sx.append(xb[k])
                        ln.append(round(xb[k] - xb[k + 1], 1))
                        lb.append(f"pass{i + 1}_seg{k + 1}_z{z_:g}")
                else:                 # 마지막: 가운데에서 바깥으로 (가까운 쪽 당기기, 먼 쪽 밀기)
                    depths += [dd, dd]
                    sx += [xm, xm]
                    ln += [round(xm - xn, 1), round(-(xf - xm), 1)]
                    lb += [f"pass{i + 1}_out_near_z{z_:g}", f"pass{i + 1}_out_far_z{z_:g}"]
            p["drag_args"] = (f'-p floor_z:={p["floor_z"]} -p floor_margin:={p["floor_margin"]} -p length_mm:={max(abs(v) for v in ln):.1f} '
                              f'-p max_depth_mm:={max(depths) + 0.01:.2f} -p depths:="{depths}" -p starts_x:="{sx}" -p lengths:="{ln}" '
                              f'-p test_id:=EXP-F06-FLAT -p pause_between:=false -p x_end_min:=355.0 -p skip_mm:=10.0 '
                              f'-p labels:="[{", ".join(lb)}]"')
            flat.update(target=h, passes_z=zs)
            say("INFO", f"윗면 T(사다리꼴 평균) {h:.2f}, 단순 평균 {before['mean']:.2f} (범위 {before['min']:.2f}~{before['max']:.2f}, σ {before['sd']:.2f}, {before['n']}점) "
                        f"→ 쓸기 높이 {zs} ({'직접 준 flat_fixed_z' if p['flat_fixed_z'] else ('계획 쓸기 T + flat_plan_dz, 마무리 T + flat_finish_dz' if p['flat_plan'] else '측정 T + flat_rel')})")
            if p["approve_plan"]:   # 사용자 지시(2026-12-13): 처음 잰 높이 지도를 보여 주고 승인받은 뒤에만 쓴다
                print("\n[scr] ===== 쓸기 계획 (승인 대기) =====")
                print(f"[scr] 높이 지도: 위 표 · 그림 {d}/surface_report.png")
                for k, (x0_, L_, lb_) in enumerate(zip(sx, ln, lb), 1):
                    print(f"[scr]  {k:2d}. {lb_}: x {x0_:.1f}에 꽂아 {'−X 당김' if L_ > 0 else '+X 밂'} → x {x0_ - L_:.1f}에서 듦 "
                          f"({abs(L_):.0f} mm)")
                ans = input("[scr] 이대로 쓸까요? y = 진행, 그 밖 = 쓸지 않고 스크래퍼 반납: ").strip().lower()
                if ans != "y":
                    say("WARN", f"사용자가 쓸기 계획 거부 (입력 '{ans}') → 쓸지 않고 반납")
                    flat.update(fail=True, rejected=True)
                    far = False
                else:
                    say("INFO", "사용자 쓸기 계획 승인")
        if far:   # 낮은 높이에서 먼 쪽 끝으로 (자갈 위, 닿지 않는 start_z)
            line([p["sweep_far_x"], p["start_y"], p["start_z"], *r], p["down_vel"], "3-1. 인도 먼 쪽 끝으로 수평 이동")
        if p["pause_at_start"] and not flat:
            input("[scr] 날 양옆 벽 틈(각 약 2.5 mm)" + (", 먼 쪽 끝 벽과의 틈" if far else "") + ", 높이 확인 후 Enter (Ctrl+C 중단) ")
            say("INFO", "사용자 시작점 확인")

        drag = "skip"
        if p["run_drag"] and not flat.get("fail"):
            node_name, args_ = ("surface_probe", p["surface_args"]) if p["action"] == "surface" else ("drag_probe", p["drag_args"])
            rc, d = run_node(node_name, args_, "s04_surf" if node_name == "surface_probe" else "s04_drag")
            drag = f"rc={rc}"
            if flat:
                flat["drag_dir"] = d
        if far:   # 먼 쪽에서 바로 z 80 으로 올리면 특이점 → start_z 높이로 x 620 까지 돌아온 뒤 올림
            c = list(get_current_posx(DR_BASE)[0])
            z_ret = p["start_z"] + (10.0 if flat else 0.0)   # flatten: 가운데 더미 위로 지나가게 10 mm 더 높이
            if c[2] < z_ret - 0.5:
                line([c[0], c[1], z_ret, *r], p["down_vel"], "복귀 높이로 올림")
            line([p["start_x"], p["start_y"], z_ret, *r], p["move_vel"], "x 620 으로 수평 복귀")
            if z_ret > p["start_z"] + 0.5:
                line([p["start_x"], p["start_y"], p["start_z"], *r], p["down_vel"], "start_z 로 내림")
        if flat and drag == "rc=0":   # 3) 다시 재서 전후 비교
            rc2, d2 = run_node("surface_probe", f'-p xs:="{[float(v) for v in p["flat_xs"]]}" -p floor_z:={p["floor_z"]}', "s04_surf")
            flat["after"] = surf_summary(d2)
            b, a = flat["before"], flat["after"]
            if a and a.get("n"):
                say("INFO", f"평탄화 전 σ {b['sd']:.2f} 범위 {b['max'] - b['min']:.2f} 평균 {b['mean']:.2f} → "
                            f"후 σ {a['sd']:.2f} 범위 {a['max'] - a['min']:.2f} 평균 {a['mean']:.2f} (mm, {a['n']}점)")
                for x_, zb, za in zip(p["flat_xs"], b["z"], a["z"]):
                    say("INFO", f"  x {x_:.0f}: {zb if zb is None else round(zb, 2)} → {za if za is None else round(za, 2)}")
            log.set_info(flatten=flat)

        if p["return_scraper"]:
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
    finally:
        log.finish(result)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
