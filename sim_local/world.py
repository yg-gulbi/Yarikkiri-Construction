"""가상 검증용 작업장 모델 (git 에 올리지 않음, sim_local/).

좌표는 실물 코드와 같은 값을 그대로 읽는다 (로봇 베이스, TCP GripperDA_v1 기준, mm).
  적재대·놓는 높이: rokey/block_place_stock.py 상수
  설치 칸 최종 위치·검사 높이: paving_inspect config/inspect.yaml (area, layout, judge)
  평탄화: paving_scraper scraper_sweep.PARAMS
칸 순서 n (0부터) = jhk 가 놓는 순서: X 줄 (415 → 495 → 575 → 628) 마다 Y 175 → 150 → 124.
"""
import os

import yaml
from ament_index_python.packages import get_package_share_directory

from rokey import block_place_stock as B
from paving_scraper.scraper_sweep import PARAMS as _SWEEP
from paving_scraper.flat_precise import PRECISE_PARAMS as _PP
# 12-15 사용자 "실측값으로 전부": 평탄화 노드(jhkzzinmak) 실측값. TCP GripperDA_v1 = 플랜지 + 281 (날 끝)
FLAT = dict(_SWEEP)
FLAT.update(pick_x=_PP["prec_pick_x"], pick_y=_PP["prec_pick_y"], pick_z=_PP["prec_pick_z"],
            start_y=_PP["prec_start_y"], upper_start_y=_PP["upper_prec_start_y"],
            floor_z=_PP["prec_floor_z"] + 6.0, work_z=12.19)   # 바닥 닿는 실측 11.79, 고속 긁는 z 12.19

_cfg = yaml.safe_load(open(os.path.join(get_package_share_directory("paving_inspect"), "config", "inspect.yaml")))
_area, _lay, _judge = _cfg["area"], _cfg["layout"], _cfg["judge"]

ORIGIN_X, ORIGIN_Y = _area["origin_xy"]
ORIGIN_Y = ORIGIN_Y - 0.74   # 12-15: 위쪽 인도 실측 가운데 153.11 (맵 153.85)
ORIGIN_X = 354.6   # 12-15 사용자 "실측값으로 전부": 위쪽 인도 안쪽 벽 x = 평탄화 실측 354.6 (검사 설정 362.08 은 작업맵 값). 1줄은 벽에 밀어 붙임
BLOCK_L = _lay["block"]["length"]          # X 방향 (75)
BLOCK_W = _lay["block"]["width"]           # Y 방향 (24)
BLOCK_T = _lay["block"]["thickness"]       # 두께 (14)
GAP_V = _lay.get("joint_gap_v", _lay.get("joint_gap", 0.0))
N_LINES = int(_lay["cols"])                # X 줄 수 (4)
N_PER = int(_lay["rows"])                  # 줄마다 Y 칸 수 (3)
TOP_Z = _judge["target_z"]                 # 놓인 블록 윗면 (닫은 손가락 끝으로 닿는 Z)
FLOOR_Z = TOP_Z - 17.0                     # 바닥 (12-12 calibrate floor -28.52 ≈ top - 17)

CX = [ORIGIN_X + BLOCK_L / 2 + BLOCK_L * i for i in range(N_LINES)]              # 줄 중심 X
CY = [ORIGIN_Y + BLOCK_W / 2 + (BLOCK_W + GAP_V) * j for j in range(N_PER)]     # 칸 중심 Y (작은 쪽부터)


def cell_center(n):
    """jhk 설치 순서 n (0부터) → 최종 위치 (x, y). 줄 안에서는 Y 큰 쪽부터."""
    line, k = divmod(n, N_PER)
    return CX[line], CY[N_PER - 1 - k]


def hmi_index_to_n(idx, cols=N_PER):
    """HMI 칸 인덱스 (r*cols + c, 3 2 1 / 6 5 4 ...) → 설치 순서 n."""
    r, c = divmod(idx, cols)
    return r * cols + (cols - 1 - c)


N_CELLS = N_LINES * N_PER
SLOTS = list(B.SLOTS)
SLOT_BASE_Z = B.SLOT_BASE_Z
STACK_H = B.BLOCK_H
STACK_INIT = list(B.STACK_INIT)
PLACE_Z, ROW4_PLACE_Z = B.PLACE_Z, B.ROW4_PLACE_Z
ROW4_X = B.ROW4[0][0]
