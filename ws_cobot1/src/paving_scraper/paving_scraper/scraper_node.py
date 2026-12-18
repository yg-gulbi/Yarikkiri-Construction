"""② 바닥 평탄화 노드: 요청을 받으면 스크래퍼 집기 → 평탄화(빠른 / 정밀) → 제자리에 내려놓기.

스크래퍼·좌표 (12-15): 알고리즘·순서는 파트1 feat/part1-flatten-v2-scraper-integration 그대로, 좌표는 TCP GripperDA_v1 기준.
  TCP 를 바꾸지 않는다 (강사님: da_v1 ↔ F1_V5_TCP 왕복은 오류를 부를 수 있음). 시작할 때 GripperDA_v1 인지 확인만.
  새 스크래퍼 실측: 받침 (573.87, −222.85, 3.92), 바닥 z 11.79 (날이 닿을 때 손가락 z), y 아래 −120.15 / 위 153.11, x 654 ↔ 361.
  모드 차이는 알고리즘뿐이다.
  (예전 스크래퍼 값은 scraper_sweep.py 단독 실행용으로만 남김)

모드 (12-15, 요청의 "mode")
  fast    (기본) 빠른 모드: 정해진 날 높이(fast_work_z 12.6)로 왕복 passes 회. 측정 없음.
          1방향을 1회로 센다: passes 4 = 슥(먼 쪽→가까운 쪽) · 삭 · 슥 · 삭. 10 mm/s, 1회 약 29 s.
  precise 정밀 모드: 30점 높이 재기(힘 접촉) → 쓸기 계획(robust, 12가지 가정) → 계획대로 쓸기 → 다시 재기.
          feat 알고리즘 (flat_plan.py 계산, flat_precise.py 로봇 동작). 인도 하나 수십 분.
실기 미검증 (두 모드 모두 V5 로는 이 노드에서 안 돌려 봄) — docs/parts/flatten/정밀모드.md
이동은 전부 movel (끝날 때까지 기다림), 위치 사이는 수직 올림 → 수평 Y → 수평 X → 수직 내림.
정밀 모드의 재기·쓸기만 amovel + 힘 감시.

토픽 (std_msgs/String JSON)
  /paving/flat_request  관제 → 평탄화  {"id": 번호, "mode": "fast"|"precise", "passes": 4, "areas": ["upper", "lower"]}
                        mode: 없으면 "fast". passes 는 fast 에서만 씀
                        areas: 긁을 인도 (12-14). 없으면 ["lower"] (티칭한 자리). 인도마다 passes 회씩
  /paving/flat_cmd      관제 → 평탄화  {"id": 번호, "cmd": "cancel" | "pause" | "resume"}
                        cancel: 지금 긁기가 끝나면 멈추고 스크래퍼를 제자리에 내려놓음
                        pause/resume: 다음 동작 전에 멈춤 / 이어서
  /paving/flat_status   평탄화 → 관제  (transient_local, 바뀔 때 + 0.5초마다)
    {"state": "idle"|"running"|"done"|"stopped"|"failed", "id", "passes", "pass_done",
     "progress": 이번 긁기 0~1, "tool": "보관"|"집는 중"|"집음"|"반납 중", "msg", "seq",
     "mode": "fast"|"precise", "area": "upper"|"lower"|null,
     정밀 모드만 채움 (fast 에서는 null):
     "phase": "measure"(재기)|"plan"(계획)|"sweep"(쓸기)|"remeasure"(다시 재기)|null,
     "step", "steps": 재기 중 점 번호 / 점 수,  passes·pass_done: 쓸기 단계에서는 이번 인도의 계획 쓸기 수 / 한 수
     "before_sd", "predict_sd", "after_sd": 이번 인도의 평탄화 전 σ / 계획 예상 σ / 후 σ (mm)
     "results": {"lower": {"before": {n, mean, sd, range}, "after": {...}, "plan_n": 쓸기 수}, ...}}
  정밀 모드 결과 전체(점별 높이, 계획)는 ~/c1_logs/flatten/<시각>_precise.json 에도 남는다.

실행:  ros2 run paving_scraper scraper_node
       ros2 run paving_scraper scraper_node --ros-args -p fast_work_z:=13.0   (빠른 모드 날 높이)
       ros2 run paving_scraper scraper_node --ros-args -p prec_floor_z:=6.2   (바닥 z)
시험: ros2 topic pub --once /paving/flat_request std_msgs/msg/String '{data: "{\\"id\\": 1, \\"mode\\": \\"precise\\"}"}'
"""
import json
import os
import time

import rclpy
import DR_init
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import String

from paving_scraper.flat_precise import PRECISE_PARAMS, ForceLimit, Precise
from paving_scraper.scraper_sweep import PARAMS as SWEEP_PARAMS

ROBOT_ID = "dsr01"
ROBOT_MODEL = "m0609"
DR_init.__dsr__id = ROBOT_ID
DR_init.__dsr__model = ROBOT_MODEL

REQ_TOPIC = "/paving/flat_request"
CMD_TOPIC = "/paving/flat_cmd"
STATUS_TOPIC = "/paving/flat_status"

PARAMS = {k: v for k, v in SWEEP_PARAMS.items() if k != "round_trips"}
PARAMS["passes"] = 4          # 요청에 passes 가 없을 때 긁는 횟수 (1방향 = 1회)

# 위쪽 인도 y 151.79 는 12-14 예전 스크래퍼 실측 (TP X 660.09 Y 151.79 Z 80.61, GripperDA_v1).
#   처음엔 아래쪽 + Y 286 으로 계산했다가 16.5 mm 어긋나 실측값으로 바꿨음. 지금은 PRECISE_PARAMS upper_prec_start_y 로 씀
PARAMS.update(PRECISE_PARAMS)
# 빠른 모드: 측정 없이 정해진 높이로 x 654 ↔ 361 왕복. 12-15 GripperDA_v1 로 통합하며 '바닥 + 6.4' 를 유지
#   (V5·F1_V5_TCP 때 바닥 6.2 에 날 12.6 = 바닥 위 6.4. 실측 바닥 11.79 + 6.4 = 18.19). 실기 후 조정
#   12-15 사용자: "다 내려, 빠른 모드에서도 내리고" → "10 mm" → "다시 5 mm" → "6 mm" → 바닥 기준과 함께 (5.79 + 6.4 = 12.19)
PARAMS["fast_work_z"] = 12.19       # 아래쪽 인도 TCP(GripperDA_v1) z
PARAMS["upper_fast_work_z"] = 12.19  # 위쪽 인도
PARAMS["fast_stroke_vel"] = 30.0    # 긁기 mm/s (12-17 사용자 "빠른모드도 긁기 30으로", 전 10. feat 쓸기 vel_drag 10. 예전 스크래퍼는 3)
PARAMS["place_dz"] = 5.0           # (12-16 사용자 "5mm로 줄여", 전 10) 스크래퍼 반납: 집은 높이(pick_z 3.92)보다 이만큼 위에서 놓음. 12-15 실기: pick_z 그대로 내려가다
                                    #   받침에 먼저 닿아 관절 2 외력 30.6 Nm > 20 Nm 로 안전 정지 (집을 땐 괜찮음 → 긁는 동안
                                    #   스크래퍼가 손가락 안에서 밀려 내려간 것으로 봄). 사용자: "어느 지정까지만 내리고 놔야 할 듯"
PARAMS["pick_travel_vel"] = 300.0  # (12-17 200 → 300) 스크래퍼 집으러 가는 이동 mm/s (빈손이라 블록 설치 이동 VEL 150 과 같게, 2026-12-15 사용자 요청.
                                    # 집는 위치 70 mm 위까지. 받침에 물리는 마지막 30 mm 는 그대로 down_vel)
PARAMS["carry_vel"] = 300.0        # 스크래퍼를 들고 높은 곳에서 수평 이동 mm/s (12-17 사용자 "전부 300으로 바꿔보고", 전 200. 12-16 사용자 "나르는 속도 전부 150" → "200으로 해보자")
PARAMS["carry_acc"] = 300.0        # 들고 갈 때 가속도 (12-16: 120 → 200, 12-17: → 300, 짧은 거리에서도 실제로 빨라지게). 다른 이동의 가속도 상한이기도 함
PARAMS["far_x"], PARAMS["far_acc"] = 600.0, 200.0   # 출발·도착 x 가 이보다 멀면 (팔이 거의 펴짐) 가속도를 낮게 (12-17, 블록 설치 FAR_X 와 같게)
PARAMS["move_vel"] = 300.0         # 공중 수직 이동 mm/s (12-17 사용자 "스크래퍼로 내려가든 ... 300으로", 전 60). 재기·쓸기 시작 높이 15 mm 위까지
PARAMS["dock_slow_dz"] = 30.0       # 받침에서 이 높이까지만 down_vel 10, 그 위는 move_vel (12-16 파트1 최종안. 그 전: 70 mm 모두 10)
PARAMS["log_dir"] = "~/c1_logs/flatten"   # 정밀 모드 결과 JSON
AREA_KO = {"upper": "위쪽 인도", "lower": "아래쪽 인도"}
MODES = ("fast", "precise")


class Cancelled(Exception):
    pass


def make_tamp(node, log):
    """다짐판 다지기를 이 노드에서 받는다 (12-18, 따로 있던 paving_inspect tamp_flat 노드를 합침).
    토픽·상태·다지는 동작은 tamp_serve.TampServer 그대로 (/paving/tamp_request → /paving/tamp_status).
    켜질 때는 컨트롤러를 부르지 않는다: 따로 있던 다지기 노드는 켜질 때 set_robot_mode·set_tool·set_tcp 를 불렀고,
    런치 직후 컨트롤러가 그 응답을 놓치면(12-18 07:47·08:45·10:04) 거기서 멈춰 상태를 못 보내 평탄화 뒤 TAMP_LINK 로 멈췄다.
    툴·TCP 는 작업 노드(block_place_stock)가 켜질 때 설정하고, 다지기 요청마다 TampServer.run 이 TCP 를 확인한다.
    불러오지 못하면 None (평탄화는 그대로 하고, 다지기 요청은 작업 노드가 TAMP_LINK 로 알림)."""
    try:
        import yaml
        from ament_index_python.packages import get_package_share_directory
        from paving_common.geometry import Workspace
        from paving_common.robot_io import RobotIO
        from paving_inspect.tamp_serve import TampServer
        path = os.path.join(get_package_share_directory("paving_inspect"), "config", "tamp_flat.yaml")
        with open(path, encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        ws = Workspace(**{k: (tuple(v) if isinstance(v, list) else v) for k, v in cfg["workspace"].items()})
        robot = RobotIO(node, ws, cfg["robot"]["id"], cfg["robot"]["model"])
        r = cfg["robot"]
        home = (r.get("home_j", [0, 0, 90, 0, 90, 0]), r.get("home_vel", 30), r.get("home_acc", 30))
        tamp = TampServer(node, robot, cfg, log, home)
    except Exception as e:
        log.error(f"다지기를 불러오지 못함 (평탄화만 함): {e}")
        return None

    def keep_alive():                     # 기다리는 동안에도 0.5 초마다 상태 (TampServer.serve 와 같음)
        if time.monotonic() - tamp.last > 0.5:
            tamp.publish()
    node.create_timer(0.5, keep_alive)
    tamp.publish()
    log.info(f"다지기 요청 대기: /paving/tamp_request → 상태 /paving/tamp_status (설정 {path})")
    return tamp


def main(args=None):
    rclpy.init(args=args)
    node = rclpy.create_node("paving_flat", namespace=ROBOT_ID)
    DR_init.__dsr__node = node
    log = node.get_logger()
    p = {k: node.declare_parameter(k, v).value for k, v in PARAMS.items()}

    try:
        import DSR_ROBOT2
        from DSR_ROBOT2 import (
            movel, amovel, check_motion, get_tool_force, wait, get_current_posx, set_digital_output, get_tcp,
            DR_BASE, DR_MV_MOD_ABS, DR_QSTOP,
        )
        from dsr_msgs2.srv import MoveStop
        from DR_common2 import posx
    except ImportError as e:
        log.error(f"DSR_ROBOT2 import 실패: {e}")
        return

    st = {"state": "idle", "id": None, "passes": int(p["passes"]), "pass_done": 0, "progress": 0.0,
          "tool": "보관", "msg": "요청 대기", "seq": 0, "mode": None, "area": None,
          "phase": None, "step": None, "steps": None, "before_sd": None, "predict_sd": None, "after_sd": None, "results": {},
          "gripper_closed": False}       # 12-15 chan (사용자 요청): 그리퍼 다묾/벌림을 바로 알림 → HMI 3D 손가락·스크래퍼 쥠 (동작 변화 없음)
    stroke = {"t0": None, "dur": 0.0}           # 진행 중인 긁기 (progress 계산용)
    ctl = {"cancel": False, "pause": False}
    pending = []
    pub = node.create_publisher(String, STATUS_TOPIC, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))

    def publish():
        s = dict(st)
        if stroke["t0"] is not None and stroke["dur"] > 0:
            s["progress"] = round(min(1.0, (time.monotonic() - stroke["t0"]) / stroke["dur"]), 3)
        pub.publish(String(data=json.dumps(s, ensure_ascii=False)))

    def set_state(**kw):
        st.update(kw)
        publish()

    def on_req(m):
        try:
            d = json.loads(m.data or "{}")
        except ValueError:
            d = {}
        if st["state"] == "running":
            log.warning("평탄화 중에 온 요청은 무시합니다")
            return
        pending.append(d)

    def on_cmd(m):
        try:
            d = json.loads(m.data or "{}")
        except ValueError:
            return
        c = d.get("cmd")
        if c == "cancel":
            ctl["cancel"] = True
            log.warning("평탄화 취소 요청: 지금 동작이 끝나면 스크래퍼를 내려놓고 멈춥니다")
        elif c in ("pause", "resume"):
            ctl["pause"] = c == "pause"
            log.info(f"평탄화 {'일시정지' if ctl['pause'] else '재개'}")

    node.create_subscription(String, REQ_TOPIC, on_req, 10)
    node.create_subscription(String, CMD_TOPIC, on_cmd, 10)
    node.create_timer(0.5, publish)       # 두산 함수가 기다리는 동안에도 이 노드가 돌아서 나간다

    need = ["movel", "get_current_posx", "set_digital_output", "set_current_tcp", "get_current_tcp",
            "check_motion", "get_tool_force"]
    log.info("로봇 컨트롤러 서비스 기다리는 중")
    missing = [n for n in need if not getattr(DSR_ROBOT2, "_ros2_" + n).wait_for_service(timeout_sec=10.0)]
    if missing:
        log.error(f"로봇 컨트롤러 서비스를 찾지 못했습니다: {missing}")
        node.destroy_node(); rclpy.shutdown(); return

    # 스크래퍼·TCP 기준 (12-15): 두 모드 모두 GripperDA_v1 기준 실측 좌표 (PRECISE_PARAMS prec_*).
    # 모드 차이는 알고리즘뿐. go_u·put_back·pick 이 이 값을 쓴다. (예전 스크래퍼 값 pick_*·work_*·start_* 는 scraper_sweep 단독 실행용)
    g = dict(px=p["prec_pick_x"], py=p["prec_pick_y"], pz=p["prec_pick_z"],
             pr=[p["prec_pick_a"], p["prec_pick_b"], p["prec_pick_c"]], dz=p["prec_approach_dz"],
             travel_z=p["prec_travel_z"], lift_z=p["prec_floor_z"] + p["prec_probe_dz"], tcp=p["prec_tcp"])

    def gate(allow_cancel=True):
        """동작 사이: 일시정지면 기다리고, 취소면 Cancelled."""
        while ctl["pause"] and not ctl["cancel"] and rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.1)
        if allow_cancel and ctl["cancel"]:
            raise Cancelled()

    def line(pos, vel, what, allow_cancel=True, acc=None):
        gate(allow_cancel)
        log.info(f"{what} → X {pos[0]:.1f} Y {pos[1]:.1f} Z {pos[2]:.1f} ({vel:.0f} mm/s)")
        if movel(posx(list(pos)), vel=vel, acc=acc or min(vel * 2, p["carry_acc"]), ref=DR_BASE, mod=DR_MV_MOD_ABS) != 0:
            raise RuntimeError(f"직선 이동 거부·중단: {[round(v, 1) for v in pos]}")

    def go_u(target, what, allow_cancel=True, vel=None):
        hv = vel or p["carry_vel"]          # 수평 (vel 을 안 주면 = 들고 이동)
        vel = vel or p["move_vel"]          # 수직
        c = list(get_current_posx(DR_BASE)[0])
        t = list(target)
        ha = p["far_acc"] if max(c[0], t[0]) > p["far_x"] else p["carry_acc"]
        zt = max(c[2], t[2], g["travel_z"])
        if zt - c[2] > 1.0:
            line([c[0], c[1], zt, c[3], c[4], c[5]], vel, f"{what}: 수직으로 올림", allow_cancel, ha)
        if abs(t[1] - c[1]) > 1.0:
            line([c[0], t[1], zt, *t[3:]], hv, f"{what}: 수평 Y 이동", allow_cancel, ha)
        if abs(t[0] - c[0]) > 1.0 or any(abs(a - b) > 0.5 for a, b in zip(c[3:], t[3:])):
            line([t[0], t[1], zt, *t[3:]], hv, f"{what}: 수평 X 이동", allow_cancel, ha)
        if zt - t[2] > 1.0:
            line(t, vel, f"{what}: 수직으로 내림", allow_cancel, ha)

    stop_cli = node.create_client(MoveStop, "dsr_controller2/motion/move_stop")

    def stop_motion():
        """amovel 정지 (QSTOP). 응답을 2초까지 기다린다."""
        fut = stop_cli.call_async(MoveStop.Request(stop_mode=DR_QSTOP))
        rclpy.spin_until_future_complete(node, fut, timeout_sec=2.0)

    def on_stroke(k, dur):
        """정밀 모드 쓸기 시작(dur 초) / 끝(None) 알림 → progress·pass_done."""
        if dur is None:
            stroke.update(t0=None)
            set_state(pass_done=k, progress=0.0)
        else:
            stroke.update(t0=time.monotonic(), dur=dur)

    def poll():
        """정밀 계획 계산 중(로봇 정지): 상태를 계속 보내고 명령을 받는다. 취소면 True."""
        rclpy.spin_once(node, timeout_sec=0.0)
        return ctl["cancel"]

    precise = Precise(
        p, {"amovel": amovel, "check_motion": check_motion, "get_tool_force": get_tool_force,
            "get_current_posx": get_current_posx, "posx": posx, "DR_BASE": DR_BASE, "DR_MV_MOD_ABS": DR_MV_MOD_ABS},
        line, gate, set_state, stop_motion, log, poll)

    def area_pose(area):
        """인도의 (긁는 y, 바닥 z) — GripperDA_v1 기준."""
        if area == "upper":
            return p["upper_prec_start_y"], p["upper_prec_floor_z"]
        return p["prec_start_y"], p["prec_floor_z"]

    def save_log(req, results, result):
        try:
            d = os.path.expanduser(p["log_dir"])
            os.makedirs(d, exist_ok=True)
            fn = os.path.join(d, time.strftime("%Y%m%d_%H%M%S") + "_precise.json")
            keep = {k: p[k] for k in p if k.startswith(("prec_", "upper_prec_")) or k in ("tcp", "work_a", "work_b", "work_c")}
            with open(fn, "w", encoding="utf-8") as f:
                json.dump({"request": req, "result": result, "params": keep, "areas": results}, f, ensure_ascii=False, indent=1)
            log.info(f"정밀 모드 기록: {fn}")
        except OSError as e:
            log.warning(f"정밀 모드 기록 실패: {e}")

    def gripper(close):
        on = int(p["close_do"] if close else p["open_do"])
        log.info(f"그리퍼 {'다묾' if close else '벌림'} (DO{on})")
        for d in (1, 2, 3):
            set_digital_output(d, 0)
        set_digital_output(on, 1)
        set_state(gripper_closed=bool(close))     # 12-15 chan: HMI 가 쥠을 보게 (준혁 hmi_link gripper() 와 같은 뜻). 동작 그대로
        wait(p["grip_settle"])

    def dock_near(what, allow_cancel=True):
        """받침 위 접근 높이 → dock_slow_dz 까지는 move_vel (그 아래, 손가락에 물리는 구간만 down_vel). 12-16 파트1 최종안"""
        line([g["px"], g["py"], g["pz"] + p["dock_slow_dz"], *g["pr"]], p["move_vel"], what, allow_cancel)

    def dock_up(what, allow_cancel=True):
        line([g["px"], g["py"], g["pz"] + p["dock_slow_dz"], *g["pr"]], p["down_vel"], what, allow_cancel)
        line([g["px"], g["py"], g["pz"] + g["dz"], *g["pr"]], p["move_vel"], what, allow_cancel)

    def put_back():
        """스크래퍼를 제자리에 내려놓음 (취소돼도 끝까지)."""
        set_state(tool="반납 중", msg="스크래퍼 반납")
        cur = list(get_current_posx(DR_BASE)[0])
        if cur[2] < g["lift_z"] - 1.0:
            line([cur[0], cur[1], g["lift_z"], *cur[3:]], p["lift_vel"], "들어 올림", False)
        go_u([g["px"], g["py"], g["pz"] + g["dz"], *g["pr"]], "집는 위치 위로", False)
        dock_near("집는 위치 가까이", False)
        line([g["px"], g["py"], g["pz"] + p["place_dz"], *g["pr"]], p["down_vel"], "내려놓음", False)
        gripper(False)
        dock_up("벌린 채 올림", False)
        set_state(tool="보관")

    def run(req):
        mode = req.get("mode") or "fast"
        areas = [a for a in (req.get("areas") or ["lower"]) if a in AREA_KO] or ["lower"]
        if mode not in MODES:
            set_state(state="failed", id=req.get("id"), mode=mode, seq=st["seq"] + 1,
                      msg=f"알 수 없는 mode {mode!r} (fast 또는 precise)")
            log.error(st["msg"])
            return
        if mode == "precise":
            run_precise(req, areas)
            return
        n = int(req.get("passes") or p["passes"])
        total = n * len(areas)                       # 상태의 passes / pass_done 은 인도 전체 합
        ctl["cancel"], ctl["pause"] = False, False
        set_state(state="running", id=req.get("id"), passes=total, pass_done=0, progress=0.0,
                  tool="집는 중", msg="스크래퍼 집기", seq=st["seq"] + 1, mode="fast", area=None, phase=None,
                  step=None, steps=None, before_sd=None, predict_sd=None, after_sd=None, results={})
        log.info(f"평탄화(빠른 모드): {', '.join(AREA_KO[a] for a in areas)} 인도마다 {n}회, 날 z {p['fast_work_z']}")
        from paving_scraper import flat_plan as fp
        x_far, x_near = fp.PLAN_DEFAULTS["flat_far_x"], fp.PLAN_DEFAULTS["flat_end_x"]
        length = x_far - x_near
        held = False
        try:
            select_tool_tcp()
            pick(); held = True
            dock_up("1. 집고 들어 올림")
            done = 0
            ori = g["pr"]   # V5 는 집은 자세 그대로 긁는다
            for ai, area in enumerate(areas):
                ak = AREA_KO[area]
                ay, fz = area_pose(area)
                az = p["fast_work_z"] if area == "lower" else p["upper_fast_work_z"]
                if not (fz + 2.0 <= az < fz + p["prec_entry_dz"]):
                    raise RuntimeError(f"{ak} 긁기 z {az} 가 바닥 {fz} + 2 ~ + {p['prec_entry_dz']:g} 밖")
                # 12-15 사용자: "빠른 모드하고 정밀 모드 둘 다 동일한 위치로 가야 할 듯, 정밀 모드 기준으로 맞춰".
                #   그래서 들어가는 길·드는 높이를 정밀 모드와 같게: 시작점 위(재기 시작 높이 + 30) → 재기 시작 높이(바닥 + 20)
                #   → 진입 높이(바닥 + 15) → 2 mm/s 로 날 높이. 끝에서 드는 높이도 정밀 쓸기와 같은 진입 + 10 (바닥 + 25)
                z_top = fz + p["prec_probe_dz"]
                z_in = fz + p["prec_entry_dz"]
                z_up = z_in + p["prec_lift_mm"]
                set_state(tool="집음", area=area, msg=f"{ak} 긁기 시작점으로")
                if ai > 0:                           # 앞 인도 끝에서 들어 올린 뒤 다음 인도로
                    cur = list(get_current_posx(DR_BASE)[0])
                    line([cur[0], cur[1], max(cur[2], g["travel_z"]), *cur[3:]], p["lift_vel"], f"{ak}: 들어 올림")
                go_u([x_far, ay, z_top + p["prec_slow_dz"], *ori], f"2. {ak} 시작점 위로")
                line([x_far, ay, z_top, *ori], p["down_vel"], f"2. {ak} 시작 높이로 천천히 내림")
                line([x_far, ay, z_in, *ori], p["prec_air_vel"], f"2. {ak} 진입 높이로")
                line([x_far, ay, az, *ori], p["prec_z_vel"], f"2. {ak} 날 높이로 내림")
                for k in range(1, n + 1):
                    fwd = k % 2 == 1                 # 홀수 회: 먼 쪽 → 가까운 쪽 (슥), 짝수 회: 반대 (삭)
                    to_x = x_near if fwd else x_far
                    set_state(msg=f"{ak} 평탄화 {k}/{n}회 ({'슥' if fwd else '삭'})")
                    gate()
                    stroke.update(t0=time.monotonic(), dur=length / max(p["fast_stroke_vel"], 0.1))
                    line([to_x, ay, az, *ori], p["fast_stroke_vel"], f"{ak} [{k}/{n}] {'슥' if fwd else '삭'}")
                    stroke.update(t0=None)
                    done += 1
                    set_state(pass_done=done, progress=0.0)
                    if p["lift_at_end"] and k < n:  # 다음 회 전에 끝에서 들었다 내림 (날 앞 더미를 두고 감)
                        line([to_x, ay, z_up, *ori], p["prec_air_vel"], f"{ak} [{k}/{n}] 끝에서 들어 올림")
                        line([to_x, ay, z_in, *ori], p["prec_air_vel"], f"{ak} [{k}/{n}] 진입 높이로")
                        line([to_x, ay, az, *ori], p["prec_z_vel"], f"{ak} [{k}/{n}] 날 높이로 내림")
                cur = list(get_current_posx(DR_BASE)[0])
                line([cur[0], cur[1], z_up, *cur[3:]], p["prec_air_vel"], f"{ak}: 끝나고 들어 올림")
            if p["put_back"]:
                put_back(); held = False
            set_state(state="done", msg=f"평탄화 완료 ({', '.join(AREA_KO[a] for a in areas)} {n}회씩)")
            log.info(f"결과: 완료 ({total}회)")
        except Cancelled:
            stroke.update(t0=None)
            try:
                if held:
                    put_back(); held = False
                set_state(state="stopped", msg=f"취소: {st['pass_done']}/{total}회 하고 멈춤, 스크래퍼 반납함")
            except Exception as e:
                set_state(state="failed", msg=f"취소 후 반납 실패: {e} (스크래퍼 {'잡고 있음' if held else '안 잡음'})")
            log.warning(f"결과: {st['msg']}")
        except Exception as e:
            stroke.update(t0=None)
            set_state(state="failed", msg=f"정지: {e} (스크래퍼 {'잡고 있음' if held else '안 잡음'})")
            log.error(f"결과: {st['msg']}")

    def pick():
        go_u([g["px"], g["py"], g["pz"] + g["dz"], *g["pr"]], "1. 집는 위치 위로", vel=p["pick_travel_vel"])
        gripper(False)
        dock_near("1. 집는 위치 가까이")
        line([g["px"], g["py"], g["pz"], *g["pr"]], p["down_vel"], "1. 집으러 내려감")
        gripper(True)

    def select_tool_tcp():
        """평탄화 시작: TCP 가 GripperDA_v1 인지 확인만 (12-15). 바꾸지 않는다 — TCP 는 컨트롤러 전체 설정이라
        왕복하면 되돌리기 실패·모드 전환 실패로 다른 공정이 틀린 기준으로 움직일 수 있음 (강사님 지적).
        다르면 좌표가 전부 어긋나므로 움직이지 않고 RuntimeError. (설치·검사 노드가 공정 시작 때 GripperDA_v1 로 맞춤)"""
        now = get_tcp()
        if now != g["tcp"]:
            raise RuntimeError(f"TCP 가 {now!r} (평탄화 좌표는 {g['tcp']!r} 기준) — 움직이지 않고 멈춤. 펜던트에서 TCP 확인")
        log.info(f"TCP 확인: {now}")

    def run_precise(req, areas):
        """정밀 모드: 집기 → 인도마다 (재기 → 계획 → 쓸기 → 다시 재기) → 반납."""
        ctl["cancel"], ctl["pause"] = False, False
        set_state(state="running", id=req.get("id"), mode="precise", passes=0, pass_done=0, progress=0.0,
                  tool="집는 중", msg="스크래퍼 집기", seq=st["seq"] + 1, area=None, phase=None, step=None, steps=None,
                  before_sd=None, predict_sd=None, after_sd=None, results={})
        log.info(f"평탄화(정밀 모드): {', '.join(AREA_KO[a] for a in areas)}")
        held, results, result = False, {}, "error"
        try:
            select_tool_tcp()
            pick(); held = True
            dock_up("1. 집고 들어 올림")
            for ai, area in enumerate(areas):
                ak = AREA_KO[area]
                ay, fz = area_pose(area)
                ori = g["pr"]   # V5 는 집은 자세 그대로 긁는다 (feat scraper_pick transit)
                if ai > 0:
                    cur = list(get_current_posx(DR_BASE)[0])
                    line([cur[0], cur[1], max(cur[2], g["travel_z"]), *cur[3:]], p["lift_vel"], f"{ak}: 들어 올림")
                set_state(tool="집음", area=area, phase=None, before_sd=None, predict_sd=None, after_sd=None,
                          passes=0, pass_done=0, msg=f"{ak} 재기 시작점으로")
                x_far = precise_first_x()
                z_top = fz + p["prec_probe_dz"]
                go_u([x_far, ay, z_top + p["prec_slow_dz"], *ori], f"2. {ak} 재기 시작점 위로")
                line([x_far, ay, z_top, *ori], p["down_vel"], f"2. {ak} 재기 시작 높이로 천천히 내림")
                r = precise.run_area(ay, fz, ori, ak, on_stroke)
                results[area] = r
                st["results"][area] = {"before": r.get("before"), "after": r.get("after"),
                                       "plan_n": len(r["plan"]["sweeps"]) if r.get("plan") else 0}
                set_state(phase=None, after_sd=(r.get("after") or {}).get("sd"))
            if p["put_back"]:
                put_back(); held = False
            result = "ok"
            summ = ", ".join(f"{AREA_KO[a]} σ {v['before']['sd']:.2f}"
                             + (f" → {v['after']['sd']:.2f}" if (v.get("after") or {}).get("n") else "")
                             for a, v in results.items() if v.get("before", {}).get("n"))
            set_state(state="done", phase=None, msg=f"정밀 평탄화 완료 ({summ} mm)")
            log.info(f"결과: {st['msg']}")
        except Cancelled:
            stroke.update(t0=None)
            result = "cancelled"
            try:
                if held:
                    put_back(); held = False
                set_state(state="stopped", phase=None, msg="취소: 정밀 평탄화 멈춤, 스크래퍼 반납함")
            except Exception as e:
                set_state(state="failed", msg=f"취소 후 반납 실패: {e} (스크래퍼 {'잡고 있음' if held else '안 잡음'})")
            log.warning(f"결과: {st['msg']}")
        except Exception as e:
            stroke.update(t0=None)
            result = f"error: {e}"
            if isinstance(e, ForceLimit):   # 날이 모래·벽에 걸린 채 멈춤 → 천천히 20 mm 빼 둔다 (반납은 사람이 확인 후)
                try:
                    cur = list(get_current_posx(DR_BASE)[0])
                    line([cur[0], cur[1], cur[2] + 20.0, *cur[3:]], p["lift_vel"], "힘 한계: 위로 뺌", False)
                except Exception as e2:
                    log.error(f"힘 한계 뒤 위로 빼기 실패: {e2}")
            set_state(state="failed", msg=f"정지: {e} (스크래퍼 {'잡고 있음' if held else '안 잡음'})")
            log.error(f"결과: {st['msg']}")
        finally:
            save_log(req, results, result)

    def precise_first_x():
        from paving_scraper import flat_plan as fp
        return fp.probe_xs(fp.PLAN_DEFAULTS)[0]

    tamp = make_tamp(node, log)
    log.info(f"평탄화 요청 대기: {REQ_TOPIC} → 상태 {STATUS_TOPIC} (빠른 기본 {p['passes']}회 {p['fast_stroke_vel']} mm/s, 날 z {p['fast_work_z']} / 정밀, TCP {p['prec_tcp']})")
    publish()
    try:
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.1)
            if pending:
                req = pending.pop(0)
                pending.clear()
                run(req)
                log.info(f"평탄화 요청 대기: {REQ_TOPIC}")
            if tamp is not None and tamp.pending:     # 다지기는 평탄화와 같은 노드에서 차례로 (12-18)
                rid, areas = tamp.pending.pop(0)
                tamp.pending.clear()
                tamp.run(rid, areas)
                log.info("다지기 요청 대기: /paving/tamp_request")
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
