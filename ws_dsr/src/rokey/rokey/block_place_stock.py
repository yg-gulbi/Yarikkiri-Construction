#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
적재대 4칸에서 블록을 찾아 잡고 (윗면 누름 측정) -> 4줄 x 3개 = 12개 놓기 + 밀기 (고정 좌표, 비전 없음)
Doosan M0609 + RG2, ROS2 Jazzy (DSR_ROBOT2)

잡기 (새 방식, chan 브랜치 paving_stock/stock_probe.py 알고리즘에 우리 값):
  [시작할 때 한 번만] 적재대 4칸을 차례로 다문 그리퍼로 순응 상태에서 천천히(10mm/s) 눌러
     반력이 2N 늘면 멈춤 -> 칸마다 맨 위 윗면 Z와 개수 ("눌러보니 3개 있습니다")
  [블록마다] 칸 순서 1 -> 2 -> 3 -> 4 -> 1 ... 한 장씩 (모든 칸이 한 층씩 같이 내려감)
  1) 높은 이동 높이(TRAVEL_Z)로 칸 위로 이동, 그리퍼를 90도 돌린 자세(PICK_DRZ)로 바꿈
  2) 그리퍼 벌림 -> 그 칸 윗면 - grip_depth(기본 33.27mm, -p grip_depth:=값 으로 조정)까지 내려가 잡기 -> TRAVEL_Z로 상승
  3) 다시 재지 않고, 그 칸 윗면을 BLOCK_H(15mm) 낮춰 둠 (다음 층)
놓기 (기존 block_place_rows.py와 같음): 그리퍼를 원래 자세로 돌려서
  (자갈 위라서 내려놓을 때는 윗면 측정처럼 순응 상태로 천천히 눌러 바닥에 닿으면 멈추고 놓음)
  1~3줄: 쥔 채 +Y 밀기 -> 놓기 -> -X 밀기 / 4줄: block_place_only.py 위치, 쥔 채 +Y 밀기 -> 놓기 -> -X 밀기 -> 1·2·3번 모두 옆에서 +Y 밀기
  모든 블록: 밀기 뒤 윗면 누르기 (12-16)

실행:
  ros2 launch m0609_rg2_bringup bringup.launch.py mode:=real host:=192.168.1.100
  ros2 run rokey block_place_stock
  ros2 run rokey block_place_stock --ros-args -p grip_depth:=30.0   # 잡는 깊이만 바꿔서 실행
  ros2 run rokey block_place_stock --ros-args -p wait_hmi:=true     # HMI [시작]을 누르면 시작
  ros2 run rokey block_place_stock --ros-args -p area:=lower        # 아래쪽 인도 (놓는 위치 전체 Y -272.71mm)
  (HMI 를 쓰면 [계획 적용]의 설치 구역(위쪽/아래쪽/양쪽 인도)이 area 보다 우선)

HMI 연동 (hmi_link.py, paving_hmi 의 /paving/status, /paving/cmd):
  기본으로 진행 상황을 HMI 에 보내고, HMI 의 일시정지/재개/정지/비상정지를 따른다 (동작 사이에서 멈춤).
  -p wait_hmi:=true  : 바로 시작하지 않고 HMI [시작]을 기다림, 끝나도 노드가 남아서 결과를 보여 줌 (Ctrl+C 로 종료)
  -p hmi:=false      : HMI 연결 끔 (예전과 같음)

통합 (2026-12-13, chan): 공정 4단계를 모두 연결
  ① 적재대 확인 (이 스크립트) → ② 평탄화: link.run_flat() 이 평탄화 노드(paving_scraper scraper_node)에 맡기고 기다림
  → ③ 블록 설치 (이 스크립트, 칸마다 /paving/install_result PLACED 발행)
  → ④ 단차 검사: link.run_inspect() 가 검사 노드(paving_inspect inspect_node)에 맡기고 기다림
  이어서 하기: 평탄화·검사를 끝냈으면 건너뜀 (prog flat_done / inspected). 설치를 다 끝냈으면 적재대 측정도 건너뜀
  HMI 수동 조작 (대기·정지·완료): 홈(HOME_J) / 그리퍼 열기·닫기 / 재고 측정 → manual(), 속도 % → change_operation_speed
  칸 번호: HMI 에 3 2 1 / 6 5 4 / 9 8 7 / 12 11 10 (위가 먼 줄)으로 보이는 순서가 이 스크립트가 놓는 순서와 같다
  적재대 부족 (12-13): 측정 합계가 남은 칸보다 적으면 HMI 팝업(STOCK_SHORT)으로 물어봄
    [있는 만큼 진행] 진행 (다 쓰면 NO_STOCK 팝업) / [보충 후 재측정] 다시 잼 / [정지]
    HMI 없이(-p hmi:=false) 돌리면 예전처럼 있는 만큼 진행. 동작·좌표는 바꾸지 않음
  flat / inspect 파라미터 (12-14): false 면 ②·④ 를 건너뜀 (launch 의 flat:=false / inspect:=false 가 넘겨 줌)
  적재대 빔 (12-13): 설치 중 블록이 떨어지면 NO_STOCK 팝업 [보충 후 재개] / [정지]
    재개: 적재대를 다시 재고 그 칸부터 계속. HMI 없으면 예전처럼 멈춤
"""
import math
import time

import rclpy
import DR_init

from rokey.hmi_link import (HmiLink, NullLink, StopJob, CELL_WAIT, CELL_DOING, CELL_DONE,
                            STOPPED, DONE)

# ===================================== 0. 로봇 설정 =====================================
ROBOT_ID = "dsr01"
ROBOT_MODEL = "m0609"

DR_init.__dsr__id = ROBOT_ID
DR_init.__dsr__model = ROBOT_MODEL

# ===================================== 1. 적재대 (잡기) =====================================
# 1번 칸: 그리퍼를 다문(DO1) 상태로 TP에서 읽은 값 (2026-12-11)
SLOT1_X, SLOT1_Y = 280.01, 152.38   # 12-14 오후: 적재대 옮긴 뒤 새 값 (이전 277.70, 158.91)
# 칸 배치: 1번 기준 Y -120mm, X -55mm, X -55mm & Y -120mm
# 12-14 오후: 실측 칸 간격 Y 111 (작업맵 STL 과 같음) -> 2, 4번 Y = 152.38 - 111 - 1.37 = 40.01 (사용자)
SLOT_DX, SLOT_DY = -51.0, -112.37   # X 도 실측 51 (이전 55)
SLOTS = [
    (SLOT1_X,           SLOT1_Y),              # 1번
    (SLOT1_X,           SLOT1_Y + SLOT_DY),    # 2번 (Y -120)
    (SLOT1_X + SLOT_DX, SLOT1_Y),              # 3번 (X -55)
    (SLOT1_X + SLOT_DX, SLOT1_Y + SLOT_DY),    # 4번 (X -55, Y -120)
]
# 12-14: 12 -> 15 로 되돌림. 12-11 에 잡는 깊이를 얕게 하려고 12 로 줄였는데 개수 계산에도 쓰여서
#        바닥판을 9 mm 높게 잡음 -> 1개 있는 칸을 0개로 셈 (계산 0.50 층). 잡는 깊이·이동 높이는 아래에서 숫자로 고정
BLOCK_H = 15.0          # 블록 한 층 높이 [mm] (chan 실측 약 14.8)
MAX_STACK = 6           # 칸당 최대 개수 (12-14: 3 -> 6. 4칸 x 6 = 24개 = 양쪽 인도 12 + 12)
# 예전: 1번 칸에서 그리퍼 다물고(DO1) 읽은 Z 16.99 = 블록 3개가 쌓인 맨 위 윗면
# (처음에 '빈 바닥판'으로 잘못 가정 -> 모든 칸을 0개로 계산해서 '모두 비었음'으로 중단됐음)
# 12-14: 6개 쌓은 맨 위 윗면 Z 58.11 (사용자 값) 기준으로 바꿈
# 12-14 오후: 적재대를 옮김. X·Y 는 그대로, Z 만 6.5 mm 낮아짐 (사용자) -> 58.11 - 6.5 = 51.61
RACK_DZ = -6.5
SLOT_TOP_Z = 58.11 + RACK_DZ    # 블록 MAX_STACK(6)개가 쌓인 맨 위 윗면 (다문 그리퍼 기준) = 51.61
SLOT_BASE_Z = SLOT_TOP_Z - MAX_STACK * BLOCK_H     # 빈 바닥판 윗면 = 51.61 - 90 = -38.39
#   실측 확인 (12-14 로그): 빈 칸 -30.49 -> 0.09층, 1개 -14.29 -> 1.17층, 2개 -0.3 -> 2.09층, 3개 14.0 -> 3.06층
STACK_INIT = [6, 6, 6, 6]   # 시작할 때 칸마다 쌓여 있는 개수 (1~4번 칸) -> 합계 24개 (적게 있어도 측정 시작 높이만 높아짐)
# 윗면(다문 그리퍼로 잰 높이)에서 이만큼 아래까지 내려가서 잡음 [mm]
#   RG2는 벌리면 손가락 끝이 올라가므로, 다문 상태로 잰 윗면보다 깊이 내려가야 함
#   57.27 (기존 잡는 위치의 chan 25.59 - 우리 -31.68)로 했더니 블록 2개를 한꺼번에 잡음 -> 한 층(15) 얕게
#   !! 임시값. 3개 쌓인 칸에서 맨 위 1개만 잡히는 높이를 TP로 읽어서 GRIP_DEPTH = 16.99 - (그 Z) 로 바꿀 것
#   42.27(57.27 - 15)로도 2개를 잡음 -> 한 층 더 얕게. 실행할 때 -p grip_depth:=값 으로 바꿀 수 있음
GRIP_DEPTH = 28.27      # 12-14: 33.27 -> 28.27. 잡기 하강을 접촉 감지로 바꾼 뒤 잡는 Z 까지 정확히 내려가서 2개씩 잡음
                        #   (예전 move_down 은 Fz 8 N 에서 멈춰 덜 내려갔고, 꺼낼 때 12 mm 씩만 낮춰서 점점 얕게 잡았음)
PICK_DRZ = 90.0         # 잡을 때 그리퍼 회전 (놓는 자세 RZ 기준) [deg]

# ---------- 잡기 하강 접촉 감지 (12-14) ----------
# 예전: 잡는 Z 12 mm 위부터 순응으로 끝까지 내려감 -> 손가락이 블록 윗면/기둥에 얹혀도 계속 눌러서 안전 정지(복구 모드).
# 지금: 윗면 + PICK_CLEAR_DZ 부터 접촉 감지 하강(적재대 측정과 같은 방식). 잡는 Z 까지 안 닿고 가면 정상.
#       도중에 닿으면 멈추고, 그때 힘·모멘트(BASE 기준)로 닿은 점이 그리퍼 중심에서 어느 쪽인지 계산해서 로그에 남김
#       -> 들어 올려 그 방향으로 PICK_RETRY_SHIFT 만큼 옮겨 다시 (최대 PICK_RETRIES 번) -> 그래도면 HMI 에 물어봄
# 닿은 점 r 의 계산: 아래로 누르는 반력 Fz 가 r 에서 걸리면 M = r x F -> r_x = -dMy/dFz, r_y = dMx/dFz
# !! 부호는 실기 로그로 확인 전 (두산 모멘트 기준점·부호 미확인). 반대로 가면 PICK_SHIFT_SIGN 을 -1 로
#    손가락이 블록 윗면에 얹힘 = 블록이 그 손가락 쪽으로 치우침 -> 닿은 쪽(+r)으로 옮김 (PICK_SHIFT_SIGN = +1)
PICK_CLEAR_DZ = 15.0        # 윗면보다 이만큼 위에서 접촉 감지 하강 시작 [mm]
PICK_VEL = 15.0             # 잡기 하강 속도 [mm/s]
PICK_STIFF_Z = 500.0        # 잡기 하강 중 Z 강성 [N/m]
PICK_CONTACT_FORCE = 5.0    # 반력이 이만큼 늘면 걸림 [N] (윗면 측정 2 N 보다 크게: 기둥 가이드에 스치는 정도는 무시)
PICK_TIMEOUT = 15.0         # [s]
PICK_RETRIES = 2            # 걸렸을 때 옮겨서 다시 내려가는 최대 횟수
PICK_RETRY_SHIFT = 5.0      # 한 번에 옮기는 거리 [mm] (12-18 사용자 "5mm로", 전 3)
PICK_SHIFT_SIGN = +1        # +1: 닿은 쪽으로 옮김, -1: 반대쪽 (실기 로그로 정할 것)
PICK_MIN_DFZ = 1.0          # 이보다 작은 Fz 변화면 방향 계산 안 함 [N]

# 기둥(L자) 위로 지나가는 이동 높이: 바닥판 + 기둥 높이 + 여유 (chan: 기둥 170, 여유 30)
POST_H, SAFE_DZ = 170.0, 30.0
TRAVEL_Z = 180.99       # 12-11~12-13 실기에서 쓴 값 (그때 바닥판 -19.01 + 200). BLOCK_H 를 15 로 바꿔도 이동 높이는 그대로

# 윗면 누름 측정 (chan stock_probe.py 실기 확인 값)
PROBE_CLEAR_DZ = 15.0   # 최대로 쌓인 윗면보다 이만큼 위에서 측정 하강 시작 [mm]
PROBE_VEL = 10.0        # 측정 하강 속도 [mm/s]
PROBE_CONTACT_FORCE = 2.0   # 반력이 이만큼 늘면 닿음 [N]
PROBE_STIFF_Z = 500.0   # 측정 하강 중 Z 강성 [N/m]
PROBE_TIMEOUT = 20.0    # 칸 하나 최대 측정 시간 [s] (12-14: 15 -> 20. 6층 위 88 에서 빈 바닥 -38 까지 126 mm / 10 mm/s)
PROBE_MIN_Z = SLOT_BASE_Z - 0.4 * BLOCK_H       # 바닥판보다 이만큼 더 내려가면 측정 실패
# 닿음 판정 (윗면 측정·놓기 공통, 12-14): 순응을 켜고 이만큼 기다린 뒤 기준 힘을 잼, 기준을 넘는 값이 연속 몇 번이어야 닿음
CONTACT_SETTLE = 0.3       # [s]
CONTACT_HITS = 3           # 20 ms 간격 -> 약 0.06 s
CONTACT_BLIND = 0.45       # 하강 시작 뒤 이 시간 동안은 판정 안 하고, 끝 0.15 s 값으로 기준을 다시 잡음 [s] (약 3 mm)
CONTACT_MIN_TRAVEL = 4.0   # 시작에서 이만큼도 안 내려가서 닿았다고 나오면 오판 의심 -> 한 번 다시 [mm]

# 놓기 걸림 감지 (12-14): 블록을 중앙에서 벗어나게 잡아 옆 경계석(벽)에 걸치면 평소보다 높은 데서 닿음
#   -> 내려놓지 않고 들어 올려 벽 반대쪽으로 옮겨서 다시 내림. 평소 닿는 높이는 기준 +3~+5.4 mm (12-14 실기)
PLACE_HIGH_DZ = 9.0        # 닿은 Z 가 기준(PLACE_Z / ROW4_PLACE_Z)보다 이만큼 넘게 높으면 걸림으로 봄 [mm]
PLACE_RETRY_SHIFT = 5.0    # 다시 놓을 때마다 벽 반대쪽으로 옮기는 거리 [mm] (+X, 1·2번 칸은 -Y 도. 4줄은 X 는 그대로 두고 Y 만, 12-16)
#   3번 칸은 반대로 +Y 로 한 번만 5 mm, 그래도 걸리면 절반(2.5 mm) 자리에서 한 번 더 (12-16 사용자: -Y 벽에 걸림. X 로만 옮기던 때는 2번 다 같은 높이에 걸렸음).
#   두 번(10 mm)이면 먼저 놓은 2번 블록에 닿음: 빈자리 약 31 mm, 블록 약 24.5 mm
PLACE_RETRIES = 2          # 다시 놓기 최대 횟수 (그래도 높으면 경고만 남기고 그 자리에 놓음)

# ===================================== 2. 놓기 (block_place_rows.py와 같음) =====================================
PLACE_Z = -45.42                                    # 놓는 높이 (1~3줄)
# 놓는 자세 RX, RY, RZ [deg] (12-14 고정, 예전엔 시작 자세에서 읽음). 실기 시작 자세 로그 값 (367.42, 3.11, 143.29) 에서
PLACE_ORI = (131.15, 179.97, 131.66)

# 1줄 X (한 줄 안에서는 X 통일). 2, 3줄 = ROW1_X + ROW_DX * (줄-1)
ROW1_X = 415.00
# 줄마다 같은 Y와 SHIFT_DY: (Y, SHIFT_DY). SHIFT_DY None 이면 +Y 밀기 안 함
ROW1 = [
    (175.14, None),     # 1번 (block_place.py). 12-16: 옆에서 미는 +Y 밀기(40) 대신 쥔 채 +Y 로 밂 (사용자 "1번들도 쥔채 Y밀기하고 X밀기")
    (150.46, None),     # 2번 (block_place_2.py). 12-16: 옆에서 미는 +Y 밀기(28) 대신 쥔 채 +Y 로 밂 (push_held_y). 손끝 들어갈 틈이 좁아서
    (124.32, None),     # 3번 (block_place_3.py, X만 밀기)
]
NUM_ROWS = 3
ROW_DX = 80.0

# ---------- 4줄 (block_place_only.py 기준) ----------
DO_ROW4 = True
ROW4_PLACE_Z = -28.96
ROW4 = [
    (628.40, 178.90),   # 1번 (block_place_only.py 티칭값)
    (628.40, 150.46),   # 2번 (추정)
    (628.40, 124.32),   # 3번 (추정)
]
ROW4_PULL_X, ROW4_PULL_Z = 701.53, -9.19
ROW4_PULL_DY = 173.68 - 178.90
ROW4_PUSH_MAX_DIST = 100.0

# ---------- 설치 구역 = 인도 (2026-12-14) ----------
# 위 놓는 위치는 위쪽 인도 기준. 아래쪽 인도는 놓는 위치(1~4줄) 전체를 Y로 -272.71mm. 적재대(SLOTS)는 그대로.
# 12-14: -286 -> -272.71. 작업맵(AI_절대좌표.json) 두 인도 중심 차이 (153.85 - -118.85). 1번 칸이 +Y 벽에서
#   떨어진 거리(위쪽 바깥 면 193.96 - 175.14 = 18.82)가 아래쪽 도로 쪽 면(-78.75)에서도 같음 -> 1번 칸 -97.57.
#   평탄화 실측 두 인도 Y 차이 269.49 와도 비슷. -286 이면 3번 칸(-161.68)이 아래쪽 인도 바깥 면(-158.96) 밖
# HMI [계획 적용]의 설치 구역 (위쪽 / 아래쪽 / 양쪽 인도), HMI 없으면 -p area:=lower.
# 양쪽이면 위쪽 12개 -> 아래쪽 12개. 적재대는 12개만 들어가므로 넘어갈 때 보충을 물어봄.
# 경계석/앞 블록 배치가 위쪽과 같다고 봄 (밀기 방향 -X, +Y 그대로)
AREA_DY = {"upper": 0.0, "lower": -272.71}
AREA_KO = {"upper": "위쪽 인도", "lower": "아래쪽 인도", "both": "양쪽 인도"}

LIFT_DZ = 50.0
SHIFT_DX = 60.0
PUSH_DOWN_DZ = 30.0
APPROACH_DZ = 50.0

VEL, ACC = 300, 300          # 이동 높이에서 나르기 (12-17 사용자 "전부 300으로 바꿔보고", 전 200/200. 거리 230~440 mm 라 가속도 200 이면 300 까지 못 올라감)
FAR_X, FAR_VEL, FAR_ACC = 600.0, 300, 200   # 출발·도착 중 하나라도 이보다 멀면 가속도만 낮게 (4줄 x 628: 팔이 거의 펴져 손끝이 조금만 빨라도 관절이 크게 돎)
#   12-17: 150/100 -> 300/200. 실기 기록(paving.db 12-16~17) 3번 관절 최고 94 °/s, 한계 180 (HMI 정지 175). 팔이 펴진 끝에서는 가속도의 제곱근만큼 빨라짐
AIR_VEL, AIR_ACC = 300, 300  # 공중 수직 이동: 적재대 측정·잡기 시작 높이까지, 잡고 들어 올리기, 놓은 뒤 들기 (12-17 사용자, 전 50/30)
DOWN_VEL, DOWN_ACC = 50, 30   # 블록·경계석 가까이에서 (닿을 수 있는 구간이라 12-17 에도 그대로)

# ---------- 하강 순응제어 ----------
COMPLY_DZ = 12.0
DOWN_STX = [3000, 3000, 1000, 200, 200, 200]
DOWN_CONTACT_FZ = 8.0
Z_TOL = 0.5

# ---------- 놓기 누름 하강 (자갈 위: 바닥 높이가 일정하지 않음, 윗면 측정과 같은 방식) ----------
PLACE_CLEAR_DZ = 27.5       # 놓는 높이보다 이만큼 위에서 누름 하강 시작 [mm] (자갈이 높게 깔린 곳 대비)
#   12-16: 15 -> 25. 경계석에 닿는 높이가 +13~15 라, 15 에서 시작하면 처음 CONTACT_BLIND(3~4 mm) 안에서 닿아
#   판정을 못 하고 기준 힘까지 닿은 채로 잡음 (3줄 1번이 경계석에 부딪혀 기울어 놓였는데 정상으로 봄)
# 경계석 높이 구간에서만 민감하게 (12-16 사용자 "판단하는걸 좀더 민감하게"): 이 구간엔 바닥이 없으므로 조금만 닿아도 경계석으로 봄
PLACE_EDGE_DZ = 10.5        # 기준 + 이 값보다 위에 있는 동안 [mm] (평소 바닥은 +5.8~+8.4, 걸림 판정 PLACE_HIGH_DZ 9 + 멈출 때 더 내려가는 1.5)
PLACE_EDGE_FZ = 2.0         # 위로 받치는 힘 변화 [N] (적재대 윗면 측정에서 쓰는 값과 같음. 바닥은 PLACE_CONTACT_FORCE 3 그대로)
PLACE_EDGE_FXY = 2.0        # 옆으로 미는 힘 변화 [N] (블록 옆면이 경계석 모서리에 비스듬히 닿는 경우)
PLACE_MAX_SINK = 15.0       # 놓는 높이보다 이만큼 더 내려가도 안 닿으면 그 자리에서 놓음 [mm]
PLACE_VEL = 15.0            # 누름 하강 속도 [mm/s] (12-16 사용자 "내려찍는 속도가 너무 느린데": 10 -> 15)
#   빨라진 만큼 처음 판정 안 하는 구간도 약 5 mm 로 늘어 시작을 25 -> 27.5 로 (옆 블록에 얹히는 높이 +21 보다 위에서 판정 시작)
PLACE_FAST_DZ = 37.5        # 여기까지는 나르는 속도로 내려감 [mm] (전: APPROACH_DZ 50)
PLACE_CONTACT_FORCE = 3.0   # 반력이 이만큼 늘면 바닥(자갈)에 닿음 [N] (블록을 든 채라 측정 때 2N보다 조금 크게)
PLACE_STIFF_Z = 500.0       # 누름 하강 중 Z 강성 [N/m]
PLACE_TIMEOUT = 15.0        # 블록 하나 최대 누름 하강 시간 [s]

# ---------- 벽까지 밀기 ----------
PUSH_VEL, PUSH_ACC = 5, 5
PUSH_STIFFNESS = 200
PUSH_CONTACT_FORCE = 4     # 3N은 바닥 마찰만으로 벽 전에 멈춤 -> 4N (block_place_rows와 같음)
# 12-15 사용자: "밀 때 물체가 안 느껴지면 멈추게 해 줘야 할 듯, 이미 들어가 있으면 허공을 밀고 있더라"
#   (예전엔 벽 힘 4 N 이 올 때까지 최대 거리(1~3줄 PUSH_MAX_DIST, 4줄 100 mm)를 다 감).
#   블록을 끌면 바닥 마찰이 약 3 N 이라, 이 거리를 가는 동안 PUSH_LOAD_FORCE 도 한 번 안 느껴지면 밀 블록이 없다고 보고 멈춤.
#   거리: 4줄 당기는 자리(X 701.53) → 블록 뒷면 약 33 mm (+ 여유), 1~3줄도 블록까지 SHIFT_DX 60 − 반 블록 정도라 같은 값.
PUSH_FREE_MM = 45.0        # 이만큼 가도록 블록이 안 느껴지면 멈춤 [mm]
PUSH_LOAD_FORCE = 1.5      # 이 힘 이상이 한 번이라도 느껴지면 '블록을 밀고 있음' [N] (마찰 약 3 N, 잡음 약 0.3 N)
# 줄마다 따로 (1~3줄 번호: 접촉 판단 힘 [N]). 없는 줄은 PUSH_CONTACT_FORCE
#   3줄: 실기에서 X, Y 밀기 모두 덜 밀림 (자갈 없을 때도) -> 6N으로 올리니 잘 밀림 (2026-12-12)
#   1, 2줄도 같은 값으로 맞춤 (4줄은 아래 ROW4_PUSH_FORCE)
#   12-17 사용자 "4번째줄처럼 123줄도 다 바꿔줄레 힘을, 순응제어하고": 6 N·강성 200 -> 4줄 -X 와 같은 25 N·1000.
#   거리: 벽까지 33~48 mm (로그) + 25 N 이 나오는 25 mm = 58~73 mm < PUSH_MAX_DIST 80. +Y (쥔 채) 는 이미 4줄과 같은 15 N·1000
#   12-17 사용자 "25n으로한거같은데 그건 다시 원상복귀하고 해보자": 25 N·1000 -> 원래 6 N·200
ROW_PUSH_FORCE = {1: 6.0, 2: 6.0, 3: 6.0}
ROW_PUSH_STIFFNESS = PUSH_STIFFNESS
PUSH_MAX_DIST = 80.0       # 시작점이 놓은 X + SHIFT_DX(60)라 60이면 놓은 X에서 멈춤 -> 20mm 더
# 4줄 -X 밀기 (12-16 사용자 "힘 더 주자 ... 돌이 끼여있으면 못 밀을 때가 ... 진짜 억지로 끼워놓을 정도로"): 4 N -> 25 N.
#   힘 = 강성 x (목표 - 실제). 강성 200 N/m 이면 끝까지 가도 약 13 N 이라 힘 기준만 올리면 안 나옴 -> 1000 으로 같이 올림
#   (25 N 에 25 mm 더 감, 4 N·200 의 20 mm 와 비슷해 걸리는 시간도 비슷). HMI 힘 정지 40 N 보다 낮게
# 12-17 사용자 "25n말고 그냥 6n으로하자 애초에 돌이 끼이질않으니까 이제" -> 1~3줄과 같은 6 N·200.
#   직전 실기 4줄 2번: X 668 에서 닿고도 25 N 이 안 나와 611 까지 57 mm 더 감 (손끝이 블록 윗면을 타고 넘은 것으로 봄)
ROW4_PUSH_FORCE = 6.0
ROW4_PUSH_X_STIFFNESS = PUSH_STIFFNESS
ROW4_PUSH_STIFFNESS = 1000       # +Y 밀기 (15 N) 용
# 4줄 +Y 밀기 (12-16 사용자 "4번째 줄 ... Y축으로 블록 잡고 움직이는 거 빼고 ... 1번2번3번 전부다 Y로 밀기 넣자"): -X 로 민 뒤 다문 손끝으로 옆에서.
#   힘 15 N: -X 25 N 으로 앞줄에 끼워 놓은 뒤라 1~3줄의 6 N 으로는 안 움직일 수 있음
ROW4_PUSH_Y_FORCE = 15.0
ROW4_PUSH_Y_DIST = 45.0          # 1번: 블록까지 17.5 + 틈 + 15 N 이 나오는 거리 15
ROW4_PUSH_Y_SHIFT = (40.0, 28.0, 28.0)      # 칸마다 놓은 Y 에서 -Y 로 떨어진 시작 거리 (1·2번은 1~3줄과 같은 값)
ROW4_PUSH_Y_Z = -18.0            # 1·2번 미는 높이 (1~3줄과 같음. 블록 윗면 약 -10.5)
#   3번은 -Y 경계석과 사이에 손끝이 못 들어감 -> 경계석 위로 지나가며 밈. 경계석 윗면 약 -17 (손끝이 눌린 로그), 블록 윗면 약 -10.5
ROW4_PUSH_Y_Z3 = -14.5
ROW4_PUSH_Y_Z3_MAX = -12.5       # 경계석에 닿아 이보다 높아져야 하면 블록 위로 미끄러지므로 안 밈
BLOCK_PITCH_Y = 24.7             # 밀어 붙인 블록 사이 거리 [mm] (로그: 1번 159.3, 2번 134.5 에서 멈춤)
# 1~3줄 모든 칸 쥔 채 +Y 밀기 (12-16 사용자 "4번째줄 3번째꺼에서 y+방향으로도 밀어야할듯" → "모든줄 ... 넣어줘 3번째에"): 벌리기 전에 블록을 쥔 채로 2번·1번 쪽으로 밀어 붙임.
#   옆에서 못 미는 이유: 3번과 -Y 벽 사이에 손가락이 들어갈 틈이 없음 (그래서 전에는 3번만 Y 밀기가 없었음)
HELD_PUSH_Y_FORCE = 15.0    # [N] 블록 3개를 같이 끄는 마찰(개당 약 3 N)보다 크게
HELD_PUSH_Y_STIFFNESS = 1000
# 12-17 사용자 "블록을 놓을때 땅을 눌러서 그런것도 있는거같애": 닿음 기준 3 N 인데 멈출 때는 2~12 N 으로 누르고 있고 (로그),
#   그대로 +Y 로 끌어서 자갈이 밀림 -> 1~3줄은 닿은 뒤 이만큼 들어 누르는 힘을 풀고 밂. 벌리면 이만큼 떨어짐 [mm]
HELD_LIFT = 2.0
# 타고 넘었을 때 되돌아오기: 4줄에 먼저 넣고 (아래), 1~3줄에도 같게 (12-16 사용자 "1~3줄에도 똑같이 넣어줘". 2줄 3번이 22.9 mm 가서 2번 위에 놓인 적 있음)
# 4줄 쥔 채 +Y (12-16 사용자 "벽있어서 괜찮을거같은데 한번해보자"): 블록이 벽에 걸쳐 떠 있어 앞 블록·경계석을 타고 넘을 수 있음
#   -> 평소 자리보다 HELD_OVER 넘게 가면 놓지 않고 평소 자리 - 1 mm 로 되돌아와 다시 내림
HELD_EXTRA = 17.0      # 목표 = 평소 자리 + 이 값 [mm] (15 N 이 나오는 거리 15 + 2). 막히지 않아도 여기까지만
HELD_OVER = 4.0        # [mm] 1~3줄 1번이 멈춘 자리는 평소 자리 -1.5 ~ +2.4 였음
# 4줄 윗면 누르기 (12-16 사용자 "4번째 줄은 누르는것도 해야할듯 z아래방향으로"): -X 밀기 뒤 다문 손끝으로 누름.
#   4줄은 먼 쪽 벽 위에 걸쳐 놓고 -X 로 밀어 떨어뜨리므로 뒤쪽이 떠 있을 수 있음 -> 뒤쪽 먼저, 그다음 가운데
#   놓인 블록 윗면은 약 Z -9.5, 벽에 걸쳐 있으면 약 +5.5
ROW4_PRESS_XS = [640.0, 618.0]   # 블록 X 약 581~656
ROW4_PRESS_START_Z = 22.0
PRESS_START_DZ = 40.0            # 누르기 시작 Z = 놓은 Z + 이 값 (12-16 "애초에 좀 아래까지 이동": 윗면은 놓은 Z + 약 27 -> 13 mm 위에서 시작. 22 를 넘지 않음)
ROW4_PRESS_MIN_Z = -35.0         # 목표 Z. 윗면보다 20 mm 넘게 아래여야 30 N 이 나옴 (강성 1500)
ROW4_PRESS_FORCE = 6.0           # [N] (12-17 사용자 "30말고 6으로", 전 30: HMI 힘 정지 40 N 보다 낮게. 실제 멈춤 30.1~33.5 N). 6 N 은 윗면 닿고 약 4 mm (강성 1500)
ROW4_PRESS_VEL, ROW4_PRESS_STIFF_Z, ROW4_PRESS_TIMEOUT = 10.0, 1500.0, 15.0
# 1~3줄도 매번 누름 (12-16 사용자 "그냥 매번 누르게하자"). 높이·힘은 4줄과 같은 값, 자리는 밀기가 멈춘 곳에서 계산 (12-16 로그)
PRESS_FROM_HIT_X = 50.0          # 블록 가운데 X = -X 밀기가 멈춘 X - 이 값 (4줄: 668.5 -> 618)
PRESS_BACK_DX = 22.0             # 뒤쪽 = 가운데 + 이 값 (4줄: 640 - 618)
PRESS_FROM_HIT_Y = 22.5          # 블록 가운데 Y = +Y 밀기가 멈춘 Y + 이 값 (1번: 159.2 에서 멈춤, +Y 벽 193.96 - 블록 반 12.25 = 181.7)
PRESS_HIT_DY = 6.5                # 1번 블록이 밀려 들어간 보통 거리: 가운데 Y = 원래 놓는 Y + 이 값 (175.14 -> 181.7)
PRESS_HIT_Y_TOL = 5.0            # 블록 가운데가 평소보다 이만큼 넘게 +Y 로 가면 타고 넘은 것으로 봄 (12-16 3줄 1번: 168.63 에서 멈춤 -> 벽 바로 옆 191)
PRESS_NOHIT_DX = -25.0           # -X 밀기가 멈춘 X 를 모를 때: 가운데 = 원래 놓는 X + 이 값 (1줄 -23, 2줄 -28)
# +Y 밀기 하강 걸림 (12-16 사용자 "안 닿고 내려놓으면 기존처럼 하고 닿을 때마다 1mm씩 줄여서 이동하고 y 미는 게"):
#   놓기가 벽에 걸려 -Y 로 5 mm 옮겨 놓으면 밀기 시작점(놓은 Y - SHIFT_DY)도 같이 5 mm 밀려 -Y 경계석에 닿음
#   -> 내려가다 닿으면 들어 올려 SHIFT_DY 를 1 mm 줄여(블록 쪽으로) 다시 내려감. 안 닿으면 예전 시작점 그대로
PUSH_Y_STEP = 1.0           # 닿을 때마다 줄이는 거리 [mm]
PUSH_Y_RETRIES = 5          # 최대 횟수 (4줄 1번 40 -> 35, 2번 28 -> 23. 1~3줄은 12-16 부터 쥔 채 밂). 22.5(블록 반 12.25 + 손끝 반 약 10.2) 아래면 손끝이 블록 위로 올라감. 그래도 닿으면 +Y 밀기 건너뜀
PUSH_Y_CLEAR_DZ = 25.0      # 밀기 높이보다 이만큼 위에서 하강 시작 [mm] (처음 0.45 s = 약 6 mm 는 판정 안 하므로 경계석 윗면보다 넉넉히 위)
PUSH_Y_DOWN_VEL = 15.0      # [mm/s]
PUSH_Y_DOWN_FORCE = 5.0     # 반력이 이만큼 늘면 닿음 [N]
PUSH_Y_DOWN_STIFF_Z = 1500.0    # [N/m] 5 N 에 3.3 mm. 500 이면 10 mm 나 밀려야 5 N 이라 밀기 높이 근처에서 닿은 것을 놓침
PUSH_Y_Z_TOL = 2.0          # 5 N 이 안 됐어도 밀기 높이보다 이만큼 넘게 덜 내려갔으면 닿은 것으로 봄 [mm] (약 3 N)
# ---------- 1~3줄: 벽 쪽 앞을 들어 기울여서 놓기 (12-17, 끄기: launch tilt_test:=false) ----------
# 처음엔 1줄 1번만, 12:18 사용자 "3번째줄까지 다 넣어봐" -> 1~3줄 9칸. 2·3줄은 벽 대신 앞줄 같은 칸 블록의 뒷면에 댐
# 왜: 사용자 "애초에 놓을때 기울여서 놓을까? 그리퍼를 기울이는거지". 뒤쪽 모서리만 자갈에 대고 앞 손가락은 벽 윗면 위로 나오게 해서
#     벽 바로 앞에 놓음 -> 자갈 위로 끄는 거리 약 23 -> 2 mm. 통째로 떨어뜨리기(14 mm 필요)보다 덜 튐
TILT_DEG = 12.0            # 그리퍼 위쪽을 +X 로 눕히는 각도 (블록 앞이 약 15.6 mm 들림). 12-17 오후 8° 로 잘못 바꿨다가 사용자 "12도로 되돌려야지"
TILT_GRIP_UP = 5.0         # 평소보다 이만큼 위를 잡음 [mm] (앞 손끝이 벽 윗면보다 약 3 mm 위, 0 이면 4 mm 아래. 실기 값으로 계산)
                           #   12-18 사용자 "7mm말고 5mm만, 너무 불안해" (전 7): 앞 손끝이 벽 윗면보다 약 1 mm 위 (위 두 값 직선 보간, 미확인)
TILT_GAP_X = 2.0           # 눕고 나서 블록 앞면과 닿은 곳 사이 [mm] (전 0.5. 앞 손가락이 벌어질 자리. 남은 틈은 뒤에서 밀어 붙임)
TILT_CLEAR_DZ = 12.0       # 기울이고 벽 쪽으로 가는 높이 = 뒤쪽 모서리가 닿을 높이 + 이 값 [mm]
TILT_UP_DZ = 30.0          # 기울이고 세우는 동작은 그보다 이만큼 더 위에서 (자세가 도는 동안 벽·자갈에 안 닿게) [mm]
TILT_HIGH_DZ = 4.0         # 예상보다 이만큼 넘게 높은 데서 닿으면 벽에 걸린 것 -> 평소 자리에 놓음 [mm]
TILT_SINK = 6.0            # 예상보다 이만큼 아래까지 내려가 봄 [mm]
TILT_RELEASE_DZ = 1.0      # 닿은 뒤 이만큼 들고 벌림 (모서리로 자갈을 누르지 않게) [mm]
# 모서리 닿기 (12-17 사용자 "바닥에 닿는힘이 좀 쎈거같은데"): 전 15 mm/s·500 N/m·3 N (= 평소 놓기 값)
TILT_CONTACT = 3.0         # [N] (2 로 낮췄더니 12:29 1줄 3번이 8 mm 위에서 닿았다고 오판)
TILT_BACK_Y = 2.0          # 쥔 채 +Y 로 붙인 뒤 그 높이에서 떼는 거리 [mm] (0.5 -> 1 "좀 밀고 1mm때고 놔" -> 2 "1mm안때는데? 2mm로 바꿔야하나?" 12-17)
TILT_FLAT_VEL = 8.0        # 기울이기 전 평평하게 자갈 높이를 재는 하강 [mm/s] (평소 15 에서 닿은 순간 4~23 N)
TILT_DOWN_VEL = 6.0        # [mm/s]
TILT_DOWN_STIFF_Z = 500.0  # [N/m]
# 벽 느끼기 (12-17 사용자 "부딪혀서 순응제어 넣고 그만큼 뒤로가게할까?" -> "벽에 닿아야지 순응제어를 하지 닿지도않았잖아")
#   12:15 실기: X 385.9 까지 갔는데 안 닿음 -> 사용자 "벽에 닿을정도로가지도않았어 이동거리만 늘리면돼": 놓는 각도 그대로, 거리만 늘림
TILT_X_OFF = -9.8          # 벽에 닿는 X 가 계산과 다른 양 [mm]. 12-17 12:2x 실기 2칸: -9.16, -10.36
TILT_SENSE_DZ = 1.0        # 벽 쪽으로 갈 때 뒤쪽 모서리가 자갈 위로 뜨는 높이 [mm]
TILT_SENSE_START = 8.0     # 계산한 벽보다 이만큼 앞에서 내려가 벽 쪽으로 감 [mm]
TILT_SENSE_OVER = 2.0      # 예상 벽보다 이만큼만 더 감 [mm] (전 7. 12-17 사용자 "너무 많이 밀어서 벽에 닿아서 그리퍼까지 다는 현상")
TILT_BED_DY = 80.0         # 앞 칸에서 잰 자갈 높이를 쓰는 Y 범위 = 같은 인도 [mm]
TILT_SQUEEZE_DZ = 26.0     # 높게 걸렸던 칸은 이만큼 위에서부터 힘을 보며 내려감 (옆 블록 높이 15 보다 위) [mm]
TILT_BLIND_X = 3.0         # 벽을 못 느꼈을 때 좌표보다 이만큼 벽에서 더 떨어뜨려 놓음 [mm]
TILT_WALL_FORCE = 3.0      # [N] (전 5. 덜 누르게. 일찍 잘못 느껴도 조금 덜 간 자리에 놓일 뿐임)
TILT_WALL_STIFF = 3000     # [N/m]
TILT_REBASE_S = 1.0        # 출발하고 이 시간(약 2.5 mm)은 판정 안 함 [s] (12:28 1줄 2번: 0.4 mm 만에 반대 방향 -5.3 N 으로 '벽' 오판)
TILT_VEL, TILT_ACC = 20, 20      # 기울이기·되돌리기 속도

# ---------- 1~3줄: 뒤쪽 끝 윗면을 누른 채 -X 로 끌기 (12-17, 기본 꺼짐: 땅이 많이 파여서 안 씀. 켜기: launch press_drag:=true) ----------
# 왜: 사용자 "블록 끝부분을 누르고 밀까 ... 블록이 끼는문제잖아", "그냥 눌러서 해봐". 뒤를 누르면 앞이 살짝 들려 돌을 덜 파고듦.
# 손끝과 블록 사이 마찰로만 끌므로 미끄러질 수 있음 -> 이어서 하는 뒤에서 밀기(push_one)가 남은 거리를 밂
DRAG_DX = 32.0             # 누르는 자리 = 블록 가운데 + 이 값 [mm] (블록 반 37.5 -> 뒤쪽 끝에서 5.5 mm 안).
                           #   12-17 사용자 "지금보다 더 끝을 눌러야할듯", 전 24 (손끝 반폭을 12.5 로 잘못 봄, 실제 손끝은 한 짝 1 mm)
DRAG_FORCE = 25.0          # (12-17 사용자 "누르는 힘을 더 늘리고 밀어봐", 전 15. 실제는 약 2.5 N 더 나옴) 누르는 힘 [N] = DRAG_STIFF_Z x 윗면보다 더 내린 목표 거리
DRAG_STIFF_Z = 1500.0      # [N/m]
DRAG_TOUCH = 5.0           # 윗면에 닿음 [N]
DRAG_VEL = 5.0             # [mm/s]
DRAG_OVER = 1.0            # 붙을 자리보다 이만큼 더 [mm]
DRAG_MIN, DRAG_MAX = 3.0, 40.0   # 이보다 가까우면 안 끎 / 최대 거리 [mm]
DRAG_ABORT = 35.0          # 힘 변화가 이를 넘으면 멈춤 [N] (HMI 힘 정지 40 보다 낮게)
DRAG_FREE_MM = 60.0        # 끈 뒤에는 뒤에서 밀 때 블록까지 빈 거리가 길어짐 (PUSH_FREE_MM 45 대신)
BLOCK_LEN_X = 75.0

# ---------- 1줄 1번 시험: 위쪽만 얕게 잡고 벽 앞에서 떨어뜨리기 (12-17, 기본 꺼짐. 켜기: launch drop_test:=true) ----------
# 12-17 11:4x 실기: 6.4 mm 띄우면 벽 7.7 mm 앞, 9.4 mm 띄우면 4.6 mm 앞에서 걸림 -> 벽에 붙이려면 약 14 mm 떨어뜨려야 해서 안 씀
# 왜: 벽에서 약 23 mm 떨어져 놓고 -X 로 끌면 블록 바닥에 자갈이 같이 굴러감 (사용자) -> 띄운 채 벽 앞까지 가서 놓아 끄는 거리를 약 3 mm 로.
# 손가락이 블록의 X 양 끝을 잡으므로 앞쪽 손가락은 벽 윗면보다 위에 있어야 벽에 붙일 수 있음 -> 얕게 잡고, 조금 띄움
DROP_GRIP_UP = 7.0         # 평소(GRIP_DEPTH)보다 이만큼 위를 잡음 [mm] (손끝이 윗면 아래 약 12 -> 5 mm, 계산값)
DROP_LIFT = 6.0            # 자갈에 닿은 높이에서 이만큼 띄워서 Y 밀기·벽 앞 이동·벌리기 [mm] (= 떨어지는 높이)
DROP_LIFT_MORE = 3.0       # 벽 앞으로 가다 걸리면 이만큼 더 들고 한 번 더 [mm] (12-17 11:34 첫 시험: X 399.5 에서 딱딱하게 걸림)
DROP_GAP_X = 0.5           # 벽에서 블록 앞면까지 남기는 거리 [mm]. 손가락이 1 mm (사용자) 라 그보다 가까이 가야
                           #   손가락이 벽보다 낮을 때 걸려서 알 수 있음 (3 이면 안 걸리고, 벌릴 때 벽을 밂)
DROP_NEAR_X = 2.5          # 더 든 뒤에 벽에서 이 안쪽에서 걸리면 블록이 벽에 닿은 것 -> 0.5 mm 물러나 떨어뜨림 [mm]
DROP_FLUSH_Z = -11.55 - GRIP_DEPTH + DROP_GRIP_UP     # 블록 윗면 = 벽 윗면일 때 쥔 손 Z. 자갈이 낮으면 여기서부터 띄움
WALL_X_NEAR = 354.6        # 로봇 쪽 벽 안쪽 면 X (스크래퍼 실측)
BLOCK_HALF_X = 37.5
DROP_HIT_FORCE = 5.0       # 벽 앞으로 가는 중 이만큼 걸리면 손가락·블록이 벽에 닿은 것 -> 안 떨어뜨리고 평소 자리에 놓음 [N]
DROP_HIT_STIFFNESS = 1000
DROP_BACK_Y = 0.5          # Y 로 붙인 뒤 이만큼 떼고 X 로 감 (옆 벽 마찰을 걸림으로 착각하지 않게) [mm]
BACKOFF = 3.0
PUSH_TIMEOUT = 20.0

# ---------- 툴 / TCP ----------
TOOL_NAME = "Tool Weight"
TCP_NAME = "GripperDA_v1"

# ---------- 그리퍼 디지털 출력 ----------
DO_GRIP = 1     # 오므리기(잡기)
DO_OPEN = 3     # 벌리기
GRIP_WAIT = 1.0         # 오므리기/벌리기 후 기다리는 시간 [s]
PICK_OPEN_WAIT = 2.5    # 잡기 직전 벌리기: 측정 때문에 완전히 다문 상태에서 끝까지 벌어질 때까지 [s]


def tilt_ori(ori, deg):
    """두산 자세 (RX, RY, RZ = ZYZ) 를 BASE Y 축으로 deg 만큼 돌린 자세. +면 그리퍼 위쪽이 +X 로 눕고 -X 쪽 손가락이 올라감."""
    a, b, c = (math.radians(v) for v in ori)
    t = math.radians(deg)
    # R = Rz(a) Ry(b) Rz(c) 의 셋째 열(도구 z)과 셋째 행만 있으면 ZYZ 를 다시 구할 수 있음
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    col3 = (ca * sb, sa * sb, cb)
    row1 = (ca * cb * cc - sa * sc, -ca * cb * sc - sa * cc, ca * sb)
    row3 = (-sb * cc, sb * sc, cb)
    ct, st = math.cos(t), math.sin(t)
    zx, zy, zz = ct * col3[0] + st * col3[2], col3[1], -st * col3[0] + ct * col3[2]
    n31, n32 = -st * row1[0] + ct * row3[0], -st * row1[1] + ct * row3[1]
    return (math.degrees(math.atan2(zy, zx)), math.degrees(math.acos(max(-1.0, min(1.0, zz)))),
            ori[2] + (math.degrees(math.atan2(n32, -n31)) - ori[2] + 180.0) % 360.0 - 180.0)      # 원래 RZ 와 가까운 쪽 값


def wrap_deg(a):
    """각도를 (-180, 180] 으로."""
    while a > 180.0:
        a -= 360.0
    while a <= -180.0:
        a += 360.0
    return a


def main(args=None):
    # 12-14: 작업 노드가 시작 2~3 s 만에 스레드 안에서 죽음 (exit -6 / -11, 커널 로그: libc 안 NULL 참조).
    #        로그 파일이 비어서 어디서 죽는지 모름 -> 죽을 때 모든 스레드의 파이썬 위치를 파일에 남김
    import faulthandler
    import os
    crash_log = os.path.expanduser("~/.ros/log/block_place_stock_crash.log")
    _crash_f = open(crash_log, "a")
    _crash_f.write(f"\n===== 시작 {time.strftime('%Y-%m-%d %H:%M:%S')} pid {os.getpid()} =====\n")
    _crash_f.flush()
    faulthandler.enable(file=_crash_f, all_threads=True)

    rclpy.init(args=args)
    node = rclpy.create_node("block_place_stock", namespace=ROBOT_ID)
    DR_init.__dsr__node = node

    try:
        from DSR_ROBOT2 import (
            movel, amovel, movej, wait, check_motion, change_operation_speed,
            get_current_posx, get_tool_force,
            set_digital_output,
            set_robot_mode, set_tool, set_tcp, get_tcp,
            ROBOT_MODE_MANUAL, ROBOT_MODE_AUTONOMOUS,
            set_ref_coord, task_compliance_ctrl, release_compliance_ctrl,
            DR_BASE, DR_TOOL, DR_MV_MOD_ABS, DR_QSTOP, DR_SSTOP,
            ON, OFF,
        )
        from DR_common2 import posx
        from dsr_msgs2.srv import MoveStop
    except ImportError as e:
        node.get_logger().error(f"DSR_ROBOT2 import 실패: {e}")
        rclpy.shutdown()
        return

    log = node.get_logger()

    # 잡는 깊이는 실행할 때 바꿀 수 있게 (빌드 없이 조정): ros2 run rokey block_place_stock --ros-args -p grip_depth:=30.0
    grip_depth = float(node.declare_parameter("grip_depth", GRIP_DEPTH).value)
    log.info(f"잡는 깊이 grip_depth = {grip_depth:.2f} mm (윗면 - 이 값에서 잡음)")

    # 설치 구역 기본값 (HMI [계획 적용]으로 바꿀 수 있음)
    area0 = str(node.declare_parameter("area", "upper").value)
    if area0 not in AREA_KO:
        raise ValueError(f"area={area0} 없음. 가능한 값: upper, lower, both")
    log.info(f"설치 구역 기본값: {AREA_KO[area0]}")

    # HMI 연동 (hmi_link.py)
    use_hmi = bool(node.declare_parameter("hmi", True).value)
    wait_hmi = bool(node.declare_parameter("wait_hmi", False).value)
    use_flat = bool(node.declare_parameter("flat", True).value)        # false: ② 평탄화 건너뜀
    drop_test = bool(node.declare_parameter("drop_test", False).value)  # 1줄 1번만 얕게 잡아 벽 앞에 떨어뜨리기 (12-17 시험)
    tilt_test = bool(node.declare_parameter("tilt_test", True).value)  # 1~3줄을 벽 쪽 앞을 들어 기울여 놓기 (12-17)
    press_drag = bool(node.declare_parameter("press_drag", False).value)  # 1~3줄 뒤쪽 끝을 누른 채 끌기 (12-17)
    tamp_only = bool(node.declare_parameter("tamp_only", False).value)  # true: [시작]을 누르면 다지기만 (launch tamp_only:=true)
    row4_only = bool(node.declare_parameter("row4_only", False).value)  # true: 1~3줄은 이미 놓인 것으로 보고 4줄만 (launch row4_only:=true)
    use_inspect = bool(node.declare_parameter("inspect", True).value)  # false: ④ 단차 검사 건너뜀
    n_jobs = NUM_ROWS * len(ROW1) + (len(ROW4) if DO_ROW4 else 0)
    if use_hmi:
        link = HmiLink(ROBOT_ID, n_cells=n_jobs, rows=NUM_ROWS + (1 if DO_ROW4 else 0), cols=len(ROW1),
                       stock_rows=2, stock_cols=2, max_stack=MAX_STACK,
                       calib={"floor_z": PLACE_Z, "block_t": BLOCK_H}, wait_start=wait_hmi, logger=log,
                       area=area0)
    else:
        link = NullLink()

    # 12-14: DSR_ROBOT2 는 서비스를 찾기 전에 바로 요청을 보냄 -> 디스커버리 서버를 쓰면 찾는 데 약 0.8 s 걸려서
    #        첫 요청(set_robot_mode)이 사라지고 응답을 영원히 기다림 ([시작]을 눌러도 안 움직임).
    #        두산 서비스를 다 찾을 때까지 먼저 기다린다
    t_wait, dsr_clients = time.monotonic(), list(node.clients)
    missing = [c.srv_name for c in dsr_clients if not c.wait_for_service(
        timeout_sec=max(0.1, 20.0 - (time.monotonic() - t_wait)))]
    if missing:
        log.warn(f"두산 서비스 {len(missing)}개를 20 s 안에 못 찾음 (bringup 확인): {missing[:5]}")
    else:
        log.info(f"두산 서비스 {len(dsr_clients)}개 찾음 ({time.monotonic() - t_wait:.1f} s)")

    # 12-15: 서비스를 찾아도 첫 요청이 사라져 멈추는 일이 또 있었다 (브링업 켠 지 12 s 만에 launch. 컨트롤러는
    #        ros2 service call 로 물으면 바로 답함). DSR_ROBOT2 는 시간 제한 없이 기다려서 한 번 사라지면 영원히 멈추고,
    #        HMI [홈]·그리퍼도 안 됨. 그래서 두산 함수를 부르기 전에 우리 클라이언트로 get_robot_mode 를
    #        3 s 제한으로 물어서, 답이 올 때까지 다시 묻는다 (최대 60 s). 답이 오면 요청·응답 길이 열린 것
    from dsr_msgs2.srv import GetRobotMode
    ping_cli = node.create_client(GetRobotMode, "dsr_controller2/system/get_robot_mode")
    t_ping, n_ping = time.monotonic(), 0
    while True:
        n_ping += 1
        fut = ping_cli.call_async(GetRobotMode.Request())
        rclpy.spin_until_future_complete(node, fut, timeout_sec=3.0)
        if fut.done() and fut.result() is not None:
            log.info(f"컨트롤러 응답 확인 ({n_ping}번째, {time.monotonic() - t_ping:.1f} s, 모드 {fut.result().robot_mode})")
            break
        fut.cancel()
        if time.monotonic() - t_ping > 60.0:
            log.error("컨트롤러가 60 s 동안 답하지 않음 -> 브링업 확인 후 launch 를 다시 띄우세요")
            node.destroy_node()
            rclpy.shutdown()
            return
        log.warn(f"컨트롤러 응답 없음 ({n_ping}번째) -> 다시 물어봄")

    # 브링업이 모드를 자동으로 바꾸므로: 수동 -> 툴/TCP 설정 -> 자동
    set_robot_mode(ROBOT_MODE_MANUAL)
    set_tool(TOOL_NAME)
    set_tcp(TCP_NAME)
    set_robot_mode(ROBOT_MODE_AUTONOMOUS)
    wait(0.5)
    log.info("Robot mode -> AUTONOMOUS")

    def ensure_tcp(why):
        """공정 시작 전 TCP 확인 (12-15). 평탄화 정밀 모드는 F1_V5_TCP 로 바꿨다가 끝나면 되돌리는데,
        평탄화 노드가 강제로 꺼지면 되돌리지 못한 채 남는다. 이 노드는 켤 때 한 번만 TCP 를 정하므로 공정마다 다시 본다.
        컨트롤러는 TCP 선택을 수동 모드에서만 받으므로 켤 때와 같은 순서(수동 -> 설정 -> 자동)로. 그래도 다르면 멈춘다.
        자동으로 돌린 직후의 이동은 무시될 수 있어 1 s 기다린다 (feat scraper_pick mode_settle)."""
        cur = get_tcp()
        if cur == TCP_NAME:
            return
        log.warn(f"[{why}] TCP 가 '{cur}' 임 -> '{TCP_NAME}' 로 되돌림 (평탄화가 되돌리지 못했을 수 있음)")
        set_robot_mode(ROBOT_MODE_MANUAL)
        set_tcp(TCP_NAME)
        set_robot_mode(ROBOT_MODE_AUTONOMOUS)
        wait(1.0)
        if get_tcp() != TCP_NAME:
            raise StopJob(f"TCP 를 '{TCP_NAME}' 로 되돌리지 못함 (지금 '{get_tcp()}') - 펜던트에서 확인")

    link.on_speed = lambda v: change_operation_speed(int(v))     # HMI 속도 % (다음 동작부터, 컨트롤러 전체)

    # 놓는 자세 (그리퍼 방향). 잡는 자세는 RZ + PICK_DRZ
    # 12-14: 예전엔 '노드가 뜰 때의 현재 자세 = 놓는 자세'로 읽었음. HMI [홈]·관절 조작이 생긴 뒤 홈 자세(RY 138°)에서
    #        띄웠더니 그리퍼가 42° 기운 채로 적재대를 재러 다님 (처음 보는 동작, 측정도 전부 실패).
    #        -> 실기에서 쓰던 자세로 고정 (RY 180 = 그리퍼 수직 아래, RZ - RX = 0.5° 방향)
    current_pos, _ = get_current_posx(ref=DR_BASE)
    RX, RY, RZ = PLACE_ORI
    RZ_PICK = wrap_deg(RZ + PICK_DRZ)
    log.info(f"현재 위치: {[round(v, 2) for v in current_pos]} / 놓는 자세 고정 {PLACE_ORI} / 잡는 자세 RZ={RZ_PICK:.2f}")
    tilt = 180.0 - abs(current_pos[4])
    if abs(tilt) > 3.0:
        log.warn(f"지금 그리퍼가 수직에서 {abs(tilt):.0f}° 기울어 있음 (RY {current_pos[4]:.1f}) "
                 f"-> 첫 이동에서 수직으로 돌리며 올라감. 주변을 확인할 것")

    # ===================================== 3. 그리퍼 =====================================
    def grip(wait_s=GRIP_WAIT):
        log.info("오므리기 (DO1)")
        set_digital_output(DO_OPEN, OFF)
        set_digital_output(DO_GRIP, ON)
        link.gripper(True)
        wait(wait_s)

    def release(wait_s=GRIP_WAIT):
        log.info(f"벌리기 (DO3), {wait_s:.1f}s 대기")
        set_digital_output(DO_GRIP, OFF)
        set_digital_output(DO_OPEN, ON)
        link.gripper(False)
        wait(wait_s)

    # ===================================== 4. 이동 =====================================
    def move(x, y, z, vel=None, acc=None, rz=None, ori=None):
        """ori: 기울인 자세 (RX, RY, RZ). 안 주면 평소처럼 수직 (RX, RY, rz)."""
        rx, ry, rz = ori or (RX, RY, RZ if rz is None else rz)
        link.checkpoint()                                       # HMI 일시정지면 여기서 기다림, 정지면 StopJob
        if vel is None:                                         # 나르기: 먼 쪽(FAR_X)이면 가속도 낮게
            far = max(x, get_current_posx(ref=DR_BASE)[0][0]) > FAR_X
            vel, acc = (FAR_VEL, FAR_ACC) if far else (VEL, ACC)
        log.info(f"이동 -> ({x:.2f}, {y:.2f}, {z:.2f}, RZ {rz:.1f})" + (f" 기울임 {180 - ry:.1f}°" if ori else ""))
        movel(posx(x, y, z, rx, ry, rz), vel=vel, acc=acc,
              ref=DR_BASE, mod=DR_MV_MOD_ABS)

    def go_travel(x, y, rz=None):
        """지금 자리에서 TRAVEL_Z로 수직 상승 -> 그 높이로 (x, y) 위까지 이동 (자세도 여기서 바꿈)."""
        pos, _ = get_current_posx(ref=DR_BASE)
        if 180.0 - abs(pos[4]) > 2.0:                           # 기울인 채 멈췄던 경우: 자세 그대로 수직으로 먼저 (벽·블록 옆에서 안 돌게)
            move(pos[0], pos[1], max(pos[2], TRAVEL_Z), DOWN_VEL, DOWN_ACC, ori=(pos[3], pos[4], pos[5]))
        elif pos[2] < TRAVEL_Z - 1.0:
            move(pos[0], pos[1], TRAVEL_Z, rz=pos[5])
        move(x, y, TRAVEL_Z, rz=rz)

    def move_down(x, y, z, rz=None):
        """목표 Z + COMPLY_DZ 까지 위치제어 -> 마지막 구간 순응제어 -> 접촉 없으면 위치제어로 보정."""
        rz = RZ if rz is None else rz
        move(x, y, z + COMPLY_DZ, DOWN_VEL, DOWN_ACC, rz=rz)

        log.info(f"순응 하강 -> ({x:.2f}, {y:.2f}, {z:.2f})")
        set_ref_coord(DR_BASE)
        task_compliance_ctrl(stx=DOWN_STX)
        try:
            movel(posx(x, y, z, RX, RY, rz), vel=DOWN_VEL, acc=DOWN_ACC,
                  ref=DR_BASE, mod=DR_MV_MOD_ABS)
            wait(0.3)
            pos, _ = get_current_posx(ref=DR_BASE)
            force = get_tool_force(DR_BASE)
        finally:
            release_compliance_ctrl()

        fz = force[2] if force != -1 else 0.0
        err = pos[2] - z
        log.info(f"하강 결과: 목표 Z={z:.2f}, 실제 Z={pos[2]:.2f} (차이 {err:+.2f}), Fz={fz:.2f} N")

        if abs(fz) >= DOWN_CONTACT_FZ:
            log.info("접촉 감지 -> 이 높이에서 정지")
        elif abs(err) > Z_TOL:
            log.info("접촉 없음 -> 위치제어로 목표 Z까지 보정")
            move(x, y, z, DOWN_VEL, DOWN_ACC, rz=rz)

    # ===================================== 5. 정지 서비스 =====================================
    # 컨트롤러 서비스 이름 = <namespace>/dsr_controller2/motion/move_stop (dsr_controller2.cpp svc_prefix_)
    stop_cli = node.create_client(MoveStop, "dsr_controller2/motion/move_stop")
    if not stop_cli.wait_for_service(timeout_sec=10.0):
        log.error("motion/move_stop 서비스를 찾지 못함 -> 접촉 정지가 안 되므로 종료")
        node.destroy_node()
        rclpy.shutdown()
        return

    def move_stop(mode=DR_QSTOP):
        req = MoveStop.Request()
        req.stop_mode = mode
        future = stop_cli.call_async(req)
        rclpy.spin_until_future_complete(node, future, timeout_sec=2.0)
        if not future.done():
            log.error("move_stop 응답 없음 (정지 안 됐을 수 있음)")

    # ===================================== 6. 적재대 윗면 측정 + 잡기 =====================================
    def tool_fz():
        f = get_tool_force(DR_TOOL)
        return f[2] if isinstance(f, list) else None

    def descend_contact(x, y, start_z, min_z, rz, vel, stiff_z, force_th, timeout, what, on_contact=None, on_base=None,
                        edge_z=None, ori=None):
        """
        (x, y, start_z)에 있는 상태에서 순응 상태로 min_z 까지 천천히 내려가다 반력이 force_th 늘면 멈춘다.
        반환: (닿은 Z 또는 None, 안 닿은 이유 또는 None). 멈춘 자리에 그대로 있음 (순응은 풀고 나옴).
        edge_z (놓기, 12-16): 이 Z 보다 위에 있는 동안은 PLACE_EDGE_FZ / PLACE_EDGE_FXY 만 넘어도 닿음 (경계석). 옆 힘 최대값도 로그에 남김

        12-14 오판 수정: 기준 힘(f0)을 순응을 켜기 '전'에 재서, 켜는 순간 튀는 힘이 그대로 '닿음'이 됐음
          (적재대 4번 기둥: 시작 0.16 mm 만에 2.11 N -> 5개로 셈 / 1줄 2번 놓기: 0.2 mm 만에 4.39 N
           -> 12 mm 떠서 놓고 X 밀기도 그만큼 덜 내려감)
          -> 순응을 켜고 CONTACT_SETTLE 기다린 뒤 f0 를 잼, 기준 넘는 값이 CONTACT_HITS 번 연속일 때만 닿음
        """
        set_ref_coord(DR_BASE)
        task_compliance_ctrl(stx=[3000, 3000, stiff_z, 200, 200, 200])
        z, why = None, None
        try:
            wait(CONTACT_SETTLE)                                # 순응 켤 때 튀는 힘이 가라앉도록
            f0 = [v for v in (tool_fz() for _ in range(5)) if v is not None]
            if not f0:
                return None, "툴 힘 값을 읽지 못함"
            f0 = sum(f0) / len(f0)
            amovel(posx(x, y, min_z, *(ori or (RX, RY, rz))), vel=vel, acc=vel * 4, ref=DR_BASE, mod=DR_MV_MOD_ABS)
            t0, hits, df, moving = time.monotonic(), 0, 0.0, []
            side0, side, peak, in_edge = [], None, (0.0, 0.0, 0.0, 0.0), edge_z is not None     # 옆 힘 기준 / (크기, dFx, dFy, Z)
            while True:
                f = tool_fz()
                dt = time.monotonic() - t0
                if f is not None and dt < CONTACT_BLIND:
                    # 12-14: 가속하는 동안(약 0.25 s) 힘 추정이 멈춰 있을 때보다 2 N 쯤 밀려서 1.8 mm 에서 '닿음' 오판
                    #        (적재대 1·2번 기둥, 두 번 다). 가속이 끝나고 일정 속도일 때의 값을 기준으로 다시 잡음.
                    #        이 동안은 판정 안 함 (시작 높이가 윗면보다 15 mm 이상 위라서 여기서 닿을 일 없음)
                    if dt >= CONTACT_BLIND - 0.15:
                        moving.append(f)
                        if edge_z is not None:
                            side0.append(base_ft())
                    link.force(abs(f - f0), force_th)
                    time.sleep(0.02)
                    continue
                if moving:
                    f0, moving = sum(moving) / len(moving), []      # 움직이는 중 기준 (한 번만)
                    if on_base:                                 # 잡기 걸림 방향 계산의 기준 힘도 일정 속도일 때
                        on_base()
                    side0 = [v for v in side0 if v]
                    if side0:
                        side = [sum(v[i] for v in side0) / len(side0) for i in (0, 1)]
                th, dxy = force_th, 0.0
                if edge_z is not None:
                    z_now = get_current_posx(ref=DR_BASE)[0][2]
                    in_edge = z_now > edge_z
                    ft = base_ft() if side else None
                    if ft:
                        dx, dy = ft[0] - side[0], ft[1] - side[1]
                        dxy = (dx * dx + dy * dy) ** 0.5
                        if in_edge and dxy > peak[0]:
                            peak = (dxy, dx, dy, z_now)
                    if in_edge:
                        th = min(force_th, PLACE_EDGE_FZ)
                if f is not None:
                    df = abs(f - f0)
                    link.force(df, th)
                    hits = hits + 1 if df >= th or (in_edge and dxy >= PLACE_EDGE_FXY) else 0
                if hits >= CONTACT_HITS:
                    if on_contact:                              # 닿은 그 순간의 힘 (잡기 걸림 방향). 12-14: 멈추고 0.3 s 뒤에
                        on_contact()                            # 읽었더니 순응이라 힘이 풀려서 Fz 0.14 N 뿐 -> 멈추기 전에 읽음
                    move_stop(DR_SSTOP)
                    wait(0.3)                                   # 멈춘 뒤 안정화
                    z = get_current_posx(ref=DR_BASE)[0][2]
                    log.info(f"  {what} 닿음: 반력 {df:.2f} N ({CONTACT_HITS}번 연속), Z {z:.2f} "
                             f"(시작에서 {start_z - z:.2f} mm 내려감)"
                             + (f", 경계석 높이에서 닿음 (옆 힘 {dxy:.2f} N)" if in_edge else ""))
                    break
                if time.monotonic() - t0 > 0.5 and check_motion() == 0:
                    why = f"Z {min_z:.1f} 까지 내려가도 닿지 않음"
                    break
                if time.monotonic() - t0 >= timeout:
                    move_stop(DR_SSTOP)
                    why = f"{timeout:.0f}s 안에 닿지 않음"
                    break
                time.sleep(0.02)
        finally:
            wait(0.2)
            release_compliance_ctrl()
            set_ref_coord(DR_BASE)
        if edge_z is not None:                                  # 민감도(PLACE_EDGE_FXY) 조정용
            log.info(f"  {what}: 경계석 높이 구간 옆 힘 최대 {peak[0]:.2f} N (Fx {peak[1]:+.2f}, Fy {peak[2]:+.2f}, Z {peak[3]:.2f})")
        return z, why

    def descend_checked(x, y, start_z, min_z, rz, vel, stiff_z, force_th, timeout, what, edge_z=None, ori=None):
        """descend_contact + 시작하자마자(CONTACT_MIN_TRAVEL 안) 닿았다고 나오면 시작 높이로 돌아가서 한 번 더.
        반환: (닿은 Z 또는 None, 이유 또는 None, 두 번 다 바로 닿았는지)."""
        for attempt in (1, 2):
            if attempt == 2:
                log.warn(f"  {what}: 시작하자마자 닿았다고 나옴 (오판 의심) -> 시작 높이로 올라가서 다시")
                move(x, y, start_z, DOWN_VEL, DOWN_ACC, rz=rz, ori=ori)
            wait(0.3)
            z, why = descend_contact(x, y, start_z, min_z, rz, vel, stiff_z, force_th, timeout, what, edge_z=edge_z, ori=ori)
            if z is None or start_z - z >= CONTACT_MIN_TRAVEL:
                return z, why, False
        log.warn(f"  {what}: 두 번 다 시작하자마자 닿음 (Z {z:.2f})")
        return z, why, True

    def probe_top(x, y, expect_n):
        """
        다문 그리퍼로 (x, y)를 순응 상태로 천천히 눌러 맨 위 윗면 Z를 잰다 (chan stock_probe.tap 과 같은 방식).
        예상 개수(expect_n)의 윗면 + PROBE_CLEAR_DZ 에서 측정 하강 시작.
        반환: (윗면 Z 또는 None, 실패 이유 또는 None). 끝나면 측정 시작 높이로 올라와 있음.
        """
        # 예상보다 한 층 더 높아도 위치제어로 박지 않게 한 층(BLOCK_H) 여유를 더함
        start_z = SLOT_BASE_Z + (min(expect_n, MAX_STACK) + 1) * BLOCK_H + PROBE_CLEAR_DZ
        move(x, y, start_z, AIR_VEL, AIR_ACC, rz=RZ_PICK)
        try:
            top, why, instant = descend_checked(x, y, start_z, PROBE_MIN_Z, RZ_PICK, PROBE_VEL, PROBE_STIFF_Z,
                                                PROBE_CONTACT_FORCE, PROBE_TIMEOUT, "윗면")
            if instant:     # 시작 높이는 최대로 쌓인 윗면보다 한 층 + 15 mm 위라서 바로 닿을 수 없음
                top, why = None, "두 번 다 시작하자마자 닿음 (오판)"
        finally:
            move(x, y, start_z, AIR_VEL, AIR_ACC, rz=RZ_PICK)
        return top, why

    def place_down(x, y, z_nom, edge=True, vel=PLACE_VEL):
        """
        블록을 든 채로 (x, y)에서 순응 상태로 천천히 내려가다 반력이 PLACE_CONTACT_FORCE 늘면 멈춘다 (probe_top과 같은 방식).
        z_nom(티칭한 놓는 높이) + PLACE_CLEAR_DZ 에서 시작, z_nom - PLACE_MAX_SINK 까지.
        edge: 경계석 높이 구간에서 민감하게 판정 (PLACE_EDGE_*).
        반환: 멈춘 Z (닿은 높이, 안 닿았으면 하한 Z). 멈춘 자리에 그대로 있음 (아직 놓지 않음).
        이 Z 가 X·Y 밀기 높이의 기준 (push_z = 닿은 Z + LIFT_DZ - PUSH_DOWN_DZ).
        """
        start_z = z_nom + PLACE_CLEAR_DZ
        min_z = z_nom - PLACE_MAX_SINK
        move(x, y, start_z, DOWN_VEL, DOWN_ACC)
        log.info(f"놓기 누름 하강 -> Z {start_z:.2f} 에서 최대 {min_z:.2f} 까지 (기준 Z {z_nom:.2f})")
        landed, why, instant = descend_checked(x, y, start_z, min_z, RZ, vel, PLACE_STIFF_Z,
                                               PLACE_CONTACT_FORCE, PLACE_TIMEOUT, "바닥",
                                               edge_z=z_nom + PLACE_EDGE_DZ if edge else None)
        if landed is None and why == "툴 힘 값을 읽지 못함":
            log.warn("놓기: 툴 힘 값을 읽지 못함 -> 기존 방식(move_down)으로 놓음")
            move_down(x, y, z_nom)
            return get_current_posx(ref=DR_BASE)[0][2]
        if landed is None:
            log.warn(f"  놓기: {why} -> 여기서 놓음")
            landed = get_current_posx(ref=DR_BASE)[0][2]
        elif instant:
            log.warn(f"  놓기: 자갈이 시작 높이까지 높거나 힘 오판 -> 닿은 Z {landed:.2f} 로 진행 (밀기도 이 높이 기준)")
        log.info(f"  놓는 Z {landed:.2f} (기준 대비 {landed - z_nom:+.2f})")
        return landed

    prog = {"holding": False, "grip_up": 0.0, "tilt_offs": [], "bed": None}            # 이어서 하기용 진행 상황 (9. 작업에서 채움)

    slot_state = {"next": 0,
                  "count": [0] * len(SLOTS),                # 칸마다 남은 개수 (시작 측정으로 채움)
                  "top": [None] * len(SLOTS),               # 칸마다 지금 맨 위 윗면 Z (다문 그리퍼 기준)
                  "why": [None] * len(SLOTS)}               # 칸을 뺀 이유

    def count_stock(expects):
        """4칸을 차례로 눌러서 칸마다 개수와 맨 위 윗면 Z를 잰다 (처음 시작 + 이어서 하기 때마다).
        expects: 칸마다 예상 개수 -> 측정 시작 높이. 이어서 할 때는 누가 채웠을 수 있으니 MAX_STACK 으로."""
        for i, (x, y) in enumerate(SLOTS):
            expect = expects[i]
            slot_state["count"][i], slot_state["top"][i], slot_state["why"][i] = 0, None, None
            log.info(f"--- 적재대 {i + 1}번 칸 ({x:.2f}, {y:.2f}) 윗면 측정, 예상 {expect}개 ---")
            link.stock(current=i, measuring=True)
            link.action(f"적재대 {i + 1}번 기둥 높이 측정")
            go_travel(x, y, rz=RZ_PICK)                         # 기둥 위로 이동 + 90도 회전
            grip()                                              # 다문 채로 누름 측정
            top, why = probe_top(x, y, expect)
            if top is not None and (top - SLOT_BASE_Z) / BLOCK_H > MAX_STACK + 0.4:
                log.warn(f"{i + 1}번 칸: {(top - SLOT_BASE_Z) / BLOCK_H:.1f}층으로 나옴 (최대 {MAX_STACK}) -> 다시 잼")
                top, why = probe_top(x, y, MAX_STACK)
                if top is not None and (top - SLOT_BASE_Z) / BLOCK_H > MAX_STACK + 0.4:
                    top, why = None, f"두 번 다 {MAX_STACK}개보다 많게 나옴 (윗면 Z {top:.2f})"
            if top is None:
                log.warn(f"{i + 1}번 칸 측정 실패: {why} -> 이 칸은 쓰지 않음")
                slot_state["why"][i] = f"측정 실패 ({why})"
                link.stock(i, count=None, failed=True)
                continue

            count_f = (top - SLOT_BASE_Z) / BLOCK_H
            count_n = max(round(count_f), 0)
            link.stock(i, count=count_n, height=top - SLOT_BASE_Z, failed=False)
            log.info(f"[재고] 적재대 {i + 1}번 칸: 눌러보니 {count_n}개 있습니다 "
                     f"({count_n}층, 윗면 Z {top:.2f}, 계산 {count_f:.2f}층, 예상 {expect}개)")
            if count_n == 0:
                slot_state["why"][i] = f"0개로 계산 (윗면 Z {top:.2f}, 바닥판 Z {SLOT_BASE_Z:.2f})"
                continue
            if abs(count_f - expect) > 0.3:
                log.warn(f"{i + 1}번 칸: 잰 개수 {count_f:.1f}개가 예상 {expect}개와 다름 -> 잰 값으로 진행")
            slot_state["count"][i] = count_n
            slot_state["top"][i] = top

        go_travel(*get_current_posx(ref=DR_BASE)[0][:2], rz=RZ_PICK)
        log.info(f"[재고] 측정 끝: 칸마다 {slot_state['count']}개, 합계 {sum(slot_state['count'])}개")
        link.stock(current=-1, measuring=False)

    def base_ft():
        """BASE 기준 [Fx, Fy, Fz, Mx, My, Mz] (못 읽으면 None)."""
        f = get_tool_force(DR_BASE)
        return list(f) if isinstance(f, (list, tuple)) and len(f) >= 6 else None

    def pick_descend(i, x, y, top, grip_z):
        """벌린 그리퍼로 잡는 Z 까지 접촉 감지 하강. 걸리면 방향을 계산해 옮겨서 다시.
        반환: 실제로 내려간 (x, y). 끝까지 걸리면 HMI 에 물음 (retry: 처음 자리에서 다시 / skip: 이 칸 건너뜀 -> None)."""
        ox, oy = 0.0, 0.0                                       # 지금까지 옮긴 양
        attempt = 0
        while True:
            px, py = x + ox, y + oy
            start_z = top + PICK_CLEAR_DZ
            move(px, py, start_z, AIR_VEL, AIR_ACC, rz=RZ_PICK)
            wait(0.3)
            f0 = base_ft()
            hit = {}
            z, why = descend_contact(px, py, start_z, grip_z, RZ_PICK, PICK_VEL, PICK_STIFF_Z,
                                     PICK_CONTACT_FORCE, PICK_TIMEOUT, "잡기",
                                     on_contact=lambda: hit.update(ft=base_ft()),
                                     on_base=lambda: hit.update(base=base_ft()))
            f0 = hit.get("base") or f0                          # 내려가는 중(일정 속도) 기준이 있으면 그것
            if z is None:
                if why and "까지 내려가도" not in why:          # 시간 초과 등
                    log.warn(f"  잡기 하강: {why} -> 위치제어로 잡는 Z 까지")
                move(px, py, grip_z, DOWN_VEL, DOWN_ACC, rz=RZ_PICK)
                if ox or oy:
                    log.info(f"  잡기: ({ox:+.1f}, {oy:+.1f}) mm 옮겨서 성공")
                return px, py

            # 걸림: 잡는 Z 보다 위에서 닿음
            ft = hit.get("ft")
            msg = f"적재대 {i + 1}번 칸 잡기: 잡는 Z {grip_z:.2f} 보다 {z - grip_z:.1f} mm 위(Z {z:.2f})에서 걸림"
            dx = dy = 0.0
            if f0 and ft:
                d = [b - a for a, b in zip(f0, ft)]
                log.warn(f"{msg}. 힘 변화 BASE Fx {d[0]:+.2f} Fy {d[1]:+.2f} Fz {d[2]:+.2f} N, "
                         f"Mx {d[3]:+.3f} My {d[4]:+.3f} Mz {d[5]:+.3f} Nm "
                         f"(시작 위치 ({px:.2f}, {py:.2f}), 이미 옮긴 양 ({ox:+.1f}, {oy:+.1f}))")
                if abs(d[2]) >= PICK_MIN_DFZ:
                    # 닿은 점 r (그리퍼 중심 기준) [mm]. 모멘트 단위가 Nm 이면 x1000
                    rx, ry = -d[4] / d[2], d[3] / d[2]
                    if max(abs(rx), abs(ry)) < 1.0:             # Nm 로 온 경우
                        rx, ry = rx * 1000.0, ry * 1000.0
                    n = (rx * rx + ry * ry) ** 0.5
                    log.warn(f"  닿은 점 추정: 그리퍼 중심에서 X {rx:+.1f}, Y {ry:+.1f} mm (거리 {n:.1f})")
                    if n > 1e-6:
                        dx = PICK_SHIFT_SIGN * PICK_RETRY_SHIFT * rx / n
                        dy = PICK_SHIFT_SIGN * PICK_RETRY_SHIFT * ry / n
            else:
                log.warn(f"{msg}. 힘 값을 못 읽음")
            move(px, py, start_z, DOWN_VEL, DOWN_ACC, rz=RZ_PICK)   # 들어 올림 (누른 채로 두지 않음)

            attempt += 1
            if attempt <= PICK_RETRIES and (dx or dy):
                ox, oy = ox + dx, oy + dy
                log.warn(f"  -> ({dx:+.1f}, {dy:+.1f}) mm 옮겨서 다시 내려감 ({attempt}/{PICK_RETRIES})")
                link.action(f"적재대 {i + 1}번 칸: 걸림 -> {PICK_RETRY_SHIFT:.0f} mm 옮겨서 다시 ({attempt}/{PICK_RETRIES})")
                continue
            go_travel(px, py, rz=RZ_PICK)
            choice = link.ask("GRIP_FAIL", f"{msg}. 옮겨서 {attempt - 1}번 다시 해도 걸림. 블록 위치를 손으로 맞춘 뒤 "
                                           "[재시도] / 이 칸 [건너뛰기] / [정지]", ["retry", "skip", "stop"])
            if choice == "skip":
                return None
            if choice != "retry":                               # HMI 없음(NullLink) 등
                raise StopJob("잡기 걸림")
            ox, oy, attempt = 0.0, 0.0, 0                       # 재시도: 처음 자리에서

    def pick_block(grip_up=0.0):
        """
        grip_up: 평소보다 이만큼 위를 잡음 (1줄 1번 떨어뜨리기 시험).
        1 -> 2 -> 3 -> 4 순서로 블록이 남은 칸에서 잡는다 (다시 재지 않음).
        잡는 Z = 그 칸의 지금 윗면 - GRIP_DEPTH, 잡고 나면 그 칸 윗면을 BLOCK_H 만큼 낮춤.
        반환: 잡은 칸 번호(1부터) 또는 None(전부 빔).
        """
        n = len(SLOTS)
        for k in range(n):
            i = (slot_state["next"] + k) % n
            if slot_state["count"][i] <= 0:
                continue
            x, y = SLOTS[i]
            top = slot_state["top"][i]
            grip_z = top - grip_depth + grip_up
            log.info(f"--- 적재대 {i + 1}번 칸에서 잡기: {slot_state['count'][i]}층, "
                     f"윗면 Z {top:.2f} -> 잡는 Z {grip_z:.2f} ---")

            link.stock(current=i)
            go_travel(x, y, rz=RZ_PICK)                         # 기둥 위로 이동 + 90도 회전
            release(PICK_OPEN_WAIT)                             # 끝까지 벌어질 때까지 기다림
            # 12-17 사용자 "덜 내려가다보니까 위치가 틀어진걸 모른다니까": 틀어진 블록은 평소 잡는 Z 보다 약 6 mm 위에서 걸려서
            #   (12-14~16 실기 5.7~5.9 mm) 7 mm 위까지만 내려가면 못 느낌 -> 걸림 확인은 평소 깊이까지 하고, 괜찮으면 grip_up 만큼 올라와서 잡음
            got = pick_descend(i, x, y, top, top - grip_depth)  # 12-14: 걸리면 멈추고 옮겨서 다시
            if got is None:                                     # 작업자가 이 칸 건너뜀
                slot_state["count"][i], slot_state["why"][i] = 0, "잡기 걸림 -> 작업자가 건너뜀"
                link.stock(i, count=None, failed=True)
                go_travel(x, y, rz=RZ_PICK)
                continue
            x, y = got
            if grip_up > 0:
                log.info(f"  잡기: 평소 깊이까지 걸림 없음 -> {grip_up:.0f} mm 올라와서 Z {grip_z:.2f} 에서 잡음")
                move(x, y, grip_z, DOWN_VEL, DOWN_ACC, rz=RZ_PICK)
            grip()
            prog["grip_up"] = grip_up
            prog["holding"] = True                              # 여기서부터 블록을 들고 있음 (이어서 하기용)

            slot_state["next"] = (i + 1) % n
            slot_state["count"][i] -= 1
            slot_state["top"][i] = top - BLOCK_H                # 한 장 가져갔으니 한 층 낮아짐
            link.stock(i, count=slot_state["count"][i], height=slot_state["top"][i] - SLOT_BASE_Z,
                       failed=False, current=-1, nxt=slot_state["next"])
            log.info(f"[재고] {i + 1}번 칸에서 잡았습니다 -> 이 칸 {slot_state['count'][i]}개 남음 / "
                     f"전체 남은 개수 {slot_state['count']} (합계 {sum(slot_state['count'])}개)")
            move(x, y, TRAVEL_Z, AIR_VEL, AIR_ACC, rz=RZ_PICK)
            return i + 1
        return None

    # ===================================== 7. 벽까지 밀기 (순응제어 + 접촉 감지 정지) =====================================
    def push_until_wall(axis, sign, label, max_dist=PUSH_MAX_DIST, contact_force=PUSH_CONTACT_FORCE,
                        stiffness=PUSH_STIFFNESS, free_mm=PUSH_FREE_MM, rebase_s=0.0):
        """순응제어(밀기 축만 부드럽게)로 axis 방향(sign)으로 천천히 이동, 반력이 contact_force 이상 변하면 정지.
        rebase_s > 0: 출발하고 이 시간 동안은 판정하지 않고 그때 힘을 기준으로 다시 잡음, 그 뒤에는 미는 반대 방향 힘만 닿음으로 봄."""
        link.checkpoint()
        start_pos, _ = get_current_posx(ref=DR_BASE)
        start = list(start_pos)
        target = list(start_pos)
        target[axis] += sign * max_dist

        stx = [3000, 3000, 3000, 200, 200, 200]
        stx[axis] = stiffness

        set_ref_coord(DR_BASE)
        task_compliance_ctrl(stx=stx)
        wait(0.3)
        f0 = get_tool_force(DR_BASE)
        base_f = f0[axis] if f0 != -1 else 0.0

        log.info(f"{label} 밀기 시작 ({'XY'[axis]}={start[axis]:.2f}, 기준 F={base_f:.2f} N)")
        amovel(posx(*target), vel=PUSH_VEL, acc=PUSH_ACC, ref=DR_BASE, mod=DR_MV_MOD_ABS)

        hit = None
        t0 = time.monotonic()
        early = []
        loaded, t_pos = False, 0.0          # 블록이 한 번이라도 느껴졌나 / 마지막으로 위치를 읽은 시각
        try:
            while True:
                force = get_tool_force(DR_BASE)
                df = (force[axis] - base_f) if force != -1 else 0.0
                if rebase_s > 0:
                    if time.monotonic() - t0 < rebase_s:
                        if force != -1:
                            early = (early + [force[axis]])[-10:]
                        time.sleep(0.01)
                        continue
                    if early:
                        base_f, early = sum(early) / len(early), []
                        df = (force[axis] - base_f) if force != -1 else 0.0
                    if df * sign > 0:                           # 가는 방향으로 당기는 힘은 벽이 아님
                        df = 0.0
                link.force(abs(df), contact_force)
                if not loaded and abs(df) >= PUSH_LOAD_FORCE:
                    loaded = True                               # 여기서 블록을 만남 (끌기로 얼마나 따라왔는지 확인용)
                    at = get_current_posx(ref=DR_BASE)[0][axis]
                    log.info(f"  {label} 밀기: {'XY'[axis]}={at:.2f} 에서 처음 힘이 느껴짐 ({abs(at - start[axis]):.1f} mm 간 뒤)")

                if not loaded and time.monotonic() - t_pos >= 0.2:     # 0.2 s 마다 민 거리 확인 (서비스 호출 줄임)
                    t_pos = time.monotonic()
                    cur, _ = get_current_posx(ref=DR_BASE)
                    if abs(cur[axis] - start[axis]) >= free_mm:
                        move_stop()
                        log.warn(f"{label} 밀기: {free_mm:.0f} mm 가도록 블록이 안 느껴짐 (|dF| < {PUSH_LOAD_FORCE} N) "
                                 f"-> 이미 들어간 것으로 보고 멈춤 ({'XY'[axis]}={cur[axis]:.2f})")
                        link.action(f"{label} 밀기: 블록이 안 느껴져 멈춤 (이미 들어간 것으로 봄)")
                        break

                if abs(df) >= contact_force:
                    move_stop()
                    pos, _ = get_current_posx(ref=DR_BASE)
                    hit = pos[axis]
                    log.info(f"벽 접촉 감지: dF={df:.2f} N (기준 {contact_force} N), {'XY'[axis]}={hit:.2f}, "
                             f"민 거리 {abs(hit - start[axis]):.1f} mm")
                    break

                if check_motion() == 0:
                    log.warn(f"최대 거리 {max_dist}mm 이동, 벽 못 찾음")
                    break

                if time.monotonic() - t0 >= PUSH_TIMEOUT:
                    move_stop()
                    log.warn("밀기 시간 초과")
                    break

                time.sleep(0.01)
        finally:
            wait(0.3)
            release_compliance_ctrl()
            set_ref_coord(DR_BASE)

        return hit

    # ===================================== 8. 블록 1개 놓기 (1~3줄) =====================================
    def place_down_checked(place_x, place_y, z_nom, away_y, shift_x=PLACE_RETRY_SHIFT, vel=PLACE_VEL):
        """
        블록을 든 채 누름 하강. 닿은 Z 가 기준보다 PLACE_HIGH_DZ 넘게 높으면 옆 경계석(벽)에 걸친 것으로 보고
        놓지 않은 채 들어 올려 벽 반대쪽(+X shift_x, 그리고 away_y 방향 Y)으로 옮겨 다시 내림.
        away_y: -1 = 매번 -Y (1·2번 칸), +1 = 처음엔 +Y 5, 다음엔 그 절반 (3번 칸).
        반환: (닿은 Z, 실제로 놓은 X, Y). 블록은 아직 들고 있음 (벌리기 전).
        """
        x, y = place_x, place_y
        for attempt in range(PLACE_RETRIES + 1):
            landed = place_down(x, y, z_nom, edge=attempt < PLACE_RETRIES, vel=vel)     # 마지막은 그 자리에 놓으므로 확실히 닿을 때까지
            high = landed - z_nom
            if high <= PLACE_HIGH_DZ:
                if attempt:
                    log.info(f"  다시 놓기 {attempt}번째에 정상 높이 (기준 대비 {high:+.2f}), "
                             f"놓는 위치 X {x - place_x:+.1f}, Y {y - place_y:+.1f} mm 옮김")
                return landed, x, y
            if attempt == PLACE_RETRIES:
                log.warn(f"  다시 놓기 {PLACE_RETRIES}번 해도 높게 닿음 (기준 대비 {high:+.2f}) -> 그 자리에 놓음")
                link.action(f"놓기: 경계석에 걸친 것 같음 (기준 +{high:.1f} mm), 그 자리에 놓음 (로그 확인)")
                return landed, x, y
            log.warn(f"  놓기: 기준보다 {high:.2f} mm 높게 닿음 (> {PLACE_HIGH_DZ}) -> 경계석에 걸친 것으로 보고 "
                     f"들어 올려 {PLACE_RETRY_SHIFT:.0f} mm 옮겨 다시 ({attempt + 1}/{PLACE_RETRIES})")
            link.action(f"놓기: 경계석에 걸침 의심 (+{high:.1f} mm) -> 옮겨서 다시 내림 ({attempt + 1}/{PLACE_RETRIES})")
            move(x, y, landed + APPROACH_DZ, DOWN_VEL, DOWN_ACC)        # 든 채로 수직 상승
            x += shift_x
            if away_y < 0:
                y -= PLACE_RETRY_SHIFT
            elif away_y > 0:
                y = place_y + PLACE_RETRY_SHIFT / (attempt + 1)     # 5 -> 2.5 (5 에서도 걸리면 2번 블록에 닿은 것)
            move(x, y, z_nom + APPROACH_DZ, DOWN_VEL, DOWN_ACC)

    def push_held_y(x, y, landed, z_nom, usual_y, label):
        """벌리기 전에 블록을 쥔 채 +Y 로 밀어 벽(1번)이나 앞 블록에 붙임 (12-16).
        평소 자리(usual_y)보다 HELD_OVER 넘게 갔으면 타고 넘은 것으로 보고 되돌아와 다시 내림. 반환: (닿은 Z, 놓을 Y). 아직 들고 있음."""
        push_until_wall(axis=1, sign=+1, label=f"{label} +Y (쥔 채)", max_dist=usual_y + HELD_EXTRA - y,
                        contact_force=HELD_PUSH_Y_FORCE, stiffness=HELD_PUSH_Y_STIFFNESS)
        pos = get_current_posx(ref=DR_BASE)[0]
        y2 = pos[1]
        log.info(f"  {label}: 쥔 채 +Y 로 {y2 - y:+.1f} mm 밂 (Y {y:.2f} -> {y2:.2f}, 평소 자리 {usual_y:.2f})")
        if y2 <= usual_y + HELD_OVER:
            return landed, y2
        back = usual_y - 1.0
        log.warn(f"  {label}: 앞 블록·벽을 타고 넘은 것 같음 -> 쥔 채 Y {back:.2f} 로 되돌아가서 다시 내림")
        link.action(f"{label}: 쥔 채 밀기가 타고 넘어 되돌아옴 (로그 확인)")
        up = max(pos[2], z_nom + PLACE_CLEAR_DZ)
        move(x, y2, up, DOWN_VEL, DOWN_ACC)                     # 수직으로 든 뒤 옆으로
        move(x, back, up, DOWN_VEL, DOWN_ACC)
        landed = place_down(x, back, z_nom, edge=False)         # 바로 놓으므로 확실히 닿을 때까지
        if landed - z_nom > PLACE_HIGH_DZ:
            log.warn(f"  {label}: 되돌아와서도 높게 닿음 (기준 대비 {landed - z_nom:+.2f}) -> 그 자리에 놓음 (블록 확인 필요)")
        return landed, back

    def place_one(place_x, place_y, away_y, cell, usual_y):
        """1~3줄 놓기: 놓는 위치 위 -> 누름 하강(걸림이면 옮겨서 다시) -> 벌리기. 반환: (놓인 Z, 놓은 X, Y)."""
        go_travel(place_x, place_y)                             # 원래 자세로 돌려서 놓는 위치 위로
        move(place_x, place_y, PLACE_Z + PLACE_FAST_DZ)
        link.phase("내려놓기")
        landed_z, x, y = place_down_checked(place_x, place_y, PLACE_Z, away_y)
        if landed_z - PLACE_Z <= PLACE_HIGH_DZ:                 # 경계석에 걸친 채면 들지 않음 (타고 넘을 수 있음)
            move(x, y, landed_z + HELD_LIFT, DOWN_VEL, DOWN_ACC)
        landed_z, y = push_held_y(x, y, landed_z, PLACE_Z, usual_y, f"{cell}번")
        release()
        prog["holding"] = False
        return landed_z, x, y

    def place_one_tilt(place_x, place_y, away_y, cell, usual_y, row_no, face_x):
        """1~3줄 (12-17). face_x: 앞에 있는 벽(1줄) 또는 앞줄 블록 뒷면의 X. 평소 자리에서 자갈 높이를 재고 +Y 로 붙인 뒤, 들어서 기울이고 벽 앞까지 가서 뒤쪽 모서리부터 대고 놓음.
        벽에 걸리거나 못 가면 평소 자리에 내려놓음. 반환: (평소 깊이로 잡았을 때의 놓인 Z, 놓은 블록 가운데 X, Y)."""
        up = prog["grip_up"]
        z_nom, label = PLACE_Z + up, f"{row_no}줄 {cell}번 (기울여 놓기)"
        go_travel(place_x, place_y)
        move(place_x, place_y, z_nom + PLACE_FAST_DZ)
        link.phase("내려놓기")
        landed, x, y = place_down_checked(place_x, place_y, z_nom, away_y, vel=TILT_FLAT_VEL)
        high = landed - z_nom > PLACE_HIGH_DZ
        if not high:
            prog["bed"] = (row_no, place_y, landed)
            move(x, y, landed + HELD_LIFT, DOWN_VEL, DOWN_ACC)
        landed, y = push_held_y(x, y, landed, z_nom, usual_y, label)
        out = None
        # 높게 걸렸어도 +Y 로 민 뒤에는 자리가 날 수 있으니 계속 기울임 (12-17 사용자 "그냥 기울이는걸 계속 하면 되지않을까?").
        # 자갈 높이는 같은 줄 앞 칸에서 잰 값을 씀 (인도가 바뀌면 Y 가 크게 달라 안 씀)
        bed = prog["bed"]
        if high and bed and bed[0] == row_no and abs(bed[1] - place_y) < TILT_BED_DY:
            log.warn(f"  {label}: 높게 닿음 (Z {landed:.2f}) -> +Y 로 밀었으니 앞 칸 자갈 높이 {bed[2]:.2f} 로 계속 기울여 놓아 봄")
            landed = bed[2]
            move(x, y, get_current_posx(ref=DR_BASE)[0][2] + HELD_LIFT, DOWN_VEL, DOWN_ACC)
            squeezed = True
        else:
            squeezed = False
        if high and not squeezed:
            log.warn(f"  {label}: 높게 닿았고 같은 줄에서 잰 자갈 높이가 없어서 기울여 놓기 안 함 -> 그 자리에 놓음")
        else:
            y -= TILT_BACK_Y
            log.info(f"  {label}: +Y 로 붙인 뒤 {TILT_BACK_Y:.1f} mm 뗌 (Y {y:.2f} 로)")
            b = GRIP_DEPTH - BLOCK_H - up                       # 쥔 손(TCP) 기준 블록 바닥 높이

            def corner(deg, side):
                """기울였을 때 블록 아래 모서리 (side +1 뒤쪽, -1 앞쪽) 의 TCP 기준 (X, Z)."""
                t = math.radians(deg)
                return (side * BLOCK_HALF_X * math.cos(t) + b * math.sin(t), -side * BLOCK_HALF_X * math.sin(t) + b * math.cos(t))

            ori = tilt_ori((RX, RY, RZ), TILT_DEG)
            rear_x, rear_z = corner(TILT_DEG, 1)
            z_touch = landed + b - rear_z                       # 뒤쪽 모서리가 자갈에 닿을 TCP Z
            z_go = z_touch + TILT_CLEAR_DZ
            z_tilt = z_go + TILT_UP_DZ
            pos = get_current_posx(ref=DR_BASE)[0]
            move(pos[0], y, pos[2], TILT_VEL, TILT_ACC)         # 올라가기 전에 먼저 옆 벽·블록에서 뗌
            wait(0.2)
            log.info(f"  {label}: 뗀 뒤 실제 Y {get_current_posx(ref=DR_BASE)[0][1]:.2f} (민 자리 {pos[1]:.2f})")
            move(pos[0], y, z_tilt, DOWN_VEL, DOWN_ACC)
            move(x, y, z_tilt, DOWN_VEL, DOWN_ACC)

            # 1) 기울여서 블록 앞면을 벽에 대 봄
            front_x = corner(TILT_DEG, -1)[0]
            z_s = landed + b - corner(TILT_DEG, 1)[1] + TILT_SENSE_DZ
            offs = prog["tilt_offs"]                            # 1줄에서 (닿은 X - 계산한 X)
            ref = TILT_X_OFF + (sum(offs) / len(offs) if row_no > 1 and offs else 0.0)
            x_hit = face_x - front_x + ref                      # 벽에 닿을 예상 TCP X
            x_s = x_hit + TILT_SENSE_START
            x_end = face_x - front_x + TILT_X_OFF - TILT_SENSE_OVER     # 여기보다 더는 안 감
            log.info(f"  {label}: {TILT_DEG:.0f}° 기울여 벽 대 보기 X {x_s:.2f} -> 최대 {x_end:.2f} (예상 벽 X {x_hit:.2f}, Z {z_s:.2f})")
            move(x, y, z_tilt, TILT_VEL, TILT_ACC, ori=ori)
            move(x_s, y, z_tilt, DOWN_VEL, DOWN_ACC, ori=ori)
            why, z = None, None
            if squeezed:                                        # 자리가 아직 없을 수 있으니 옆 블록 윗면보다 위에서부터 힘을 보며 내려감
                z0 = z_s + TILT_SQUEEZE_DZ
                move(x_s, y, z0, DOWN_VEL, DOWN_ACC, ori=ori)
                z, no, _ = descend_checked(x_s, y, z0, z_s, RZ, TILT_DOWN_VEL, TILT_DOWN_STIFF_Z, TILT_CONTACT,
                                           PLACE_TIMEOUT, f"{label} 들어갈 자리", ori=ori)
                if z is None and "까지 내려가도" not in no:
                    why = no
                elif z is not None and z > z_s + TILT_HIGH_DZ:
                    why = f"자리가 없음 (Z {z:.2f} 에서 닿음, 자갈이면 {z_s:.2f})"
                elif z is not None:
                    z_s = z + TILT_SENSE_DZ
            else:
                move(x_s, y, z_s + TILT_CLEAR_DZ, DOWN_VEL, DOWN_ACC, ori=ori)
            if why is None:
                move(x_s, y, z_s, TILT_VEL, TILT_ACC, ori=ori)
                hit = push_until_wall(axis=0, sign=-1, label=f"{label} 벽 느끼기", max_dist=x_s - x_end,
                                      contact_force=TILT_WALL_FORCE, stiffness=TILT_WALL_STIFF, rebase_s=TILT_REBASE_S)
                now = get_current_posx(ref=DR_BASE)[0][0]
                wall_x, felt = face_x + ref, False
                if hit is None:
                    log.warn(f"  {label}: X {now:.2f} 까지 가도 벽이 안 느껴짐 -> 좌표로 놓음")
                    wall_x += TILT_BLIND_X
                else:                                               # 벽이든 쌓인 돌이든 닿은 곳보다 더 가지 않음
                    wall_x, felt = now + front_x, True
                    if row_no == 1:
                        offs.append(now - x_hit)
                    log.info(f"  {label}: 벽을 X {now:.2f} 에서 느낌 (예상 {x_hit:.2f}) -> 벽 면 X {wall_x:.2f}")
                # 2) 느낀 자리를 기준으로 벽 바로 앞에 뒤쪽 모서리부터 내림
                flat_x = wall_x + TILT_GAP_X + BLOCK_HALF_X         # 눕고 난 뒤 블록 가운데 X
                goal = flat_x + BLOCK_HALF_X - rear_x
                flat_x -= TILT_X_OFF                                # 실제 자리 (위는 TILT_X_OFF 가 섞인 값): 뒤에서 밀러 내려갈 자리의 기준
                z = None
                if felt:
                    # 벽을 느낀 각도·높이 그대로 조금 물러나 바로 벌림 (12-17 사용자 "꺽고 왜 굳이 올려? 그대로 두면 될거같은데").
                    # 뒤쪽 모서리가 자갈 위 약 TILT_SENSE_DZ 에 떠 있으므로 바닥에 다시 대 보지도 않음
                    out = z_s
                    log.info(f"  {label}: 그 높이 그대로 {goal - now:.1f} mm 물러나 X {goal:.2f} 에서 벌림")
                    move(goal, y, out, TILT_VEL, TILT_ACC, ori=ori)
                else:
                    # 벽을 못 느꼈으면 벽·돌 위일 수 있으니 들어서 옮긴 뒤, 천천히 내려 어디에 닿는지 확인하고 놓음
                    log.info(f"  {label}: 들어서 X {goal:.2f} 로 옮겨 놓음, 뒤쪽 모서리가 닿을 예상 Z {z_touch:.2f}")
                    move(now, y, z_go, DOWN_VEL, DOWN_ACC, ori=ori)
                    move(goal, y, z_go, DOWN_VEL, DOWN_ACC, ori=ori)
                    wait(0.3)
                    z, no, _ = descend_checked(goal, y, z_go, z_touch - TILT_SINK, RZ, TILT_DOWN_VEL, TILT_DOWN_STIFF_Z, TILT_CONTACT,
                                            PLACE_TIMEOUT, f"{label} 뒤쪽 모서리", ori=ori)
                    if z is None and "까지 내려가도" not in no:
                        why = no
                    elif z is not None and z > z_touch + TILT_HIGH_DZ:
                        why = f"예상보다 {z - z_touch:.1f} mm 높은 Z {z:.2f} 에서 닿음 (벽에 걸린 것으로 봄)"
                    else:                                           # 자갈이 낮아도 앞 손끝이 벽 윗면 위에 있게 z_touch 아래로는 안 감
                        out = max(z if z is not None else z_touch, z_touch) + TILT_RELEASE_DZ
                        move(goal, y, out, DOWN_VEL, DOWN_ACC, ori=ori)
            if out is None:
                log.warn(f"  {label}: {why} -> 세워서 평소 자리 X {x:.2f} 에 내려놓음")
                link.action(f"{label}: 벽 앞에 못 놓아서 평소 자리에 놓음 (로그 확인)")
                pos = get_current_posx(ref=DR_BASE)[0]
                move(pos[0], pos[1], z_tilt, DOWN_VEL, DOWN_ACC, ori=ori)
                move(x, y, z_tilt, DOWN_VEL, DOWN_ACC, ori=ori)
                move(x, y, z_tilt, TILT_VEL, TILT_ACC)
                landed = place_down(x, y, z_nom, edge=False, vel=TILT_FLAT_VEL)
                move(x, y, landed + HELD_LIFT, DOWN_VEL, DOWN_ACC)
        release()
        prog["holding"], prog["grip_up"] = False, 0.0
        if out is not None:
            log.info(f"  {label}: X {goal:.2f}, Y {y:.2f}, Z {out:.2f} 에서 놓음 ("
                     f"누운 블록 가운데 예상 X {flat_x:.2f})")
            move(goal, y, z_tilt, DOWN_VEL, DOWN_ACC, ori=ori)  # 기울인 채 수직으로 올린 뒤 세움
            move(flat_x, y, z_tilt, TILT_VEL, TILT_ACC)
            x = flat_x
        return landed - up, x, y

    def place_one_drop(place_x, place_y, away_y, cell, usual_y):
        """1줄 1번 시험 (12-17): 위쪽을 얕게 잡은 블록을 자갈 높이만 재고 띄워서 +Y 로 붙이고, 띄운 채 벽 앞까지 가서 떨어뜨림.
        벽에 걸리거나 못 가면 평소 자리에 내려놓음. 반환: (평소 깊이로 잡았을 때의 놓인 Z, 놓은 X, Y)."""
        up = prog["grip_up"]
        z_nom = PLACE_Z + up                                    # 위쪽을 잡은 만큼 손이 높음
        label = f"{cell}번 (떨어뜨리기)"
        go_travel(place_x, place_y)
        move(place_x, place_y, z_nom + PLACE_FAST_DZ)
        link.phase("내려놓기")
        landed, x, y = place_down_checked(place_x, place_y, z_nom, away_y)
        dropped = False
        if landed - z_nom > PLACE_HIGH_DZ:
            log.warn(f"  {label}: 높게 닿아 있어서 떨어뜨리기 안 함 -> 그 자리에 놓음")
            landed, y = push_held_y(x, y, landed, z_nom, usual_y, label)
        else:
            move(x, y, landed + DROP_LIFT, DOWN_VEL, DOWN_ACC)
            landed, y = push_held_y(x, y, landed, z_nom, usual_y, label)
            y -= DROP_BACK_Y
            wall_x = WALL_X_NEAR + BLOCK_HALF_X                 # 블록이 벽에 딱 닿을 때의 X
            goal = wall_x + DROP_GAP_X
            x0, now = x, x
            for k, lift in enumerate((DROP_LIFT, DROP_LIFT + DROP_LIFT_MORE)):
                z = max(landed, DROP_FLUSH_Z) + lift
                pos = get_current_posx(ref=DR_BASE)[0]
                if k:                                           # 걸린 자리에서 물러난 뒤 더 듦
                    move(pos[0] + BACKOFF, pos[1], pos[2], DOWN_VEL, DOWN_ACC)
                    pos = get_current_posx(ref=DR_BASE)[0]
                move(pos[0], pos[1], z, DOWN_VEL, DOWN_ACC)
                move(pos[0], y, z, DOWN_VEL, DOWN_ACC)
                log.info(f"  {label}: {z - landed:.1f} mm 띄운 채 X {pos[0]:.2f} -> {goal:.2f} (벽에서 {DROP_GAP_X} mm)")
                hit = push_until_wall(axis=0, sign=-1, label=f"{label} 벽 앞으로", max_dist=pos[0] - goal,
                                      contact_force=DROP_HIT_FORCE, stiffness=DROP_HIT_STIFFNESS)
                now = get_current_posx(ref=DR_BASE)[0][0]
                if hit is None:
                    dropped = abs(now - goal) <= 2.0
                    break
                log.warn(f"  {label}: {z - landed:.1f} mm 띄우고 X {now:.2f} 에서 걸림 (벽까지 {now - wall_x:.1f} mm)")
                if k and now - wall_x <= DROP_NEAR_X:           # 손가락은 벽 위 -> 블록이 벽에 닿은 것
                    now += 0.5
                    move(now, y, z, DOWN_VEL, DOWN_ACC)
                    dropped = True
            if dropped:
                x = now
                log.info(f"  {label}: X {x:.2f}, Y {y:.2f} 에서 {z - landed:.1f} mm 떨어뜨림 (자갈 닿은 Z {landed:.2f})")
            else:
                x = x0
                log.warn(f"  {label}: 벽 앞까지 못 감 -> 안 떨어뜨리고 X {x:.2f} 에 내려놓음")
                link.action(f"{label}: 벽 앞까지 못 가서 평소 자리에 놓음 (로그 확인)")
                move(x, y, z, DOWN_VEL, DOWN_ACC)
                landed = place_down(x, y, z_nom, edge=False)
                move(x, y, landed + HELD_LIFT, DOWN_VEL, DOWN_ACC)
        release()
        prog["holding"], prog["grip_up"] = False, 0.0
        return landed - up, x, y

    def descend_push_y(x, place_y, shift_dy, push_z):
        """
        +Y 밀기 시작점(놓은 Y - shift_dy)으로 접촉 감지 하강. 안 닿으면 그대로,
        닿으면 들어 올려 shift_dy 를 PUSH_Y_STEP 씩 줄여(블록 쪽으로) 다시. 부르기 전에 이동 높이에 있어야 함.
        반환: 밀기 높이까지 내려갔으면 True. 끝까지 닿으면 들어 올린 채 False.
        """
        start_z = push_z + PUSH_Y_CLEAR_DZ
        for attempt in range(PUSH_Y_RETRIES + 1):
            dy = shift_dy - attempt * PUSH_Y_STEP
            y = place_y - dy
            move(x, y, start_z, DOWN_VEL, DOWN_ACC)
            z, why, _ = descend_checked(x, y, start_z, push_z, RZ, PUSH_Y_DOWN_VEL, PUSH_Y_DOWN_STIFF_Z,
                                        PUSH_Y_DOWN_FORCE, PICK_TIMEOUT, "+Y 밀기 하강")
            if z is None and "까지 내려가도" not in why:        # 힘 값 못 읽음, 시간 초과
                log.warn(f"  +Y 밀기 하강: {why} -> 기존 방식(move_down)으로 내려감")
                move_down(x, y, push_z)
                return True
            if z is None:
                z = get_current_posx(ref=DR_BASE)[0][2]
            high = z - push_z
            if high <= PUSH_Y_Z_TOL:
                if abs(high) > Z_TOL:
                    move(x, y, push_z, DOWN_VEL, DOWN_ACC)
                if attempt:
                    log.info(f"  +Y 밀기: {attempt}번 닿아서 시작 거리 {shift_dy:.0f} -> {dy:.0f} mm 로 줄임 (Y {y:.2f})")
                return True
            log.warn(f"  +Y 밀기 하강: 밀기 높이보다 {high:.1f} mm 위(Z {z:.2f})에서 닿음 "
                     f"(시작 거리 {dy:.0f} mm, Y {y:.2f}, {attempt + 1}번째)")
            move(x, y, start_z, DOWN_VEL, DOWN_ACC)             # 들어 올린 뒤 옆으로
        log.warn(f"  +Y 밀기: {PUSH_Y_RETRIES}번 줄여도 닿음 -> +Y 밀기 건너뜀")
        link.action("+Y 밀기: 내려갈 자리가 없어 건너뜀 (로그 확인)")
        return False

    def press_drag_x(place_x, y, landed_z, goal_x, label):
        """블록 뒤쪽 끝 윗면을 다문 손끝으로 누른 채 -X 로 끎. goal_x: 다 붙었을 때 블록 가운데 X.
        반환: 끌었으면 True. 끝나면 밀기 시작 높이에 있음. 놓고 벌린 자리에서 바로 부름."""
        dist = min(place_x - goal_x + DRAG_OVER, DRAG_MAX)
        lift_z = landed_z + LIFT_DZ
        if dist < DRAG_MIN:
            log.info(f"  {label}: 끌 거리 {dist:.1f} mm -> 누르고 끌기 건너뜀")
            return False
        link.phase("누르기")
        link.checkpoint()
        x, start_z = place_x + DRAG_DX, landed_z + PRESS_START_DZ
        move(place_x, y, lift_z, AIR_VEL, AIR_ACC)
        grip()
        move(x, y, lift_z, DOWN_VEL, DOWN_ACC)
        move(x, y, start_z, DOWN_VEL, DOWN_ACC)
        wait(0.3)
        top, why = descend_contact(x, y, start_z, ROW4_PRESS_MIN_Z, RZ, ROW4_PRESS_VEL, DRAG_STIFF_Z,
                                   DRAG_TOUCH, ROW4_PRESS_TIMEOUT, f"{label} 뒤쪽 끝")
        if top is None:
            log.warn(f"  {label}: 뒤쪽 끝 윗면을 못 느낌 ({why}) -> 누르고 끌기 건너뜀")
            move(x, y, lift_z, DOWN_VEL, DOWN_ACC)
            return False

        press_z = top - DRAG_FORCE / DRAG_STIFF_Z * 1000.0
        set_ref_coord(DR_BASE)
        task_compliance_ctrl(stx=[3000, 3000, DRAG_STIFF_Z, 200, 200, 200])
        done, peak_x, peak_z, end_x = False, 0.0, 0.0, x
        try:
            wait(0.3)
            f0 = get_tool_force(DR_BASE)
            if f0 == -1:
                log.warn(f"  {label}: 툴 힘 값을 읽지 못함 -> 누르고 끌기 건너뜀")
            else:
                log.info(f"  {label}: 윗면 Z {top:.2f}, 약 {DRAG_FORCE:.0f} N 으로 누른 채 X {x:.2f} -> {x - dist:.2f} ({dist:.1f} mm)")
                movel(posx(x, y, press_z, RX, RY, RZ), vel=ROW4_PRESS_VEL, acc=ROW4_PRESS_VEL * 4,
                      ref=DR_BASE, mod=DR_MV_MOD_ABS)
                amovel(posx(x - dist, y, press_z, RX, RY, RZ), vel=DRAG_VEL, acc=DRAG_VEL * 4,
                       ref=DR_BASE, mod=DR_MV_MOD_ABS)
                t0, bad, done = time.monotonic(), 0, True
                while True:
                    f = get_tool_force(DR_BASE)
                    bad = bad + 1 if f == -1 else 0
                    if f != -1:
                        dx, dz = abs(f[0] - f0[0]), abs(f[2] - f0[2])
                        peak_x, peak_z = max(peak_x, dx), max(peak_z, dz)
                        link.force(dz, DRAG_FORCE)
                    if bad >= 10 or (f != -1 and max(dx, dz) > DRAG_ABORT):
                        move_stop()
                        log.warn(f"  {label}: 끌기 멈춤 ({'힘 값을 못 읽음' if bad else f'힘 {max(dx, dz):.1f} N > {DRAG_ABORT:.0f}'})")
                        break
                    if time.monotonic() - t0 > 0.5 and check_motion() == 0:
                        break
                    if time.monotonic() - t0 > dist / DRAG_VEL + 5.0:
                        move_stop()
                        log.warn(f"  {label}: 끌기 시간 초과")
                        break
                    time.sleep(0.02)
                end_x = get_current_posx(ref=DR_BASE)[0][0]
                # 순응을 풀기 전에 누르던 목표를 윗면 위로 되돌림 (풀 때 튀지 않게)
                movel(posx(end_x, y, top + 5.0, RX, RY, RZ), vel=ROW4_PRESS_VEL, acc=ROW4_PRESS_VEL * 4,
                      ref=DR_BASE, mod=DR_MV_MOD_ABS)
        finally:
            wait(0.2)
            release_compliance_ctrl()
            set_ref_coord(DR_BASE)
        log.info(f"  {label}: 손끝이 {x - end_x:.1f} mm 감, 힘 변화 최대 X {peak_x:.1f} N / Z {peak_z:.1f} N")
        move(end_x, y, lift_z, DOWN_VEL, DOWN_ACC)              # 수직으로 올린 뒤 뒤에서 밀기로
        return done

    def push_one(place_x, place_y, shift_dy, landed_z, resume=False, contact_force=PUSH_CONTACT_FORCE,
                 stiffness=PUSH_STIFFNESS, free_mm=PUSH_FREE_MM):
        """1~3줄 밀기: -X 벽까지, (shift_dy 를 주면) +Y 벽까지. 이어서 하기 때 이것만 다시 해도 됨 (벽에 닿으면 멈춤)."""
        if resume:                                              # 멈춘 자리에서 오므로 수직 상승 먼저
            go_travel(place_x, place_y)
        # 밀기 높이도 실제로 놓인 높이 기준 (자갈 때문에 블록이 PLACE_Z보다 높거나 낮게 놓일 수 있음)
        push_z = landed_z + LIFT_DZ - PUSH_DOWN_DZ
        lift_z = landed_z + LIFT_DZ

        link.phase("누르기")
        # 들고 -> 오므리고 -> +X 쪽으로 이동 -> 내림 -> -X로 벽(앞줄 블록)까지 밀기
        move(place_x, place_y, lift_z, AIR_VEL, AIR_ACC)
        grip()
        move(place_x + SHIFT_DX, place_y, lift_z)
        move_down(place_x + SHIFT_DX, place_y, push_z)
        hit_x = push_until_wall(axis=0, sign=-1, label="-X", contact_force=contact_force, stiffness=stiffness,
                                free_mm=free_mm)

        pos, _ = get_current_posx(ref=DR_BASE)
        move(pos[0] + BACKOFF, pos[1], pos[2], DOWN_VEL, DOWN_ACC)
        move(pos[0] + BACKOFF, pos[1], lift_z, DOWN_VEL, DOWN_ACC)

        hit_y = None
        if shift_dy is not None:
            # -Y 쪽으로 이동 -> 내림 (닿으면 1 mm 씩 블록 쪽으로 당겨 다시) -> +Y로 벽까지 밀기
            move(place_x, place_y - shift_dy, lift_z)
            if not descend_push_y(place_x, place_y, shift_dy, push_z):
                move(place_x, place_y, lift_z)
                return hit_x, None
            hit_y = push_until_wall(axis=1, sign=+1, label="+Y", contact_force=HELD_PUSH_Y_FORCE, stiffness=HELD_PUSH_Y_STIFFNESS)

            pos, _ = get_current_posx(ref=DR_BASE)
            move(pos[0], pos[1] - BACKOFF, pos[2], DOWN_VEL, DOWN_ACC)
            move(pos[0], pos[1] - BACKOFF, lift_z, DOWN_VEL, DOWN_ACC)

        return hit_x, hit_y

    # ===================================== 8-1. 4줄 블록 1개 놓기 (block_place_only.py 위치 + X 밀기) =====================================
    def place_one_row4(place_x, place_y, away_y, cell, usual_y):
        """4줄 놓기 (걸림이면 away_y 방향 Y 로만 옮겨서 다시). 반환: (놓인 Z, 놓은 X, Y)."""
        go_travel(place_x, place_y)
        move(place_x, place_y, ROW4_PLACE_Z + PLACE_FAST_DZ)
        link.phase("내려놓기")
        landed_z, x, y = place_down_checked(place_x, place_y, ROW4_PLACE_Z, away_y, shift_x=0.0)   # 4줄은 X 는 그대로 (12-16 사용자)
        landed_z, y = push_held_y(x, y, landed_z, ROW4_PLACE_Z, usual_y, f"4줄 {cell}번")
        release()
        prog["holding"] = False
        move(x, y, landed_z + APPROACH_DZ, DOWN_VEL, DOWN_ACC)
        return landed_z, x, y

    def descend_over_curb(x, y):
        """4줄 3번 +Y 밀기 시작점: -Y 경계석 위로 내려감. 닿으면 1 mm 들어서 그 높이로. 반환: 밀 수 있으면 True."""
        start_z = ROW4_PUSH_Y_Z3 + PUSH_Y_CLEAR_DZ
        move(x, y, start_z, DOWN_VEL, DOWN_ACC)
        z, why, _ = descend_checked(x, y, start_z, ROW4_PUSH_Y_Z3, RZ, PUSH_Y_DOWN_VEL, PUSH_Y_DOWN_STIFF_Z,
                                    PUSH_Y_DOWN_FORCE, PICK_TIMEOUT, "4줄 3번 +Y 밀기 하강")
        if z is None and "까지 내려가도" not in why:            # 힘 값 못 읽음, 시간 초과: 경계석 높이를 모르므로 안 밈
            log.warn(f"  4줄 3번 +Y 밀기 하강: {why} -> +Y 밀기 건너뜀")
            move(x, y, start_z, DOWN_VEL, DOWN_ACC)
            return False
        if z is None:
            z = get_current_posx(ref=DR_BASE)[0][2]
            if z - ROW4_PUSH_Y_Z3 <= PUSH_Y_Z_TOL:
                move(x, y, ROW4_PUSH_Y_Z3, DOWN_VEL, DOWN_ACC)
                return True
        push_z = z + 1.0
        if push_z > ROW4_PUSH_Y_Z3_MAX:
            log.warn(f"  4줄 3번 +Y 밀기: 경계석이 높음 (Z {z:.2f} 에서 닿음) -> +Y 밀기 건너뜀")
            link.action("4줄 3번 +Y 밀기: 경계석이 높아 건너뜀 (로그 확인)")
            move(x, y, start_z, DOWN_VEL, DOWN_ACC)
            return False
        log.info(f"  4줄 3번 +Y 밀기: 경계석에 Z {z:.2f} 에서 닿음 -> 1 mm 들어 Z {push_z:.2f} 에서 밈")
        move(x, y, push_z, DOWN_VEL, DOWN_ACC)
        return True

    def push_y_row4(x, place_y, cell):
        """4줄 +Y 밀기 (x = 블록 가운데). 부르기 전에 이동 높이에 있어야 함. 반환: 멈춘 Y 또는 None."""
        up = ROW4_PULL_Z + APPROACH_DZ
        shift = ROW4_PUSH_Y_SHIFT[cell - 1]
        move(x, place_y - shift, up)
        ok = descend_over_curb(x, place_y - shift) if cell == 3 else descend_push_y(x, place_y, shift, ROW4_PUSH_Y_Z)
        hit_y = None
        if ok:
            hit_y = push_until_wall(axis=1, sign=+1, label=f"4줄 {cell}번 +Y", max_dist=ROW4_PUSH_Y_DIST,
                                    contact_force=ROW4_PUSH_Y_FORCE, stiffness=ROW4_PUSH_STIFFNESS)
            pos, _ = get_current_posx(ref=DR_BASE)
            move(pos[0], pos[1] - BACKOFF, pos[2], DOWN_VEL, DOWN_ACC)
        pos, _ = get_current_posx(ref=DR_BASE)
        move(pos[0], pos[1], up, DOWN_VEL, DOWN_ACC)
        return hit_y

    def push_one_row4(place_x, place_y, cell, usual_y, landed_z, side_y=True, resume=False):
        """4줄 밀기: 뒤쪽에서 -X 로 당기듯 밀기 -> 옆에서 +Y 밀기 -> 윗면 누르기.
        usual_y: 다 밀렸을 때 블록 가운데 Y. side_y False 면 옆에서 +Y 밀기 안 함. 반환: (-X 에서 멈춘 X, +Y 에서 멈춘 Y)."""
        link.phase("누르기")
        if resume:                                              # 멈춘 자리에서 오므로 수직 상승 먼저
            go_travel(place_x, place_y)
        pull_y = place_y + ROW4_PULL_DY
        grip()
        move(ROW4_PULL_X, pull_y, ROW4_PULL_Z + APPROACH_DZ)
        move(ROW4_PULL_X, pull_y, ROW4_PULL_Z, DOWN_VEL, DOWN_ACC)
        hit_x = push_until_wall(axis=0, sign=-1, label="4줄 -X", max_dist=ROW4_PUSH_MAX_DIST,
                                contact_force=ROW4_PUSH_FORCE, stiffness=ROW4_PUSH_X_STIFFNESS)

        pos, _ = get_current_posx(ref=DR_BASE)
        move(pos[0] + BACKOFF, pos[1], pos[2], DOWN_VEL, DOWN_ACC)
        move(pos[0] + BACKOFF, pos[1], ROW4_PULL_Z + APPROACH_DZ, DOWN_VEL, DOWN_ACC)
        hit_y = push_y_row4(ROW4_PRESS_XS[1], place_y, cell) if side_y else None
        y, risky = place_y, landed_z - ROW4_PLACE_Z > PLACE_HIGH_DZ
        if hit_y is not None:
            y = hit_y + PRESS_FROM_HIT_Y
            if y > usual_y + PRESS_HIT_Y_TOL:
                log.warn(f"  4줄 {cell}번: +Y 밀기가 평소보다 멀리(Y {hit_y:.2f}) 감 -> 평소 자리 Y {usual_y:.2f} 를 누름 (블록 확인 필요)")
                y, risky = usual_y, True
        press_block(ROW4_PRESS_XS, y, f"4줄 {cell}번", landed_z, risky)
        return hit_x, hit_y

    def press_block(xs, y, label, landed_z, risky=False):
        """다문 손끝으로 블록 윗면을 아래로 누름 (뒤쪽 -> 가운데). 부르기 전에 블록 위로 들려 있어야 함.
        시작 높이는 놓은 Z 기준. risky(타고 넘었을 수 있음)면 예전처럼 높은 데서 시작. 끝나면 시작 높이에 있음 (다음 이동이 수직 상승부터 함)."""
        start_z = ROW4_PRESS_START_Z if risky else min(ROW4_PRESS_START_Z, landed_z + PRESS_START_DZ)
        pos, _ = get_current_posx(ref=DR_BASE)
        up = max(pos[2], start_z)
        if pos[2] < start_z - 1.0:
            move(pos[0], pos[1], start_z, DOWN_VEL, DOWN_ACC)
        for x, where in zip(xs, ("뒤쪽", "가운데")[-len(xs):]):     # 자리가 하나면 가운데 (1~3줄, 12-18)
            link.checkpoint()
            move(x, y, up)
            if up - start_z > 1.0:
                move(x, y, start_z, DOWN_VEL, DOWN_ACC)
            up = start_z                                        # 두 번째 자리는 낮은 높이로 바로 옆으로
            wait(0.3)
            try:
                z, why = descend_contact(x, y, start_z, ROW4_PRESS_MIN_Z, RZ, ROW4_PRESS_VEL, ROW4_PRESS_STIFF_Z,
                                         ROW4_PRESS_FORCE, ROW4_PRESS_TIMEOUT, f"{label} {where} 누르기")
                if z is None:
                    log.warn(f"  {label} {where} 누르기: {why}")
            finally:
                move(x, y, start_z, DOWN_VEL, DOWN_ACC)

    # ===================================== 9. 작업 =====================================
    # 놓을 순서: 인도마다 (양쪽이면 위쪽 먼저) 1~3줄 (줄 x 칸), 그다음 4줄
    # 칸 하나 = (tag, X, Y, SHIFT_DY, 4줄인지, 줄 번호, 인도)
    def build_jobs(area):
        out = []
        areas = ["upper", "lower"] if area == "both" else [area]
        for a in areas:
            dy, pre = AREA_DY[a], (AREA_KO[a] + " " if len(areas) > 1 or a != "upper" else "")
            for r in range(NUM_ROWS):
                for c, (y1, shift_dy) in enumerate(ROW1):
                    out.append((f"{pre}{r + 1}줄 {c + 1}번", ROW1_X + r * ROW_DX, y1 + dy, shift_dy, False, r + 1, a))
            if DO_ROW4:
                for c, (x4, y4) in enumerate(ROW4):
                    out.append((f"{pre}4줄 {c + 1}번", x4, y4 + dy, None, True, 4, a))
        return out

    jobs = build_jobs(area0)
    cur_area = [area0]

    # 진행 상황 (이어서 하기용). 정지해도 노드가 살아 있는 동안 유지됨
    prog["done"] = [False] * len(jobs)   # 칸마다 끝났는지
    prog["cur"] = None                   # 하던 칸 (0부터), 없으면 None
    prog["step"] = None                  # 하던 칸의 단계: "pick" | "place" | "push"
    prog["landed"] = None                # 하던 칸 블록이 실제로 놓인 Z (밀기 다시 할 때)
    prog["placed"] = None                # 하던 칸 블록을 실제로 놓은 (X, Y) (다시 놓기로 옮겼을 수 있음)
    prog["measured"] = False             # 적재대를 한 번이라도 다 쟀는지
    prog["flat_done"] = False            # ② 평탄화를 끝냈는지 (이어서 할 때 건너뜀)
    prog["inspected"] = False            # ④ 단차 검사를 끝냈는지
    results = {}                         # 칸 번호 -> (tag, 잡은 적재대 칸, X접촉, Y접촉, Y밀기 여부)

    # 12-15 chan (사용자 "정지하고 계획 적용하면 다 초기화"): 정지·완료 뒤 HMI [계획 적용] = 처음부터 다시.
    #   블록을 들고 있거나 밀기 중이면 안 함 (그대로 이어서 하기). 놓인 블록은 작업자가 치운다고 봄
    def can_reset():
        if prog["holding"]:
            return "블록을 들고 있음"
        if prog["step"] == "push":
            return "놓은 블록 밀기 전/중"
        return None

    def reset_job():
        area = link.area() or area0
        jobs[:] = build_jobs(area)
        cur_area[0] = area
        prog.update(done=[False] * len(jobs), cur=None, step=None, landed=None, placed=None,
                    measured=False, flat_done=False, inspected=False, reset=True)
        results.clear()
        log.info(f"HMI [계획 적용]: 진행 상황 초기화, 처음부터 ({AREA_KO[area]} {len(jobs)}개)")

    link.can_reset, link.on_reset = can_reset, reset_job

    def do_cell(n, resume=False):
        """n번째 블록: 집기 -> 놓기 -> 밀기. 이어서 할 때는 들고 있으면 집기를, 놓았으면 놓기까지 건너뜀."""
        tag, px, py, shift_dy, row4, row_no, _ = jobs[n]
        cell = int(tag[-2])                                     # 줄 안 칸 번호 1~3 ("... 2번")
        # 다 밀렸을 때 블록 가운데 Y = 1번 자리 - 칸 간격 + 인도 이동
        usual_y = ROW1[0][0] + PRESS_HIT_DY - BLOCK_PITCH_Y * (cell - 1) + AREA_DY[jobs[n][6]]
        link.lock_area()                                        # 놓기 시작하면 설치 구역 못 바꿈
        prog["cur"] = n
        log.info(f"===== {tag}: 놓는 위치 ({px:.2f}, {py:.2f})" + (" (이어서)" if resume else "") + " =====")
        link.cell(n, CELL_DOING, "집기")

        grip_up = 0.0
        if not row4 and tilt_test:
            grip_up = TILT_GRIP_UP
        elif drop_test and row_no == 1 and cell == 1:
            grip_up = DROP_GRIP_UP
        slot = results.get(n, (None, None))[1]
        if prog["step"] != "push" and not prog["holding"]:
            prog["step"] = "pick"
            link.action(f"{n + 1}번 칸 ({tag}): 적재대에서 집기")
            slot = pick_block(grip_up)
            while slot is None:
                log.error("적재대 4칸이 모두 비었거나 측정 실패")
                for k, why in enumerate(slot_state["why"]):
                    log.error(f"  {k + 1}번 칸: {why or '다 가져감'}")
                # 12-13: 정지만 있던 알람을 [보충 후 재개] / [정지] 로 물어봄. 재개하면 적재대를 다시 재고 이 칸부터 계속
                go_travel(*get_current_posx(ref=DR_BASE)[0][:2])
                choice = link.ask("NO_STOCK", f"적재대가 비었거나 측정 실패: {sum(prog['done'])}개 놓음. "
                                              f"블록을 채운 뒤 [보충 후 재개]를 누르면 적재대를 다시 재고 이어서 놓습니다",
                                  ["refill", "stop"])
                if choice != "refill":                          # HMI 없음(NullLink) 이면 예전처럼 멈춤
                    raise StopJob("적재대 빔")
                link.stage(0, "① 적재대 다시 확인 (보충 후 재개)")
                count_stock([MAX_STACK] * len(SLOTS))
                link.stage_done(0, f"적재대 다시 확인: {sum(slot_state['count'])}개")
                link.stage(2, "③ 블록 설치")
                link.action(f"{n + 1}번 칸 ({tag}): 적재대에서 집기")
                slot = pick_block(grip_up)
            log.info(f"{tag}: 적재대 {slot}번 칸에서 잡음")
            results[n] = (tag, slot, None, None, False)

        if prog["step"] != "push":
            prog["step"] = "place"
            link.phase("이동", f"{n + 1}번 칸 ({tag}): 놓는 위치로 이동"
                       + (" (들고 있던 블록)" if resume else ""))
            away_y = 1 if cell == 3 else -1           # 벽에 걸리면 옮길 Y 방향: 3번은 -Y 벽 쪽이라 +Y, 1·2번은 -Y
            if row4:
                prog["landed"], qx, qy = place_one_row4(px, py, away_y, cell, usual_y)
            elif prog["grip_up"] > 0 and tilt_test:             # 들고 있는 블록을 얕게 잡았을 때만
                front = results.get(n - len(ROW1), (None, None, None))[2] if row_no > 1 else None
                if row_no == 1:
                    face_x = WALL_X_NEAR
                elif front is not None:                         # 앞줄 같은 칸 블록이 멈춘 자리의 뒷면
                    face_x = front - PRESS_FROM_HIT_X + BLOCK_HALF_X
                else:
                    face_x = px + PRESS_NOHIT_DX - BLOCK_HALF_X
                prog["landed"], qx, qy = place_one_tilt(px, py, away_y, cell, usual_y, row_no, face_x)
            elif prog["grip_up"] > 0:
                prog["landed"], qx, qy = place_one_drop(px, py, away_y, cell, usual_y)
            else:
                prog["landed"], qx, qy = place_one(px, py, away_y, cell, usual_y)
            prog["placed"] = (qx, qy)
            prog["step"] = "push"
            resume = False                                      # 놓기까지 이어서 했으면 밀기는 평소대로

        link.action(f"{n + 1}번 칸 ({tag}): 밀기" + (" (다시)" if resume else ""))
        px, py = prog["placed"] or (px, py)                     # 밀기 시작점은 실제로 놓은 자리 기준
        if row4:
            # 아래쪽 인도 4줄 3번: 옆 밀기 시작점(Y 약 -168)이 스크래퍼 받침 모서리(X ~602~610, Y -175)와 4 mm 남짓 -> 안 함 (12-16)
            side_y = not (cell == 3 and jobs[n][6] == "lower")
            if not side_y:
                log.info(f"{tag}: 스크래퍼 받침이 가까워 옆에서 +Y 밀기는 건너뜀 (쥔 채 밀기만)")
            hit_x, hit_y = push_one_row4(px, py, cell, usual_y, prog["landed"], side_y=side_y, resume=resume)
        else:
            force = ROW_PUSH_FORCE.get(row_no, PUSH_CONTACT_FORCE)
            if force != PUSH_CONTACT_FORCE:
                log.info(f"{tag}: 이 줄은 밀기 접촉 힘 {force:.1f} N (기본 {PUSH_CONTACT_FORCE} N)")
            dragged = False
            if press_drag and not resume and prog["landed"] - PLACE_Z <= PLACE_HIGH_DZ:     # 경계석에 걸친 블록은 안 누름
                front = results.get(n - len(ROW1), (None, None, None))[2] if row_no > 1 else None
                if row_no == 1:
                    goal_x = WALL_X_NEAR + BLOCK_HALF_X
                elif front is not None:                         # 앞줄 같은 칸이 멈춘 자리 바로 뒤
                    goal_x = front - PRESS_FROM_HIT_X + BLOCK_LEN_X
                else:
                    goal_x = jobs[n][1] + PRESS_NOHIT_DX
                dragged = press_drag_x(px, py, prog["landed"], goal_x, tag)
            hit_x, hit_y = push_one(px, py, shift_dy, prog["landed"], resume=resume, contact_force=force,
                                    stiffness=ROW_PUSH_STIFFNESS, free_mm=DRAG_FREE_MM if dragged else PUSH_FREE_MM)
            if dragged and hit_x is not None:
                log.info(f"{tag}: 누르고 끌기 + 뒤에서 밀기 끝, 블록 가운데 X 약 {hit_x - PRESS_FROM_HIT_X:.1f} (예상 {goal_x:.1f})")
            cx = hit_x - PRESS_FROM_HIT_X if hit_x is not None else jobs[n][1] + PRESS_NOHIT_DX
            cy = py                                             # 쥔 채 민 뒤의 Y
            if cy > usual_y + PRESS_HIT_Y_TOL:
                log.warn(f"{tag}: 쥔 채 +Y 밀기가 평소보다 멀리(Y {cy:.2f}) 감 -> 평소 자리 Y {usual_y:.2f} 를 누름 (블록 확인 필요)")
                cy = usual_y
            # 12-18 사용자 "1~3번만 가운데만 누르게": 뒤쪽 누르기는 벽에 걸쳐 놓는 4줄만 (전: [cx + PRESS_BACK_DX, cx])
            press_block([cx], cy, tag, prog["landed"],
                        risky=py > usual_y + PRESS_HIT_Y_TOL or prog["landed"] - PLACE_Z > PLACE_HIGH_DZ)
        push_y = side_y if row4 else shift_dy is not None
        results[n] = (tag, slot, hit_x, hit_y, push_y)
        if hit_x is None or (push_y and hit_y is None):
            log.error(f"{tag}: 벽/블록에 닿지 않은 밀기가 있음 (위 로그 확인)")
            link.action(f"{n + 1}번 칸 ({tag}): 밀기에서 벽/블록에 안 닿음 (로그 확인)")

        prog["done"][n] = True
        prog["cur"], prog["step"], prog["landed"], prog["placed"] = None, None, None, None
        link.cell(n, CELL_DONE, "")
        link.force(0.0)

    def area_need():
        """남은 칸 전체 개수 (12-14: 적재대 4칸 x 6 = 24개라 양쪽 인도도 한 번에 들어감. HMI 필요 개수와 같음)."""
        return prog["done"].count(False)

    def next_area_stock(area):
        """다음 인도로 넘어가기 전: 적재대 남은 개수가 그 인도에 놓을 개수보다 적으면 보충을 물어봄."""
        while True:
            have, need = sum(slot_state["count"]), area_need()
            if have >= need:
                return
            log.warn(f"{AREA_KO[area]}로 넘어감: 적재대 {have}개 < 필요 {need}개 -> HMI 에 물어봄")
            go_travel(*get_current_posx(ref=DR_BASE)[0][:2])
            choice = link.ask("STOCK_SHORT",
                              f"{AREA_KO[area]} 차례: 블록 {need}개가 필요한데 적재대에 {have}개 있습니다. "
                              "로봇이 멈춘 상태에서 블록을 채운 뒤 [보충 후 재측정]을 누르세요",
                              ["remeasure", "partial", "stop"])
            if choice == "partial":
                log.warn("작업자 선택: 있는 만큼 진행")
                return
            link.stage(0, f"① 적재대 다시 확인 ({AREA_KO[area]} 전 보충)")
            count_stock([MAX_STACK] * len(SLOTS))
            link.stage_done(0, f"적재대 다시 확인: {sum(slot_state['count'])}개")
            link.stage(2, f"③ 블록 설치 ({AREA_KO[area]})")

    def run_job(first):
        """처음 시작 또는 이어서 하기. 끝난 칸은 건너뛴다."""
        ensure_tcp("작업 시작")
        if not first:
            go_travel(*get_current_posx(ref=DR_BASE)[0][:2])    # 멈춘 자리에서 수직으로 먼저 올라감
        if tamp_only:                                           # 12-16: 다지기만 보기 (적재대·긁기·설치·검사 안 함)
            go_travel(*get_current_posx(ref=DR_BASE)[0][:2])
            link.stage(1, "② 다지기만")
            link.run_tamp()
            link.stage_done(1, "② 다지기 완료")
            return

        if row4_only:                                           # 12-16: 4줄만 보기
            for n, j in enumerate(jobs):
                if j[5] != 4 and not prog["done"][n]:
                    prog["done"][n] = True
                    link.cell(n, CELL_DONE, "")

        # 1) 멈춘 칸이 블록을 들고 있었거나 밀기 중이었으면 그것부터 끝냄
        if prog["cur"] is not None and (prog["holding"] or prog["step"] == "push"):
            link.stage(2, "③ 블록 설치 (멈춘 칸 이어서)")
            do_cell(prog["cur"], resume=True)

        # 2) 적재대 확인: 처음엔 예상 개수로, 이어서 할 때는 누가 채웠을 수 있으니 다시 잼 (최대 높이에서 시작)
        #    놓을 칸이 남아 있을 때만 (설치를 다 끝내고 검사에서 멈췄으면 건너뜀)
        if not all(prog["done"]):
            expects = STACK_INIT if first else [MAX_STACK] * len(SLOTS)
            log.info(f"적재대 {'예상 ' + str(STACK_INIT) if first else '다시 측정'}, 남은 블록 "
                     f"{prog['done'].count(False)}개 / 이동 높이 Z={TRAVEL_Z:.2f}, 측정 하한 Z={PROBE_MIN_Z:.2f}")
            link.stage(0, "① 적재대 확인" if first else "① 적재대 다시 확인 (이어서 하기)")
            while True:
                count_stock(expects)
                prog["measured"] = True
                have, need = sum(slot_state["count"]), area_need()
                if have >= need:
                    break
                # 12-13: 부족하면 경고 로그만 남기고 진행하던 것을 HMI 팝업으로 물어보게 바꿈
                log.warn(f"적재대 블록({have}개)이 남은 개수({need}개)보다 적음 -> HMI 에 물어봄")
                go_travel(*get_current_posx(ref=DR_BASE)[0][:2])
                choice = link.ask("STOCK_SHORT",
                                  f"적재대 블록이 {have}개로 남은 칸 {need}개보다 {need - have}개 부족합니다. "
                                  "있는 만큼 진행하거나, 블록을 보충한 뒤 재측정하세요",
                                  ["partial", "remeasure", "stop"])
                if choice == "partial":
                    log.warn(f"작업자 선택: 있는 만큼 진행 ({have}개 놓고 멈춤)")
                    break
                expects = [MAX_STACK] * len(SLOTS)          # 보충 후 재측정: 누가 채웠으니 가득 기준
                link.stage(0, "① 적재대 다시 확인 (보충 후)")
            link.stage_done(0, f"적재대 확인 완료: {have}개 (필요 {need}개)")

        # ② 바닥 평탄화: 평탄화 노드(paving_scraper scraper_node)가 스크래퍼를 집어 긁고 제자리에 놓음
        if not prog["flat_done"] and not use_flat:            # launch flat:=false -> 건너뜀
            link.stage(1, "② 바닥 평탄화")
            prog["flat_done"] = True
            link.stage_done(1, "② 바닥 평탄화: flat:=false -> 건너뜀")
        if not prog["flat_done"]:
            go_travel(*get_current_posx(ref=DR_BASE)[0][:2])    # 이동 높이로 올라간 뒤 넘김
            link.stage(1, "② 바닥 평탄화")
            try:
                link.run_flat()
                link.run_tamp()     # 12-16 chan (사용자 "슥삭하고 그다음에 탕탕"): 긁은 뒤 다짐판 다지기 (고속·정밀 모두 무조건)
            finally:
                ensure_tcp("평탄화 뒤")      # 평탄화가 TCP 를 바꿨다 못 되돌렸어도 설치 전에 GripperDA_v1
            prog["flat_done"] = True
            link.stage_done(1, "② 바닥 평탄화 완료")

        # 3) 남은 칸. 양쪽 인도면 위쪽을 끝내고 아래쪽으로 넘어갈 때 적재대 개수를 확인
        link.stage(2, "③ 블록 설치")
        for n in range(len(jobs)):
            if prog["done"][n]:
                continue
            if n > 0 and jobs[n][6] != jobs[n - 1][6]:
                next_area_stock(jobs[n][6])
            do_cell(n)
        link.stage_done(2)

        # ④ 단차 검사: 검사 노드(paving_inspect)가 홈으로 간 뒤 칸마다 눌러서 잼. 작업자 선택은 HMI 에서
        go_travel(*get_current_posx(ref=DR_BASE)[0][:2])        # 이동 높이로 올라간 뒤 넘김
        if not prog["inspected"] and not use_inspect:         # launch inspect:=false -> 건너뜀
            link.stage(3, "④ 단차 검사")
            prog["inspected"] = True
            link.stage_done(3, "④ 단차 검사: inspect:=false -> 건너뜀")
        if not prog["inspected"]:
            link.stage(3, "④ 단차 검사")
            summary = link.run_inspect()
            prog["inspected"] = True
            link.stage_done(3, f"④ 단차 검사 완료: {summary}" if summary else "④ 단차 검사 완료")
            go_travel(*get_current_posx(ref=DR_BASE)[0][:2])

    def resume_point():
        """HMI 안내: '이어서: <단계> n번 칸부터'."""
        if prog["cur"] is not None:
            return {"stage": 2, "cell": prog["cur"] + 1}
        if not prog["measured"]:
            return {"stage": 0, "cell": None}
        if not prog["flat_done"]:
            return {"stage": 1, "cell": None}
        nxt = next((k for k, d in enumerate(prog["done"]) if not d), None)
        if nxt is not None:
            return {"stage": 2, "cell": nxt + 1}
        return None if prog["inspected"] else {"stage": 3, "cell": None}

    HOME_J = [0.0, 0.0, 90.0, 0.0, 90.0, 0.0]      # 수동 [홈] (검사 노드 home_j 와 같음)

    def manual(what):
        """HMI 수동 조작 (대기·정지·완료 상태에서 serve_controls 가 부름)."""
        if isinstance(what, tuple) and what[0] == "move_joint":
            # HMI 관절 조작 창 (2026-12-14, chan): 그 자세로 movej. 범위는 두산 한계 - 2.5° 로 한 번 더 자름
            lim = [357.5, 92.5, 132.5, 357.5, 132.5, 357.5]   # protocol.JOG_LIMIT_DEG 와 같음
            movej([max(-l, min(l, float(x))) for x, l in zip(what[1], lim)], vel=20, acc=20)
        elif what == "home":
            go_travel(*get_current_posx(ref=DR_BASE)[0][:2])    # 수직으로 먼저 올라감
            movej(HOME_J, vel=60, acc=60)
        elif what == "gripper_open":
            release()
        elif what == "gripper_close":
            grip()
        elif what == "stock_measure":
            link.stage(0, "① 적재대 측정 (수동)")
            count_stock([MAX_STACK] * len(SLOTS))
            prog["measured"] = True
            link.stage_done(0, f"적재대 측정 끝: {sum(slot_state['count'])}개")

    first = True
    try:
        if wait_hmi:
            log.info("HMI [시작]을 기다리는 중 ...")
        while True:
            link.wait_start(manual)
            link.update(resume=None)
            if prog.pop("reset", False):            # 12-15 chan: [계획 적용] 초기화 뒤 = 처음 시작과 같음
                first = True
            # HMI 에서 설치 구역을 바꿨으면 (아직 하나도 안 놓았을 때만) 놓을 칸을 다시 만듦
            area = link.area() or area0
            if area != cur_area[0] and not any(prog["done"]) and prog["cur"] is None and not prog["holding"]:
                jobs[:] = build_jobs(area)
                prog["done"] = [False] * len(jobs)
                cur_area[0] = area
            log.info(f"설치 구역: {AREA_KO[cur_area[0]]} ({len(jobs)}개)")
            try:
                run_job(first)
                first = False
                if tamp_only:
                    log.info("===== 다지기 끝 =====")
                    link.finish(STOPPED, "다지기 끝. [시작]을 누르면 다시 다집니다")
                    continue
                log.info(f"===== 완료: {sum(prog['done'])} / {len(jobs)}개 =====")
                for n in sorted(results):
                    tag, slot, hx, hy, py_ = results[n]
                    log.info(f"{tag}: {slot}번 칸, X접촉={hx}" + (f", Y접촉={hy}" if py_ else ""))
                link.finish(DONE, f"완료: {sum(prog['done'])} / {len(jobs)}개 놓음")
                break
            except (StopJob, Exception) as e:
                first = first and not prog["measured"]          # 적재대를 다 쟀으면 다음은 '이어서'
                if not isinstance(e, StopJob):
                    log.error(f"작업 중 오류: {e}")
                    link.alarm("ROBOT_ERROR", f"작업 중 오류: {e}. 원인 확인 후 [정지] -> [시작]으로 이어서 하기")
                state = ("블록 들고 있음" if prog["holding"] else
                         "놓은 뒤 밀기 전/중" if prog["step"] == "push" else "")
                log.warn(f"작업 멈춤: {e} ({sum(prog['done'])} / {len(jobs)}개 놓음"
                         + (f", {prog['cur'] + 1}번 칸 {state}" if state else "") + ")")
                if prog["cur"] is not None and not state:
                    link.cell(prog["cur"], CELL_WAIT, "")       # 집기 전에 멈춘 칸은 처음부터 다시
                    prog["cur"], prog["step"] = None, None
                link.finish(STOPPED, f"{e}: {sum(prog['done'])} / {len(jobs)}개 놓고 멈춤"
                            + (f" ({prog['cur'] + 1}번 칸 {state})" if state else "")
                            + ". [시작]을 누르면 이어서 합니다")
                link.update(resume=resume_point())
                if not use_hmi:
                    break
                log.info("HMI [시작]을 누르면 이어서 합니다 (끝내려면 Ctrl+C)")

    except KeyboardInterrupt:
        log.info("Program Stopped")
    finally:
        try:
            if use_hmi and wait_hmi:
                log.info("끝. HMI 에 결과를 계속 보여 줌 (Ctrl+C 로 종료)")
                while True:                         # 완료 뒤에도 수동 조작(홈·그리퍼·재고 측정)은 받음
                    link.serve_controls(manual)
                    time.sleep(0.2)
        except KeyboardInterrupt:
            pass
        link.close()
        node.destroy_node()
        rclpy.shutdown()

if __name__ == "__main__":
    main()
