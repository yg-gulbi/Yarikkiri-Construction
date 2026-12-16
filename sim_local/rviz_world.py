"""RViz 가상 작업장 (git 에 올리지 않음). /paving/rviz_world (visualization_msgs/MarkerArray, base_link, 2 Hz)

실물 좌표(world.py)로 그린다:
  설치 구역 바닥 · -X 벽 · +Y 벽, 칸 12개 (번호 = 놓는 순서, 3 2 1 / 6 5 4 ... 와 같은 번호),
  적재 기둥 4개와 쌓인 블록, 평탄화 영역과 스크래퍼, 집고 있는 블록
상태는 /paving/status (설치·적재대·평탄화), /paving/inspect_result (단차 판정 색) 를 따른다.
12-16: 다짐판(거치대·손, /paving/tamp_status holding)과 ④ 롤러(받침·손, /paving/inspect_result roller.held) 추가 (사용자 "rviz 에는 템퍼도 없어").
  자리·치수는 HMI 와 같은 값 (paving_hmi.protocol TAMP_RACK·ROLLER_PICK·ROLLER_WHEEL_FROM_TCP).
"""
import json
import os
import sys

import rclpy
from geometry_msgs.msg import Point
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import ColorRGBA, String
from visualization_msgs.msg import Marker, MarkerArray

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world as W  # noqa: E402

FRAME = "base_link"
TOOL_FRAME = "link_6"          # TCP 는 link_6 의 +Z 281 mm (에뮬레이터에 등록한 GripperDA_v1, 12-15 실측)
try:
    from ament_index_python.packages import get_package_share_directory
    CAD_DIR = os.path.join(get_package_share_directory("paving_hmi"), "cad")
except Exception:
    CAD_DIR = ""
HAVE_CAD = os.path.isfile(os.path.join(CAD_DIR, "rg2_scraper_v5.stl"))
TCP_LEN = 0.281   # 12-15 jhk 실측 GripperDA_v1 = 플랜지 + 281 (날 끝)
CELL_RGBA = {0: (0.85, 0.86, 0.87, 0.35), 1: (0.96, 0.69, 0.25, 0.9), 2: (0.35, 0.84, 0.55, 1.0),
             3: (0.93, 0.44, 0.39, 1.0), 4: (0.52, 0.57, 0.62, 0.8)}
JUDGE_RGBA = {1: (0.35, 0.84, 0.55, 1.0), 2: (0.93, 0.44, 0.39, 1.0), 3: (0.82, 0.71, 0.87, 1.0),
              4: (0.96, 0.80, 0.65, 1.0), 5: (0.34, 0.40, 0.45, 1.0)}
mm = 0.001
try:
    from paving_hmi import protocol as HP
    TAMP_RACK, ROLLER_PICK, WHEEL_D = HP.TAMP_RACK, HP.ROLLER_PICK, HP.ROLLER_WHEEL_FROM_TCP
except Exception:
    TAMP_RACK, ROLLER_PICK, WHEEL_D = (288.17, -214.71, -10.73), (508.2, -201.0, 8.0), 35.3


class WorldNode(Node):
    def __init__(self):
        super().__init__("paving_rviz_world")
        self.pub = self.create_publisher(MarkerArray, "/paving/rviz_world", 1)
        self.status, self.insp, self.tamp = None, None, None
        self.create_subscription(String, "/paving/tamp_status", self.on_tamp,
                                 QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.create_subscription(String, "/paving/status", self.on_status, 10)
        self.create_subscription(String, "/paving/inspect_result", self.on_insp,
                                 QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.create_timer(0.5, self.draw)

    def on_status(self, m):
        try:
            self.status = json.loads(m.data)
        except ValueError:
            pass

    def on_tamp(self, m):
        try:
            self.tamp = json.loads(m.data)
        except ValueError:
            pass

    def on_insp(self, m):
        try:
            self.insp = json.loads(m.data)
        except ValueError:
            pass

    def mk(self, ns, i, kind, xyz, size, rgba, frame=FRAME, text=None):
        k = Marker()
        k.header.frame_id = frame
        k.ns, k.id, k.type, k.action = ns, i, kind, Marker.ADD
        k.pose.position.x, k.pose.position.y, k.pose.position.z = (float(v) for v in xyz)
        k.pose.orientation.w = 1.0
        k.scale.x, k.scale.y, k.scale.z = (float(v) for v in size)
        k.color = ColorRGBA(r=float(rgba[0]), g=float(rgba[1]), b=float(rgba[2]), a=float(rgba[3]))
        if text:
            k.text = text
        return k

    def cad(self, ns, i, name, xyz, quat, rgba, frame=FRAME):
        """파트1 CAD STL (share/paving_hmi/cad, mm) 메시 마커. xyz 는 m, quat (x, y, z, w). (12-15)"""
        k = self.mk(ns, i, Marker.MESH_RESOURCE, xyz, (0.001, 0.001, 0.001), rgba, frame)
        k.mesh_resource = "file://" + os.path.join(CAD_DIR, name + ".stl")
        k.pose.orientation.x, k.pose.orientation.y, k.pose.orientation.z, k.pose.orientation.w = (float(v) for v in quat)   # 12-15: (0, 0, 0, 1) 정수면 rclpy 가 죽음
        return k

    def box(self, ns, i, cx, cy, z0, z1, sx, sy, rgba, frame=FRAME):
        """mm 좌표 상자 (z0 아래면 ~ z1 윗면)."""
        return self.mk(ns, i, Marker.CUBE, (cx * mm, cy * mm, (z0 + z1) / 2 * mm),
                       (sx * mm, sy * mm, max(z1 - z0, 0.5) * mm), rgba, frame)

    def text(self, ns, i, x, y, z, t, h=14.0, rgba=(0.1, 0.1, 0.1, 1.0)):
        return self.mk(ns, i, Marker.TEXT_VIEW_FACING, (x * mm, y * mm, z * mm), (0, 0, h * mm), rgba, text=t)

    def draw(self):
        s = self.status or {}
        arr = MarkerArray()
        out = arr.markers
        floor = W.FLOOR_Z
        x0, x1 = W.ORIGIN_X, W.CX[-1] + W.BLOCK_L / 2
        y0, y1 = W.ORIGIN_Y, W.CY[-1] + W.BLOCK_W / 2
        # 설치 구역 바닥 (자갈), 벽
        out.append(self.box("area", 0, (x0 + x1) / 2, (y0 + y1) / 2, floor - 6, floor, x1 - x0 + 20, y1 - y0 + 20,
                            (0.80, 0.72, 0.55, 1.0)))
        out.append(self.box("area", 1, x0 - 5, (y0 + y1) / 2, floor - 6, W.TOP_Z + 10, 10, y1 - y0 + 30,
                            (0.45, 0.45, 0.50, 1.0)))                                      # -X 벽
        out.append(self.box("area", 2, (x0 + x1) / 2, y1 + 5, floor - 6, W.TOP_Z + 10, x1 - x0 + 30, 10,
                            (0.45, 0.45, 0.50, 1.0)))                                      # +Y 벽
        out.append(self.text("label", 0, (x0 + x1) / 2, y1 + 40, W.TOP_Z + 40, "설치 구역 (인도)", 18))

        # 칸: 상태 색, 끝난 칸은 블록, 검사 결과가 있으면 판정 색
        place = (s.get("place") or {}).get("cells") or [0] * W.N_CELLS
        cur = (s.get("place") or {}).get("current", -1)
        ins = self.insp if self.insp and self.insp.get("seq", 0) > 0 else None
        for idx in range(min(len(place), W.N_CELLS)):
            n = W.hmi_index_to_n(idx)
            cx, cy = W.cell_center(n)
            st = place[idx]
            rgba = CELL_RGBA.get(st, CELL_RGBA[0])
            if ins and idx < len(ins.get("judge", [])) and ins["judge"][idx]:
                rgba = JUDGE_RGBA.get(ins["judge"][idx], rgba)
            top = W.TOP_Z if st == 2 or (ins and ins["judge"][idx]) else floor + 1
            out.append(self.box("cell", idx, cx, cy, floor, top, W.BLOCK_L - 2, W.BLOCK_W - 2, rgba))
            if idx == cur:
                out.append(self.box("cur", 0, cx, cy, floor, W.TOP_Z + 4, W.BLOCK_L + 6, W.BLOCK_W + 6,
                                    (0.1, 0.3, 0.6, 0.25)))
            out.append(self.text("cellno", idx, cx, cy, W.TOP_Z + 18, f"{n + 1}", 16))
        if cur is None or cur < 0:
            out.append(self.mk("cur", 0, Marker.CUBE, (0, 0, 0), (0, 0, 0), (0, 0, 0, 0)))
            out[-1].action = Marker.DELETE

        # 적재 기둥: 바닥판 + 쌓인 블록 (status 개수, 없으면 처음 개수)
        counts = (s.get("stock") or {}).get("counts") or W.STACK_INIT
        for i, (sx, sy) in enumerate(W.SLOTS):
            out.append(self.box("slot", i, sx, sy, W.SLOT_BASE_Z - 5, W.SLOT_BASE_Z, 90, 40, (0.55, 0.55, 0.6, 1.0)))
            c = counts[i] if i < len(counts) and counts[i] is not None else W.STACK_INIT[i]
            for k in range(3):
                vis = k < c
                out.append(self.box("stock", i * 3 + k, sx, sy, W.SLOT_BASE_Z + k * W.STACK_H + 0.5,
                                    W.SLOT_BASE_Z + (k + 1) * W.STACK_H - 0.5, W.BLOCK_W, W.BLOCK_L,
                                    (0.35, 0.84, 0.55, 1.0) if vis else (0, 0, 0, 0)))
            out.append(self.text("slotno", i, sx, sy, W.SLOT_BASE_Z + 3 * W.STACK_H + 25, f"기둥 {i + 1}: {c}개", 14))

        # 평탄화: 긁는 영역 (진행만큼 진해짐), 스크래퍼 (보관 위치 또는 손에)
        f = s.get("flat") or {}
        P = W.FLAT
        fx0, fx1 = sorted((P["start_x"], P["end_x"]))
        done = (f.get("pass_done", 0) / f["passes"]) if f.get("passes") else 0.0
        for k, yy in enumerate((P["start_y"], P["upper_start_y"])):    # 두 인도 바닥 (실측 y, 바닥 z)
            out.append(self.box("flat", k, (fx0 + fx1) / 2, yy, P["floor_z"] - 2, P["floor_z"],
                                fx1 - fx0, 60, (0.76, 0.61, 0.83, 0.25 + 0.6 * done)))
        out.append(self.text("label", 1, (fx0 + fx1) / 2, P["start_y"] - 60, P["work_z"],
                             f"평탄화 {f.get('pass_done', 0)}/{f.get('passes', '-')}회", 16))
        # 스크래퍼 날은 긁는 방향(X)과 직각 → Y 로 150 mm (12-13: 가로로 돌림)
        held = f.get("tool") in ("집음", "반납 중")
        dark = (0.17, 0.24, 0.31, 1.0)
        if HAVE_CAD:     # 12-15 파트1 CAD: 스크래퍼 V5 (원점 = 날끝) · 받침 V1 (원점 = 밑면, 날끝은 밑면 위 7.5)
            out.append(self.cad("stand", 0, "rg2_scraper_stand_v1", (P["pick_x"] * mm, P["pick_y"] * mm, (P["pick_z"] - 7.5) * mm),
                                (0, 0, 0, 1), (0.67, 0.72, 0.72, 1.0)))
            if held:     # 툴: CAD Y(날 폭) = 툴 X, CAD X = 툴 Y, CAD Z(위) = −툴 z → (x, y, z, w) = (√½, √½, 0, 0)
                out.append(self.cad("scraper", 0, "rg2_scraper_v5", (0.0, 0.0, TCP_LEN), (0.70710678, 0.70710678, 0.0, 0.0),
                                    dark, frame=TOOL_FRAME))
            else:
                out.append(self.cad("scraper", 0, "rg2_scraper_v5", (P["pick_x"] * mm, P["pick_y"] * mm, P["pick_z"] * mm),
                                    (0, 0, 0, 1), dark))
        elif held:
            out.append(self.box("scraper", 0, 0, 0, TCP_LEN / mm - 80, TCP_LEN / mm, 75, 20,      # 손가락 끝 ~ 날 끝(TCP). 폭 = 툴 X (집는 자세에서 로봇 −Y)
                                dark, frame=TOOL_FRAME))
        else:
            out.append(self.box("scraper", 0, P["pick_x"], P["pick_y"], P["pick_z"], P["pick_z"] + 80, 20, 75,   # 날 끝 = 집는 TCP z
                                dark))

        # 12-16 다짐판: 거치대(상자 + 판) ↔ 손. 판 밑면 = 쥐는 TCP (HMI view3d·real3d 와 같은 약속).
        #   손: CAD X(판 70) = −툴 x, Y = 툴 y, Z(위) = −툴 z → Y 축 180° = (0, 1, 0, 0)
        th = bool((self.tamp or {}).get("holding"))
        tr = (self.tamp or {}).get("rack_pose") or TAMP_RACK
        tan = (0.49, 0.40, 0.03, 1.0)
        out.append(self.box("tamp_rack", 0, tr[0], tr[1], -45.0, tr[2], 80, 84, (0.52, 0.57, 0.62, 1.0)))
        if HAVE_CAD:
            if th:
                out.append(self.cad("tamper", 0, "rg2_tamper_06", (0.0, 0.0, TCP_LEN), (0.0, 1.0, 0.0, 0.0), tan, frame=TOOL_FRAME))
            else:
                out.append(self.cad("tamper", 0, "rg2_tamper_06", (tr[0] * mm, tr[1] * mm, tr[2] * mm), (0, 0, 0, 1), tan))
        else:
            out.append(self.box("tamper", 0, 0, 0, TCP_LEN / mm - 8, TCP_LEN / mm, 70, 76, tan, frame=TOOL_FRAME) if th else
                       self.box("tamper", 0, tr[0], tr[1], tr[2], tr[2] + 8, 70, 76, tan))
        out.append(self.text("label", 2, tr[0], tr[1] - 55, 40, "다짐판", 14))

        # 12-16 ④ 롤러: 받침 CAD (밑면 = 꽂힌 바퀴 바닥 − 8) ↔ 손. 바퀴 바닥 = TCP 에서 공구 축으로 35.3 (roller_test.yaml).
        #   손 자세는 스크래퍼와 같음 → 같은 회전 (√½, √½, 0, 0)
        rh = bool(((self.insp or {}).get("roller") or {}).get("held"))
        rp = ROLLER_PICK
        if HAVE_CAD:
            out.append(self.box("roller_stand", 1, rp[0], rp[1], -45.0, rp[2] - 8.0, 74, 56, (0.52, 0.57, 0.62, 1.0)))
            out.append(self.cad("roller_stand", 0, "rg2_roller_stand_v6", (rp[0] * mm, rp[1] * mm, (rp[2] - 8.0) * mm),
                                (0, 0, 0, 1), (0.67, 0.72, 0.72, 1.0)))
            for i, (name, col) in enumerate((("rg2_roller_fork_v6", (0.20, 0.29, 0.37, 1.0)),
                                             ("rg2_roller_wheel_v6", (0.83, 0.33, 0.0, 1.0)))):
                if rh:
                    out.append(self.cad("roller", i, name, (0.0, 0.0, TCP_LEN + WHEEL_D * mm), (0.70710678, 0.70710678, 0.0, 0.0),
                                        col, frame=TOOL_FRAME))
                else:
                    out.append(self.cad("roller", i, name, (rp[0] * mm, rp[1] * mm, rp[2] * mm), (0, 0, 0, 1), col))
        out.append(self.text("label", 3, rp[0], rp[1] - 45, 70, "롤러", 14))

        # 집고 있는 블록 (설치 칸 진행 중 집기 뒤 ~ 내려놓기)
        ph = (s.get("place") or {}).get("phase")
        holding = cur is not None and cur >= 0 and ph in ("이동", "내려놓기") and s.get("gripper_closed")
        out.append(self.box("held", 0, 0, 0, TCP_LEN / mm - 5, TCP_LEN / mm + W.BLOCK_T, W.BLOCK_L, W.BLOCK_W,
                            (0.96, 0.69, 0.25, 1.0) if holding else (0, 0, 0, 0), frame=TOOL_FRAME))
        self.pub.publish(arr)


def main():
    rclpy.init()
    n = WorldNode()
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
