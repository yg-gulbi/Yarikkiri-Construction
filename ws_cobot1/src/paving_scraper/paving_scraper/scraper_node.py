"""② 바닥 평탄화 노드: 요청을 받으면 스크래퍼 집기 → 평탄화(빠른 / 정밀) → 제자리에 내려놓기.

모드 (12-15, 요청의 "mode")
  fast    (기본) 빠른 모드: 정해진 높이로 긁기 passes 회. 힘 측정 없음. 인도 하나 약 9분 (계산값).
          1방향을 1회로 센다: passes 4 = 슥(시작→끝) · 삭(끝→시작) · 슥 · 삭.
          동작·좌표·속도는 실물로 맞춘 scraper_sweep.py 와 같다.
  precise 정밀 모드: 30점 높이 재기(힘 접촉) → 쓸기 계획(robust, 12가지 가정) → 계획대로 쓸기 → 다시 재기.
          파트1 feat/part1-flatten-v2-scraper-integration 알고리즘 (flat_plan.py 계산, flat_precise.py 로봇 동작).
          인도 하나 수십 분 (재기 1 mm/s × 30점 × 2번 + 쓸기). 실기 미검증 — docs/parts/flatten/정밀모드.md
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
       ros2 run paving_scraper scraper_node --ros-args -p stroke_vel:=30.0   (속도만 바꿔 보기)
       ros2 run paving_scraper scraper_node --ros-args -p prec_floor_z:=74.2  (정밀 모드 바닥 z)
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

# 설치 구역 = 인도 (12-14). 아래쪽 인도 긁기 시작점은 PARAMS start_x / start_y / work_z (scraper_sweep 티칭값).
# 위쪽 인도 시작점은 실측 (12-14 사용자 TP): X 660.09 Y 151.79 Z 80.61.
#   처음엔 아래쪽 + Y 286 (블록 놓는 위치 차이)으로 계산했는데 (656.67, 168.30, 82.0) 이라 Y 가 16.5 mm 어긋나서
#   다른 데를 긁으려 함 -> 실측값으로 바꿈. 끝 X(end_x 354.06)는 두 인도 같음
PARAMS["upper_start_x"] = 660.09
PARAMS["upper_start_y"] = 151.79
PARAMS["upper_work_z"] = 80.61     # 위쪽 인도 TP 실측 (12-14 사용자: 82 로 했다가 80.61 로 되돌림)
PARAMS.update(PRECISE_PARAMS)
PARAMS["log_dir"] = "~/c1_logs/flatten"   # 정밀 모드 결과 JSON
AREA_KO = {"upper": "위쪽 인도", "lower": "아래쪽 인도"}
MODES = ("fast", "precise")


class Cancelled(Exception):
    pass


def main(args=None):
    rclpy.init(args=args)
    node = rclpy.create_node("paving_flat", namespace=ROBOT_ID)
    DR_init.__dsr__node = node
    log = node.get_logger()
    p = {k: node.declare_parameter(k, v).value for k, v in PARAMS.items()}

    try:
        import DSR_ROBOT2
        from DSR_ROBOT2 import (
            movel, amovel, check_motion, get_tool_force, wait, get_current_posx, set_digital_output, set_tcp, get_tcp,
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

    pr = [p["pick_a"], p["pick_b"], p["pick_c"]]
    wr = [p["work_a"], p["work_b"], p["work_c"]]
    px, py, pz = p["pick_x"], p["pick_y"], p["pick_z"]
    sx, sy, wz, ex = p["start_x"], p["start_y"], p["work_z"], p["end_x"]
    dz = p["approach_dz"]

    def gate(allow_cancel=True):
        """동작 사이: 일시정지면 기다리고, 취소면 Cancelled."""
        while ctl["pause"] and not ctl["cancel"] and rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.1)
        if allow_cancel and ctl["cancel"]:
            raise Cancelled()

    def line(pos, vel, what, allow_cancel=True):
        gate(allow_cancel)
        log.info(f"{what} → X {pos[0]:.1f} Y {pos[1]:.1f} Z {pos[2]:.1f} ({vel:.0f} mm/s)")
        if movel(posx(list(pos)), vel=vel, acc=vel * 2, ref=DR_BASE, mod=DR_MV_MOD_ABS) != 0:
            raise RuntimeError(f"직선 이동 거부·중단: {[round(v, 1) for v in pos]}")

    def go_u(target, what, allow_cancel=True):
        c = list(get_current_posx(DR_BASE)[0])
        t = list(target)
        zt = max(c[2], t[2], p["travel_z"])
        if zt - c[2] > 1.0:
            line([c[0], c[1], zt, c[3], c[4], c[5]], p["move_vel"], f"{what}: 수직으로 올림", allow_cancel)
        if abs(t[1] - c[1]) > 1.0:
            line([c[0], t[1], zt, *t[3:]], p["move_vel"], f"{what}: 수평 Y 이동", allow_cancel)
        if abs(t[0] - c[0]) > 1.0 or any(abs(a - b) > 0.5 for a, b in zip(c[3:], t[3:])):
            line([t[0], t[1], zt, *t[3:]], p["move_vel"], f"{what}: 수평 X 이동", allow_cancel)
        if zt - t[2] > 1.0:
            line(t, p["move_vel"], f"{what}: 수직으로 내림", allow_cancel)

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

    precise = Precise(
        p, {"amovel": amovel, "check_motion": check_motion, "get_tool_force": get_tool_force,
            "get_current_posx": get_current_posx, "posx": posx, "DR_BASE": DR_BASE, "DR_MV_MOD_ABS": DR_MV_MOD_ABS},
        line, gate, set_state, stop_motion, log)

    def area_pose(area):
        """인도의 (시작 x, y, 긁기 z, 정밀 모드 바닥 z)."""
        if area == "upper":
            return p["upper_start_x"], p["upper_start_y"], p["upper_work_z"], p["upper_prec_floor_z"]
        return sx, sy, wz, p["prec_floor_z"]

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

    def put_back():
        """스크래퍼를 제자리에 내려놓음 (취소돼도 끝까지)."""
        set_state(tool="반납 중", msg="스크래퍼 반납")
        cur = list(get_current_posx(DR_BASE)[0])
        if cur[2] < wz + dz - 1.0:
            line([cur[0], cur[1], wz + dz, *cur[3:]], p["lift_vel"], "들어 올림", False)
        go_u([px, py, pz + dz, *pr], "집는 위치 위로", False)
        line([px, py, pz + p["place_dz"], *pr], p["down_vel"], "내려놓음", False)
        gripper(False)
        line([px, py, pz + dz, *pr], p["down_vel"], "벌린 채 올림", False)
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
        log.info(f"평탄화(빠른 모드): {', '.join(AREA_KO[a] for a in areas)} 인도마다 {n}회")
        if set_tcp(p["tcp"]) != 0:
            log.warning(f"TCP '{p['tcp']}' 설정 실패 → TP 에 켜진 TCP 로 진행 (지금 '{get_tcp()}')")
        held = False
        try:
            go_u([px, py, pz + dz, *pr], "1. 집는 위치 위로")
            gripper(False)
            line([px, py, pz, *pr], p["down_vel"], "1. 집으러 내려감")
            gripper(True); held = True
            line([px, py, pz + dz, *pr], p["down_vel"], "1. 집고 들어 올림")
            done = 0
            for ai, area in enumerate(areas):
                ak = AREA_KO[area]
                ax, ay, az, _ = area_pose(area)
                length = abs(ex - ax)
                set_state(tool="집음", area=area, msg=f"{ak} 긁기 시작점으로")
                if ai > 0:                           # 앞 인도 끝에서 들어 올린 뒤 다음 인도로
                    cur = list(get_current_posx(DR_BASE)[0])
                    line([cur[0], cur[1], az + dz, *cur[3:]], p["lift_vel"], f"{ak}: 들어 올림")
                go_u([ax, ay, az + dz, *wr], f"2. {ak} 시작점 위로")
                line([ax, ay, az, *wr], p["land_vel"], f"2. {ak} 작업 높이로 내림")
                for k in range(1, n + 1):
                    fwd = k % 2 == 1                 # 홀수 회: 시작 → 끝 (슥), 짝수 회: 끝 → 시작 (삭)
                    to_x = ex if fwd else ax
                    set_state(msg=f"{ak} 평탄화 {k}/{n}회 ({'슥' if fwd else '삭'})")
                    gate()
                    stroke.update(t0=time.monotonic(), dur=length / max(p["stroke_vel"], 0.1))
                    line([to_x, ay, az, *wr], p["stroke_vel"], f"{ak} [{k}/{n}] {'슥' if fwd else '삭'}")
                    stroke.update(t0=None)
                    done += 1
                    set_state(pass_done=done, progress=0.0)
                    if p["lift_at_end"] and k < n:  # 다음 회 전에 끝에서 들었다 내림
                        line([to_x, ay, az + dz, *wr], p["lift_vel"], f"{ak} [{k}/{n}] 끝에서 들어 올림")
                        line([to_x, ay, az, *wr], p["lift_vel"], f"{ak} [{k}/{n}] 다시 내림")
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
        go_u([px, py, pz + dz, *pr], "1. 집는 위치 위로")
        gripper(False)
        line([px, py, pz, *pr], p["down_vel"], "1. 집으러 내려감")
        gripper(True)

    def run_precise(req, areas):
        """정밀 모드: 집기 → 인도마다 (재기 → 계획 → 쓸기 → 다시 재기) → 반납."""
        ctl["cancel"], ctl["pause"] = False, False
        set_state(state="running", id=req.get("id"), mode="precise", passes=0, pass_done=0, progress=0.0,
                  tool="집는 중", msg="스크래퍼 집기", seq=st["seq"] + 1, area=None, phase=None, step=None, steps=None,
                  before_sd=None, predict_sd=None, after_sd=None, results={})
        log.info(f"평탄화(정밀 모드): {', '.join(AREA_KO[a] for a in areas)}")
        if set_tcp(p["tcp"]) != 0:
            log.warning(f"TCP '{p['tcp']}' 설정 실패 → TP 에 켜진 TCP 로 진행 (지금 '{get_tcp()}')")
        held, results, result = False, {}, "error"
        try:
            pick(); held = True
            line([px, py, pz + dz, *pr], p["down_vel"], "1. 집고 들어 올림")
            for ai, area in enumerate(areas):
                ak = AREA_KO[area]
                _, ay, az, fz = area_pose(area)
                if ai > 0:
                    cur = list(get_current_posx(DR_BASE)[0])
                    line([cur[0], cur[1], max(cur[2], az + dz), *cur[3:]], p["lift_vel"], f"{ak}: 들어 올림")
                set_state(tool="집음", area=area, phase=None, before_sd=None, predict_sd=None, after_sd=None,
                          passes=0, pass_done=0, msg=f"{ak} 재기 시작점으로")
                x_far = precise_first_x()
                z_top = fz + p["prec_probe_dz"]
                go_u([x_far, ay, z_top + dz, *wr], f"2. {ak} 재기 시작점 위로")
                line([x_far, ay, z_top, *wr], p["land_vel"], f"2. {ak} 재기 시작 높이로 내림")
                r = precise.run_area(ay, fz, wr, ak, on_stroke)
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

    log.info(f"평탄화 요청 대기: {REQ_TOPIC} → 상태 {STATUS_TOPIC} (기본 {p['passes']}회, 긁기 {p['stroke_vel']} mm/s)")
    publish()
    try:
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.1)
            if pending:
                req = pending.pop(0)
                pending.clear()
                run(req)
                log.info(f"평탄화 요청 대기: {REQ_TOPIC}")
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
