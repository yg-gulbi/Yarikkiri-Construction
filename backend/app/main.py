"""C-1 관제 웹 백엔드 (읽기 전용, 노션 N5 /paving_web).

ROS 2 노드로 /paving/status, /paving/cmd, /dsr01/joint_states 를 받아 브라우저에 전달한다.
화면 파일은 frontend/src 에 있고, 이 서버가 그대로 내려 준다. 명령을 보내는 경로는 없다.

  GET /, /app.js, /style.css  화면 (frontend/src)
  GET /api/snapshot          지금 상태 JSON (W1)
  GET /events                실시간 갱신 SSE (W2 대체: websockets 미설치). 끊기면 브라우저가 다시 연결
  GET /api/results           마지막으로 끝난 작업의 칸별 단차·판정 CSV (?format=json 이면 JSON) (W3)
  GET /api/alarms            알람·사용자 선택 이력 JSON
  GET /history               작업 이력 화면 (frontend/src/history.html)
  GET /api/runs              지난 시공 목록 JSON (DB 기록 노드 paving_db_logger 의 SQLite 를 읽기 전용으로 엶)
  GET /api/runs/<번호>        시공 1회 상세: 칸별 결과, 알람과 작업자 선택, 주요 이벤트, 로봇 데이터 요약
  GET /api/runs/<번호>/blocks.csv   칸별 결과 CSV
  GET /api/runs/<번호>/samples.csv  로봇 데이터(관절 6축, 힘, 툴 높이) CSV

실행 (ws_cobot1 을 빌드하고 source 한 뒤, paving_hmi.protocol 을 쓴다):
  python3 backend/app/main.py                       # http://<노트북 IP>:8000
  python3 backend/app/main.py --ros-args -p port:=8077 -p host:=127.0.0.1
웹이 끊겨도 작업은 계속된다 (E15).
변경 (2026-12-14, chan): 작업 이력 화면 /history 와 /api/runs 추가. DB 경로는 -p db_path:= (기본은 DB 기록 노드와 같은
  ~/ws_cobot_pjt/paving_logs/paving.db). 웹은 DB 를 읽기만 한다 (mode=ro). 공정별 진행도 snapshot.stage_pct 추가.
변경 (2026-12-13, chan): 단차 검사 노드 /paving/inspect_result·/paving/inspect_decision 도 받아
  snapshot 의 insp_meas·insp_ok 와 이벤트 이력에 넣는다 (화면은 칸 맵·알람에 표시).
"""
import csv
import io
import json
import os
import re
import sqlite3
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy
from sensor_msgs.msg import JointState
from std_msgs.msg import String

from paving_hmi import protocol as P

LINK_TIMEOUT = 1.0
DEFAULT_STATIC = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "frontend", "src"))
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/index.html": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8"),
          "/history": ("history.html", "text/html; charset=utf-8"),
          "/history.html": ("history.html", "text/html; charset=utf-8"),
          "/history.js": ("history.js", "text/javascript; charset=utf-8")}
DEFAULT_DB = "~/ws_cobot_pjt/paving_logs/paving.db"   # paving_db_logger 기본 db_path 와 같게
RUN_PATH = re.compile(r"^/api/runs/(\d+)(/blocks\.csv|/samples\.csv)?$")
# 이력 화면에 보일 이벤트 종류 (action·link 는 너무 많아서 뺌)
HIST_KINDS = ("run", "state", "stage", "alarm", "command")


class History:
    """DB 기록 노드가 쓰는 SQLite 를 읽기 전용으로 열어 작업 이력을 돌려준다 (쓰는 쪽과 동시에 열어도 됨)."""

    def __init__(self, path):
        self.path = os.path.expanduser(path)

    def query(self, sql, args=()):
        if not os.path.isfile(self.path):
            raise FileNotFoundError(f"DB 없음: {self.path} (DB 기록 노드 paving_db_logger 가 켜져 있어야 쌓임)")
        con = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, timeout=2.0)
        try:
            con.row_factory = sqlite3.Row
            return [dict(r) for r in con.execute(sql, args)]
        finally:
            con.close()

    def runs(self):
        rows = self.query(
            "SELECT r.id, r.started_at, r.ended_at, r.result, r.plan, r.ok, r.fail, r.skip, r.duration_s, "
            "(SELECT COUNT(*) FROM alarms a WHERE a.run_id = r.id) AS alarms, "
            "(SELECT COUNT(*) FROM block_results b WHERE b.run_id = r.id AND b.judge IN ('합격', '통과(작업자)')) AS pass_n, "
            "(SELECT COUNT(*) FROM block_results b WHERE b.run_id = r.id AND b.judge = '불합격') AS fail_n "
            "FROM runs r ORDER BY r.id DESC LIMIT 200")
        for r in rows:
            r["plan"] = json.loads(r["plan"]) if r["plan"] else None
        return rows

    def run(self, rid):
        run = self.query("SELECT * FROM runs WHERE id = ?", (rid,))
        if not run:
            return None
        run = run[0]
        for k in ("plan", "calib"):
            run[k] = json.loads(run[k]) if run[k] else None
        q = ",".join("?" * len(HIST_KINDS))
        alarms = self.query("SELECT raised_at, cleared_at, code, message, action, stage FROM alarms "
                            "WHERE run_id = ? ORDER BY id", (rid,))
        for a in alarms:                       # 예전 기록에 키(refill 등)로 남은 선택을 버튼 글자로
            a["action"] = P.ACTIONS.get(a["action"], a["action"])
        return {
            "run": run,
            "blocks": self.query("SELECT install_no, state, dz_mm, judge, updated_at FROM block_results "
                                 "WHERE run_id = ? ORDER BY install_no", (rid,)),
            "alarms": alarms,
            "events": self.query(f"SELECT ts, level, kind, message FROM events WHERE run_id = ? "
                                 f"AND (kind IN ({q}) OR level != 'INFO') AND message != '[작업자] heartbeat' "   # 예전 DB 에 남은 연결 신호 제외
                                 f"ORDER BY id LIMIT 2000", (rid, *HIST_KINDS)),
            "samples": self.query(
                "SELECT COUNT(*) AS n, MIN(j3) AS j3_min, MAX(j3) AS j3_max, MAX(ABS(j6)) AS j6_abs_max, "
                "MAX(force_n) AS force_max" + self._opt_cols(
                    ", MAX(force_rel) AS force_rel_max, "
                    "MAX(MAX(ABS(tq1)), MAX(ABS(tq2)), MAX(ABS(tq3)), MAX(ABS(tq4)), MAX(ABS(tq5)), MAX(ABS(tq6))) AS tq_max")
                + " FROM robot_samples WHERE run_id = ?", (rid,))[0],
            # 걸린 시간 (2026-12-14): 단계별·칸별. 예전 DB 에는 표가 없을 수 있음
            "cycles": self._cycles(rid),
        }

    def _has(self, sql):
        try:
            self.query(sql)
            return True
        except sqlite3.Error:
            return False

    def _opt_cols(self, extra):
        """robot_samples 에 2026-12-14 칸이 있으면 extra 를 붙임 (예전 DB 호환)."""
        return extra if self._has("SELECT force_rel, tq1 FROM robot_samples LIMIT 0") else ""

    def _cycles(self, rid):
        if not self._has("SELECT 1 FROM cycle_times LIMIT 0"):
            return []
        return self.query("SELECT kind, name, started_at, ended_at, duration_s FROM cycle_times "
                          "WHERE run_id = ? ORDER BY id", (rid,))

    def csv(self, rid, kind):
        buf = io.StringIO()
        w = csv.writer(buf)
        if kind == "blocks":
            cols = ["install_no", "state", "dz_mm", "judge", "updated_at"]
            rows = self.query("SELECT * FROM block_results WHERE run_id = ? ORDER BY install_no", (rid,))
        else:       # 로봇 데이터: 있는 칸 전부 (관절·속도·힘·외력·토크 센서·TCP·진행도, 2026-12-14)
            rows = self.query("SELECT * FROM robot_samples WHERE run_id = ? ORDER BY id", (rid,))
            cols = [c for c in (rows[0].keys() if rows else ["ts"]) if c not in ("id", "run_id")]
        w.writerow(cols)
        for r in rows:
            w.writerow(["" if r[c] is None else r[c] for c in cols])
        return "\ufeff" + buf.getvalue()


class DashNode(Node):
    def __init__(self):
        super().__init__("paving_web")
        self.host = str(self.declare_parameter("host", "0.0.0.0").value)
        self.port = int(self.declare_parameter("port", 8000).value)
        self.static_dir = str(self.declare_parameter("static_dir", DEFAULT_STATIC).value)
        self.history = History(str(self.declare_parameter("db_path", DEFAULT_DB).value))
        self.create_subscription(String, P.STATUS_TOPIC, self.on_status, 10)
        self.create_subscription(String, P.CMD_TOPIC, self.on_cmd, 10)
        self.create_subscription(JointState, P.JOINT_TOPIC, self.on_joint, 10)
        self.create_subscription(String, P.STOCK_TOPIC, self.on_stock,       # 재고 측정 결과
                                 QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.stock_meas, self.stock_time, self.stock_seen = None, 0.0, None
        self.create_subscription(String, P.INSPECT_TOPIC, self.on_inspect,   # 단차 검사 노드 결과
                                 QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.create_subscription(String, P.INSPECT_DECISION_TOPIC, self.on_insp_decision, 10)
        self.insp_meas, self.insp_time, self.insp_seen, self.insp_ask = None, 0.0, None, None
        self.insp_notes = set()
        self.lock = threading.Lock()
        self.status, self.status_time, self.joint_time = None, 0.0, 0.0
        self.events = deque(maxlen=300)      # 알람·상태·사용자 선택 이력
        self.last_alarm_id = None
        self.last_state = None
        self.last_result = None              # 마지막으로 끝난(DONE) 작업 결과
        self.result_time = None

    # ------------------------------------------------------------------ ROS
    def add_event(self, level, text, by_user=False):
        self.events.append({"t": time.strftime("%H:%M:%S"), "level": level, "text": text, "by_user": by_user})

    def on_stock(self, msg):
        try:
            m = json.loads(msg.data)
        except json.JSONDecodeError:
            return
        with self.lock:
            self.stock_meas, self.stock_time = m, time.time()
            key = (m.get("seq"), m.get("state"))
            if key != self.stock_seen and m.get("seq", 0) > 0:
                self.stock_seen = key
                if m.get("state") == "measuring":
                    self.add_event("INFO", "재고 측정 시작")
                elif m.get("state") == "done":
                    txt = " · ".join(f"{i + 1}번 {'실패' if f else f'{c}개'}"
                                     for i, (c, f) in enumerate(zip(m["counts"], m["failed"])))
                    self.add_event("WARN" if any(m["failed"]) else "INFO",
                                   f"재고 측정 결과: {txt} · 합계 {m['total']}개")

    def on_inspect(self, msg):
        try:
            m = json.loads(msg.data)
        except json.JSONDecodeError:
            return
        with self.lock:
            self.insp_meas, self.insp_time = m, time.time()
            key = (m.get("seq"), m.get("state"))
            if key != self.insp_seen and m.get("seq", 0) > 0:
                self.insp_seen = key
                if m.get("state") == "measuring":
                    self.add_event("INFO", "단차 검사 시작")
                elif m.get("state") == "done":
                    self.add_event("INFO", "단차 검사 끝")
            for i, note in enumerate(m.get("notes") or []):          # 두드려 넣기 불가·실패 메모
                st = (m.get("status") or [None] * (i + 1))[i]
                key = (m.get("seq"), i, note)
                if note and key not in self.insp_notes:
                    self.insp_notes.add(key)
                    no = {idx: k + 1 for k, idx in enumerate(P.install_order(m["rows"], m["cols"]))}
                    self.add_event("INFO" if st == "PASS" else "WARN", f"단차 검사 {no.get(i, '?')}번 칸: {note}")
            a = m.get("ask")
            if a and a.get("id") != self.insp_ask:
                self.insp_ask = a.get("id")
                self.add_event("WARN", f"단차 검사 질문: {a.get('msg')}")

    def on_insp_decision(self, msg):
        try:
            d = json.loads(msg.data)
        except json.JSONDecodeError:
            return
        with self.lock:
            ch = d.get("choice")
            self.add_event("WARN", f"단차 검사 {d.get('cell')}번 칸: {P.ACTIONS.get(ch, ch)}", by_user=True)

    def on_joint(self, _):
        self.joint_time = time.time()

    def on_cmd(self, msg):
        try:
            c = json.loads(msg.data)
        except json.JSONDecodeError:
            return
        cmd = c.get("cmd")
        if cmd == "heartbeat":
            return
        text = {"action": f"알람 처리: {P.ACTIONS.get(c.get('name'), c.get('name'))}",
                "control": f"수동/속도: {c.get('command')} {c.get('value') or ''}".strip(),
                "plan": f"계획 적용 요청: {P.AREAS.get(c.get('area'), c.get('area'))} {c.get('rows')}x{c.get('cols')}",
                "login": "HMI 로그인", "logout": "HMI 로그아웃",
                }.get(cmd, cmd)
        if c.get("user"):                    # HMI 로그인 사용자 (2026-12-14)
            text += f" ({c['user']})"
        with self.lock:
            auto = ("guard_stop", "robot_fault", "robot_error", "robot_disconnected")
            if cmd in auto:
                text = {"guard_stop": "UI 사전 정지", "robot_fault": "두산 안전 정지", "robot_error": "[E08] 두산 오류",
                        "robot_disconnected": "[E09] 로봇 연결 끊김"}[cmd] + (f": {c['msg']}" if c.get("msg") else "")
            self.add_event("ERROR" if cmd in auto[1:] else "WARN" if cmd in ("estop", "action", "guard_stop") else "INFO",
                           text, by_user=cmd not in auto)

    def on_status(self, msg):
        try:
            s = json.loads(msg.data)
        except json.JSONDecodeError:
            return
        with self.lock:
            self.status, self.status_time = s, time.time()
            a = s.get("alarm")
            if a and a.get("id", a.get("code")) != self.last_alarm_id:
                self.last_alarm_id = a.get("id", a.get("code"))
                e = P.ALARM_E.get(a["code"])
                cell = f" {a['cell']}번 칸" if a.get("cell") and f"{a['cell']}번 칸" not in a["msg"] else ""
                self.add_event("ERROR", f"[{e + ' ' if e else ''}{a['code']}]{cell} {a['msg']}")
            if s["state"] != self.last_state:
                self.last_state = s["state"]
                self.add_event("ERROR" if s["state"] == P.ESTOP else "INFO",
                               f"상태: {P.STATE_TEXT.get(s['state'], s['state'])}")
                if s["state"] == P.DONE:
                    self.last_result = self.results_from(s)
                    self.result_time = time.strftime("%Y-%m-%d %H:%M:%S")

    # ------------------------------------------------------------------ 데이터
    @staticmethod
    def results_from(s):
        plan = s.get("plan")
        if not plan:
            return []
        rows, cols = plan["rows"], plan["cols"]
        areas = P.plan_areas(plan)
        out = []
        for k, idx in enumerate(P.plan_order(plan)):
            a, rest = divmod(idx, rows * cols)
            r, c = divmod(rest, cols)
            j = s["inspect"]["judge"][idx]
            inst = s["place"]["cells"][idx]
            if j == P.J_NONE and inst == P.CELL_SKIP:
                j = P.J_NOT_INST
            out.append({"cell": k + 1, "area": P.AREAS[areas[a]], "row": r + 1, "col": c + 1,
                        "install": ["대기", "작업 중", "완료", "실패", "건너뜀"][inst],
                        "dz_mm": s["inspect"]["dz"][idx], "judge": P.JUDGE_TEXT.get(j, "-"),
                        "by_user": j == P.J_ACCEPT})
        return out

    def snapshot(self):
        with self.lock:
            now = time.time()
            return {"time": time.strftime("%H:%M:%S"), "task_ok": now - self.status_time < LINK_TIMEOUT,
                    "robot_ok": now - self.joint_time < LINK_TIMEOUT, "status": self.status,
                    "force_warn": P.FORCE_WARN_N, "force_danger": P.FORCE_DANGER_N,   # 힘 표시선 (2026-12-14, HMI 와 같음)
                    "hint": P.STATE_HINT.get(self.status["state"], "") if self.status else "",
                    "alarm_e": P.ALARM_E, "events": list(self.events)[-60:],
                    "result_time": self.result_time, "has_result": bool(self.last_result),
                    "stock_meas": self.stock_meas if self.stock_meas and self.stock_meas.get("seq", 0) > 0 else None,
                    "stock_ok": now - self.stock_time < P.STOCK_LINK_TIMEOUT,
                    "insp_meas": self.insp_meas if self.insp_meas and self.insp_meas.get("seq", 0) > 0 else None,
                    "insp_ok": now - self.insp_time < P.INSPECT_LINK_TIMEOUT,
                    # 공정별 진행도 % (2026-12-14): HMI 와 같은 계산 (protocol.stage_progress)
                    "stage_pct": P.stage_progress(self.status, self.insp_meas) if self.status else [0, 0, 0, 0]}

    def result_rows(self):
        with self.lock:
            if self.last_result:
                return self.last_result, self.result_time
            return (self.results_from(self.status) if self.status else []), None


def make_handler(node):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def send_body(self, code, ctype, body, extra=None):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path, _, query = self.path.partition("?")
            if path in STATIC:
                name, ctype = STATIC[path]
                try:
                    with open(os.path.join(node.static_dir, name), "rb") as f:
                        self.send_body(200, ctype, f.read())
                except OSError:
                    self.send_body(404, "text/plain; charset=utf-8", f"화면 파일 없음: {name}")
            elif path == "/api/snapshot":
                self.send_body(200, "application/json; charset=utf-8",
                               json.dumps(node.snapshot(), ensure_ascii=False))
            elif path == "/api/alarms":
                with node.lock:
                    ev = list(node.events)
                self.send_body(200, "application/json; charset=utf-8", json.dumps(ev, ensure_ascii=False))
            elif path == "/api/results":
                rows, t = node.result_rows()
                if "format=json" in query:
                    self.send_body(200, "application/json; charset=utf-8",
                                   json.dumps({"time": t, "rows": rows}, ensure_ascii=False))
                    return
                buf = io.StringIO()
                w = csv.writer(buf)
                w.writerow(["cell", "area", "row", "col", "install", "dz_mm", "judge", "by_user"])
                for r in rows:
                    w.writerow([r["cell"], r["area"], r["row"], r["col"], r["install"],
                                "" if r["dz_mm"] is None else r["dz_mm"], r["judge"], int(r["by_user"])])
                name = "paving_result_" + (t or "live").replace(" ", "_").replace(":", "") + ".csv"
                self.send_body(200, "text/csv; charset=utf-8", "﻿" + buf.getvalue(),
                               {"Content-Disposition": f'attachment; filename="{name}"'})
            elif path == "/api/runs" or RUN_PATH.match(path):
                self.send_history(path)
            elif path == "/events":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                try:
                    while rclpy.ok():
                        data = json.dumps(node.snapshot(), ensure_ascii=False)
                        self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                        self.wfile.flush()
                        time.sleep(0.2)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                self.close_connection = True
            else:
                self.send_body(404, "text/plain; charset=utf-8", "없음")

        def send_history(self, path):
            js = "application/json; charset=utf-8"
            try:
                if path == "/api/runs":
                    self.send_body(200, js, json.dumps(node.history.runs(), ensure_ascii=False))
                    return
                m = RUN_PATH.match(path)
                rid, sub = int(m.group(1)), m.group(2)
                if sub:
                    kind = "blocks" if "blocks" in sub else "samples"
                    self.send_body(200, "text/csv; charset=utf-8", node.history.csv(rid, kind),
                                   {"Content-Disposition": f'attachment; filename="paving_run{rid}_{kind}.csv"'})
                    return
                d = node.history.run(rid)
                if d is None:
                    self.send_body(404, js, json.dumps({"error": f"{rid}번 시공 기록 없음"}, ensure_ascii=False))
                else:
                    self.send_body(200, js, json.dumps(d, ensure_ascii=False))
            except (OSError, sqlite3.Error) as e:      # DB 없음·잠김 → 화면에 이유를 보여 줌 (작업에는 영향 없음)
                self.send_body(503, js, json.dumps({"error": str(e)}, ensure_ascii=False))

        def do_POST(self):          # 읽기 전용: 명령 경로 없음
            self.send_body(405, "text/plain; charset=utf-8", "읽기 전용 대시보드입니다")

        do_PUT = do_DELETE = do_POST

    return Handler


def main(args=None):
    rclpy.init(args=args)
    node = DashNode()
    httpd = ThreadingHTTPServer((node.host, node.port), make_handler(node))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    node.get_logger().info(f"웹 대시보드: http://{node.host}:{node.port} (읽기 전용), 화면 파일 {node.static_dir}")
    if not os.path.isfile(os.path.join(node.static_dir, "index.html")):
        node.get_logger().error(f"화면 파일(index.html)이 없습니다: {node.static_dir}  (-p static_dir:=<frontend/src 경로>)")
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        httpd.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
