"""가상 접촉 (git 에 올리지 않음). 두산 에뮬레이터는 툴 힘이 항상 0 이라 누름 측정·밀기가 안 닿는다.
DSR_ROBOT2 를 불러오는 순간 get_tool_force 등을 바꿔 끼워서, 지금 TCP 위치와 가상 작업장(world.py)으로 반력을 만든다.

  install() 을 부른 뒤 실물 코드(main)를 그대로 실행하면 된다. 실물 코드는 고치지 않는다.

반력 모델 (K N/mm x 파고든 깊이)
  Z (누름 측정·내려놓기·검사):
    블록을 들고 있음 → 놓는 높이 (4줄 X 영역이면 ROW4_PLACE_Z, 아니면 PLACE_Z)
    그리퍼 닫힘 → 적재 기둥 위면 맨 위 블록 윗면, 놓인 블록 위면 블록 윗면(+칸별 편차), 설치 구역이면 바닥
    그리퍼 열림 → 없음 (손가락이 블록 양옆으로 내려감)
  밀기 (task_compliance_ctrl 에서 X 나 Y 강성만 낮으면 밀기로 봄):
    -X: 시작 X 바로 앞의 칸 경계 (블록 중심 + 블록 반 길이 + 손가락 5 mm) 에서 닿음
    +Y: 시작 Y 바로 뒤의 칸 경계 (블록 중심 - 블록 반 폭 - 손가락 5 mm) 에서 닿음
  잡기: DO1 을 켤 때 적재 기둥 위에서 윗면보다 낮으면 블록 1개를 듦 (그 기둥 -1)
  놓기: 들고 있다가 DO3 을 켜면 놓은 블록 수 +1 (jhk 순서대로 칸이 채워짐)
  두드려 넣기: 튀어나온 칸을 2 mm 넘게 누를 때마다 편차가 조금씩 줄어듦
"""
import builtins
import os
import subprocess
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world as W  # noqa: E402

K = 2.0                       # 반력 강성 [N/mm]
FINGER = 5.0                  # 손가락 반 두께 [mm]
SLOT_R = 20.0                 # 적재 기둥 위로 보는 XY 반경 [mm]
# 칸별 윗면 편차 [mm] (jhk 순서). 5번 칸 +2.6 (튀어나옴 → 두드려 넣기 가능), 9번 칸 -2.4 (꺼짐 → 두드려 넣기 불가 팝업)
OFFSETS = [0.2, -0.3, 0.1, 0.4, 2.6, -0.2, 0.3, -0.1, -2.4, 0.2, -0.4, 0.1]

# SIM_STOCK="3,3,2,2" 처럼 주면 가상 적재대 개수를 바꿈 (부족 팝업 확인용)
_SIM_STOCK = [int(v) for v in os.environ["SIM_STOCK"].split(",")] if os.environ.get("SIM_STOCK") else list(W.STACK_INIT)
state = {"do": {}, "holding": False, "counts": _SIM_STOCK, "placed": 0,
         "push": None, "offsets": list(OFFSETS)}
_lock = threading.Lock()
_patched = False


def _surface(x, y):
    """지금 TCP 아래에서 닿는 면의 Z (없으면 None)."""
    s = state
    closed = s["do"].get(1, 0) == 1 and s["do"].get(3, 0) == 0
    in_area = W.ORIGIN_X - 10 < x < W.CX[-1] + 60 and W.ORIGIN_Y - 10 < y < W.CY[-1] + 30
    if s["holding"]:
        if in_area:
            return W.ROW4_PLACE_Z if x > W.ROW4_X - 20 else W.PLACE_Z
        return None
    if not closed:
        return None
    for i, (sx, sy) in enumerate(W.SLOTS):
        if (x - sx) ** 2 + (y - sy) ** 2 < SLOT_R ** 2:
            return W.SLOT_BASE_Z + s["counts"][i] * W.STACK_H
    for n in range(s["placed"]):
        cx, cy = W.cell_center(n)
        if abs(x - cx) < W.BLOCK_L / 2 and abs(y - cy) < W.BLOCK_W / 2:
            return W.TOP_Z + s["offsets"][n], n
    return W.FLOOR_Z if in_area else None


REFILL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "refill")


def force_at(pos):
    if os.path.exists(REFILL_FILE):   # touch logs/refill → 가상 적재대를 처음 개수로 다시 채움 (보충 확인용)
        os.remove(REFILL_FILE)
        state["counts"][:] = list(W.STACK_INIT)       # force_at 는 _lock 안에서 불림
        print(f"[fake] 적재대 보충 → {state['counts']}", flush=True)
    x, y, z = pos[:3]
    p = state["push"]
    if p is not None:                                  # 밀기: 그 축만
        axis, x0, y0 = p
        f = [0.0] * 6
        if axis == 0:
            ts = [cx + W.BLOCK_L / 2 + FINGER for cx in W.CX] + [W.ORIGIN_X + FINGER]
            t = max((v for v in ts if v < x0 - 5.0), default=None)
            if t is not None:
                f[0] = K * max(0.0, t - x)
        else:
            us = [cy - W.BLOCK_W / 2 - FINGER for cy in W.CY]
            u = min((v for v in us if v > y0 + 5.0), default=None)
            if u is not None:
                f[1] = -K * max(0.0, y - u)
        return f
    surf = _surface(x, y)
    cell = None
    if isinstance(surf, tuple):
        surf, cell = surf
    pen = 0.0 if surf is None else max(0.0, surf - z)
    if cell is not None and pen > 2.0 and state["offsets"][cell] > 0.5:   # 두드려 넣기
        state["offsets"][cell] = max(0.0, state["offsets"][cell] - 0.05)
    return [0.0, 0.0, K * pen, 0.0, 0.0, 0.0]


def rviz_gripper(index, val):
    """RViz 그리퍼를 DO 에 맞춤: DO1 켬 → 'c', DO3 켬 → 'o' (에뮬레이터 DO 는 읽어도 늘 0 이라 보낼 때 바로 전달)."""
    cmd = {1: "c", 3: "o"}.get(int(index)) if int(val or 0) == 1 else None
    if cmd:
        subprocess.Popen(["ros2", "service", "call", "/onrobot/sendCommand", "onrobot_rg_msgs/srv/SetCommand",
                          "{command: '%s'}" % cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _patch(dr):
    global _patched
    _patched = True
    orig_posx = dr.get_current_posx
    orig_do = dr.set_digital_output
    orig_tc = dr.task_compliance_ctrl
    orig_rc = dr.release_compliance_ctrl

    def get_tool_force(ref=None):
        pos = orig_posx(ref=dr.DR_BASE)[0]
        with _lock:
            return force_at(pos)

    def set_digital_output(index, val=None):
        r = orig_do(index, val)
        rviz_gripper(index, val)
        with _lock:
            state["do"][int(index)] = int(val or 0)
            if int(val or 0) == 1:
                pos = orig_posx(ref=dr.DR_BASE)[0]
                if int(index) == 1 and not state["holding"]:
                    for i, (sx, sy) in enumerate(W.SLOTS):
                        top = W.SLOT_BASE_Z + state["counts"][i] * W.STACK_H
                        near = (pos[0] - sx) ** 2 + (pos[1] - sy) ** 2 < SLOT_R ** 2
                        if near and state["counts"][i] > 0 and pos[2] < top:
                            state["counts"][i] -= 1
                            state["holding"] = True
                            print(f"[fake] {i + 1}번 기둥에서 블록 잡음 → 남은 {state['counts']}", flush=True)
                if int(index) == 3 and state["holding"]:
                    state["holding"] = False
                    state["placed"] += 1
                    print(f"[fake] 블록 놓음 ({state['placed']}개째)", flush=True)
        return r

    def task_compliance_ctrl(stx=None, *a, **k):
        r = orig_tc(stx, *a, **k) if stx is not None else orig_tc(*a, **k)
        s = list(stx or [3000] * 6)
        axis = next((i for i in (0, 1) if s[i] <= 300), None)
        with _lock:
            if axis is not None:
                pos = orig_posx(ref=dr.DR_BASE)[0]
                state["push"] = (axis, pos[0], pos[1])
            else:
                state["push"] = None
        return r

    def release_compliance_ctrl(*a, **k):
        with _lock:
            state["push"] = None
        return orig_rc(*a, **k)

    dr.get_tool_force = get_tool_force
    dr.set_digital_output = set_digital_output
    dr.task_compliance_ctrl = task_compliance_ctrl
    dr.release_compliance_ctrl = release_compliance_ctrl
    print("[fake] 가상 접촉 켬 (get_tool_force, set_digital_output, compliance)", flush=True)


def install_gripper_only():
    """평탄화 노드용: 힘은 건드리지 않고 DO → RViz 그리퍼만 연결."""
    real_import = builtins.__import__
    done = []

    def hook(name, *a, **k):
        m = real_import(name, *a, **k)
        dr = sys.modules.get("DSR_ROBOT2")
        if not done and dr is not None and hasattr(dr, "set_digital_output"):
            done.append(1)
            orig = dr.set_digital_output

            def set_digital_output(index, val=None):
                r = orig(index, val)
                rviz_gripper(index, val)
                return r
            dr.set_digital_output = set_digital_output
        return m
    builtins.__import__ = hook


def install(placed=0):
    """placed: 처음부터 놓여 있는 블록 수 (검사 노드는 따로 돌므로 12 로 줌)."""
    state["placed"] = placed
    real_import = builtins.__import__

    def hook(name, *a, **k):
        m = real_import(name, *a, **k)
        if not _patched and "DSR_ROBOT2" in sys.modules and hasattr(sys.modules["DSR_ROBOT2"], "get_tool_force"):
            _patch(sys.modules["DSR_ROBOT2"])
        return m
    builtins.__import__ = hook
