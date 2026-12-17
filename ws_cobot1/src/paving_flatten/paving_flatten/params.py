"""scraper_pick 과 평탄화 도구(live_view, offset_report, flatten_steps)가 같이 쓰는 설정값 (ROS 없이 import 가능).

ros2 run paving_flatten scraper_pick --ros-args -p <이름>:=<값> 으로 바꾼다. 설정별 근거는 docs/parts/flatten/실행_환경.md.
2026-12-13 정리: scraper_pick.py 에서 옮김. 옛 고정 높이 3번 쓸기 설정(flat_plan, flat_fixed_z, flat_rel, flat_offset, flat_segments) 삭제.
"""

PARAMS = {
    "mode": "flatten",       # flatten | test | return (쥐고 있는 스크래퍼를 지금 위치에서 반납만)
    "pick_x": 572.2, "pick_y": -220.0, "pick_z": 7.50,        # 스크래퍼 V5 받침 실기 보정 (사용자 2026-12-14): 맵 (582, −222, 7.5) 에서 x −9.8, y +2. z 는 TCP +8 정정(275.3) 뒤 맵 값 7.5 (정정 전 TCP 267.3 에서 15.5).
                             # 맵: 작업맵 X480 정정본 tool_docks.scraper (main f1aef7d).
                             # pick_z 7.5 = 받침 밑면 z 0 가정에서 꽂힌 날끝 높이. 실물 받침 위치·BASE z 미측정 → 티칭으로 확인
                             # 옛 테이프 스크래퍼(FLAT PLATE) 티칭값: 504.96, −226.99, 7.50 (2026-12-12)
    "tool": "scraper",       # scraper | roller. roller 면 시작할 때 pick_xyz·tcp·툴 무게를 아래 roller_* 로 바꿈 (scraper_pick.apply_tool)
    "roller_pick_x": 508.2, "roller_pick_y": -201.0, "roller_pick_z": 8.0,   # 롤러 V6 받침 실기 확인 (사용자 2026-12-14): 맵 (517, −203, 8) + (−8.8, +2), z 는 TCP +8 정정 뒤 맵 값.
                             # 스크래퍼 보정 (−9.8, +2, +8) 과 x 만 1 차 → 맵 회전 없음, 전체 평행이동 (logs/flatten/20261214_v5_tool_values/roller_pick.log)
    "roller_tcp_name": "F1_ROLL_TCP",
    "roller_tcp_pos": [0.0, 0.0, 315.3, 0.0, 0.0, 0.0],   # 바퀴 바닥 = 닫힌 손끝 233.5 − 1.21 + 75 + 실기 정정 8 (V5 와 같은 그리퍼 오차)
    "roller_tool_name": "F1_ROLL_W",
    "roller_tool_kg": 1.22,                               # 그리퍼 1.170 + 롤러 실측 0.050
    "roller_tool_cog": [6.962, 10.377, 50.951],           # 롤러 무게중심 바퀴 바닥 위 48.12 (부품 STL 부피 가중)
    "roller_start_x": 590.0, # 롤러 시작 x (사용자 2026-12-15). x 620 은 이동 높이 130 에서 팔꿈치 15° 로 특이점 옆 → 590 은 33°.
                             # x 590 바깥(먼 쪽)은 스크래퍼 점으로 잰다 (logs/flatten/20261215_singularity)
    "roller_clear_z": 50.0,  # 롤러를 들고 옆으로 옮기기 전 바퀴 바닥이 넘어야 할 z (받침 높이 42 + 8)
    "pick_a": 171.80, "pick_b": 179.02, "pick_c": 82.32,    # V5: 옛 FLAT PLATE 티칭 자세(C 172.32)는 손가락이 X 로 닫힘 (실기 184421 사용자 확인) → 툴 z 로 −90° (C 82.32).
                             # V5 모델: 홈(패드 자리)이 손잡이 ±Y 면 = 날 폭 75 방향, 맵 grasp.closing_axis Y. 홈 맞춤은 실기 확인
    "approach_dz": 70.0,     # 접근 높이 = pick_z + approach_dz (77.5 ≤ travel_z). 여기서부터 수직으로 천천히 내려감
    "lift_dz": 70.0,         # 집은 뒤 들어 올리는 높이 (pick_z 기준, travel_z 보다 높으면 시작점 쪽에서 특이점)
    "travel_z": 130.0,       # 수평 이동 높이. V5(TCP 267.3) IK: x 660·620·572 와 받침 위 130 모두 해 있음 (logs/flatten/20261214_v5_ik). 롤러 받침 윗면 117 위로 지나감.
                             # 옛 긴 날(453.5)은 80 이 한계였음
                             # (가상 로봇 2026-12-12, 실제 좌표 기준 최대 z: 거치대 150+, x 600→118, 620→97, 640→59, 659→37)
    "move_vel": 200.0,       # 공구를 쥐고 이동 높이(travel_z)로 올림·수평 이동·내림 mm/s (60 → 100 → 200, 사용자 2026-12-16: 작업 안 할 때는 높여서 빠르게)
    "empty_vel": 250.0,      # 빈 그리퍼로 이동할 때 mm/s (집으러 갈 때·반납 후 올라갈 때)
    "down_vel": 10.0,        # 집으러 내려가기·들어 올리기·내려놓기·시작점 마지막 접근 mm/s
    "dock_slow_dz": 30.0,    # 받침에서 이 높이까지만 down_vel (공구가 받침·손가락에 물리는 구간), 그 위는 빠르게 (사용자 2026-12-16, 이전: 70 mm 모두 10 mm/s)
    "mode_settle": 1.0,      # 수동→자동 모드 전환 뒤 기다리는 시간 s (바로 movel 하면 무시됨)
    "grip_settle": 1.5,      # 그리퍼 열고 닫은 뒤 기다리는 시간 s
    "hold_time": 2.0,        # (test) 들어 올린 채 기다리는 시간 s
    "close_do": 1,           # 다무는 디지털 출력 번호 (DO1)
    "open_do": 3,            # 벌리는 디지털 출력 번호 (DO3: TP 에 설정한 벌림 폭)
    "repeat": 3,             # (test) 집기 → 들어 올림 → 내려놓기 반복 횟수
    "tcp_name": "F1_V5_TCP",        # 스크래퍼 V5 날끝, 플랜지 Z 275.3 (실기 정정, tcp_pos). 코드로 등록 (config/flatten.yaml plate)
    "tool_empty": "Tool Weight",    # 스크래퍼 안 쥠 (팀 공용 툴 무게)
    "tool_held": "F1_V5_W",         # 스크래퍼 V5 쥠 = 그리퍼(Tool Weight 1.170 kg, (7.26, 10.82, 41.71)) + V5 0.036 kg → 코드로 등록
    "register_tool_tcp": False,     # True: 시작할 때 tcp_name·tool_held 를 아래 값으로 등록 (값을 바꿨을 때만). False: 선택만, 컨트롤러에 없으면 그때 등록 (2026-12-14, F1_ 이름만)
    "tcp_pos": [0.0, 0.0, 275.3, 0.0, 0.0, 0.0],      # F1_V5_TCP, 플랜지 기준 mm·deg. 267.3(닫힌 손끝 233.5 + 33.8) → +8: 받침 z +8·시작점 날 낮음 (실기 2026-12-14)
    "tool_held_kg": 1.206,
    "tool_held_cog": [7.043, 10.497, 47.565],          # 합친 무게중심 mm (logs/flatten/20261214_v5_tool_values/combined.log)
    "tool_held_inertia": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "restore_tool_tcp": True,       # 끝날 때(정상·오류·Ctrl+C) 시작 때의 툴 무게·TCP 선택으로 되돌림
    "start_x": 620.0, "start_y": -119.5,   # V5 실기 (사용자 2026-12-14): −121.5 에서 y +2 (받침 보정 y +2 와 같은 방향). 이전: 평탄화 시작점. 맵 가운데 −118.9 에서 날 +Y 면이 왼쪽 블록에 닿아 −2.6 (실기 2026-12-12). x 659 위로는 z 37 까지만 가능해 수직 접근 불가
    "start_z": 21.2,         # 계획 자갈 윗면(스터드 6.2 + 10) + 5 mm. 실측 윗면은 약 12 → 공중 약 9 mm
    "flat_probe_z": 26.2,    # (flatten) 점 측정(surface_probe) 시작 높이. start_z 21.2 → +5 (사용자 2026-12-14). 측정 뒤 start_z 로 내려 쓸기
    "start_slow_dz": 15.0,   # (30 → 15, 2026-12-16) 시작점 위 이 높이부터 down_vel 로 내려감
    "action": "sweep",       # sweep | probe | surface (자갈 윗면 높이 재기, surface_probe) | roll (tool:=roller, roller_map 을 roll_args 로)
    "roll_args": "-p mode:=air",   # (roll) roller_map 인자. 예 "-p mode:=hold -p force_n:=1.0". 툴·TCP 는 이 노드가 선택해 둠
    "roll_force_max_n": 20.0,      # (roll) roller_map 힘 한계 N (스크래퍼 force_max_n 30 과 따로)
    "surface_args": '-p xs:="[610.0, 590.0, 545.0, 525.0]"',
    "flat_xs": [640.0, 630.0, 620.0, 610.0, 600.0, 590.0, 580.0, 570.0, 560.0, 550.0, 540.0, 530.0, 520.0, 510.0, 500.0, 490.0, 480.0, 470.0, 460.0, 450.0, 440.0, 430.0, 420.0, 410.0, 400.0, 390.0, 380.0, 370.0],   # (flatten) 윗면 재는 x, 10 mm 간격 28점. V5 IK: 옛 Fx 계단 구간의 q3 53.6~57.9° 가 x 643~660 으로 옮겨짐 → 650 뺌, 560·570 다시 넣음 (logs/flatten/20261214_v5_ik/run.log, 계단 원인은 가설)
    "flat_far_x": 652.0,     # (flatten) 쓸기 시작 x. 실제 먼 벽 ≈ 659.4. V5 날 반두께 (날끝 위 17~20 mm, 벽 윗면 높이) ≈ 4.5~4.8 → 틈 약 0.6~0.9. 사용자 2026-12-14 "양쪽 끝을 더 잘 가게" 652 → 654, 2026-12-15 먼 쪽 끝 점에서 벽에 닿아 654 → 652
    "flat_mid_x": 507.0,     # (flatten) 인도 가운데 x (실제 벽 354.6·659.4 의 가운데). 마무리 왕복 방향을 정할 때 먼 쪽/가까운 쪽 경계
    "flat_end_x": 361.0,     # (flatten) 가까운 쪽 끝 x. 실제 벽 ≈ 354.6 + 반두께 4.5~4.8 → 틈 약 1.6~1.9. 사용자 "양쪽 끝" 363 → 361 (check_start 하한 360)
                             # (맵 666.9) → 맵이 맞으면 벽 362.1 과 틈 2.9, 맵이 −7.5 어긋났으면 10.4. 두 경우 모두 안 닿는 값. IK: x 360 까지 해 있음
    "flat_surf_dir": "",     # (flatten) 이미 잰 윗면 로그 폴더(예 logs/flatten/20261213_155043_s04_surf). 주면 처음 재기를 건너뛰고 그 값으로 계획 (사용자 2026-12-13)
    "flat_roll_dir": "",     # (flatten) 롤러 3줄 로그 폴더. 주면 롤러 지도 + 스크래퍼 끝점으로 90°·길이 쓸기를 계획 (plan_roller, flatten_all 이 넘김)
    "roll_point_xs": [652.0, 635.0, 615.0, 595.0, 560.0, 380.0, 361.0],   # (flat_roll_dir) 스크래퍼로 재는 x. 560 은 롤러와 겹쳐 두 공구 높이 비교용
    "roller_sleeve_mm": 1.28, # 롤러 높이에서 빼는 값 = 고무 두께 1.0 (사용자 2026-12-15) + 스크래퍼보다 높게 잰 0.28 (사용자 2026-12-16, 겹침점 x 560 한 곳, 20261216_084836·085308)
    "flat_after": True,      # (flat_roll_dir) 쓸기 뒤 반납 전에 roll_point_xs 를 스크래퍼로 다시 잼 (롤러가 못 가는 양 끝 검증)
    "flat_pause": False,     # (flat_roll_dir) True: 쓸기마다 Enter 를 기다림
    "approve_plan": True,    # (flatten) 처음 잰 높이 지도와 쓸기 계획을 보여 주고 Enter 를 받은 뒤에만 쓴다 (Ctrl+C = 쓸지 않고 반납)
    "flat_plan_max": 6,      # (flatten) 계획 쓸기 최대 수
    "flat_plan_dz": 0.0,     # V5 첫 실기: 오프셋 전부 제거 (사용자 2026-12-14). 이전 2.0 — (flatten) 계획 쓸기 날 높이 = T + 이 값. 0.5 → 2.0 (이전 스크래퍼가 휘어 날이 약 2 mm 더 들어감. 원인 정정 사용자 2026-12-14)
    "flat_finish_dz": 0.0,   # 제거 (사용자 2026-12-14). 이전 2.0 — (flatten) 마무리 쓸기 날 높이 = T + 이 값. 0.0 → 2.0 (같은 이유)
    "flat_drag_mm": 0.0,     # 제거 (사용자 2026-12-14). 이전 2.0 — (flatten) 날이 지령보다 더 들어가는 깊이 추정 (이전 스크래퍼 휨). 계획 모델은 실제 깎이는 높이를 날 높이 − 이 값으로 본다
    "flat_finish_n": 2,      # (flatten) 마무리 쓸기 횟수. 왕복: 첫 번째는 많은 쪽 → 적은 쪽, 그다음은 번갈아 반대 방향 (사용자 2026-12-13, 이전 한 방향)
    "flat_planner": "robust",  # (flatten) 계획 쓸기 방식. robust = 강건 지역 탐색 (사용자 2026-12-13 "가장 좋았던 알고리즘으로", E20, 이전 ot),
                             # ot = 토량곡선(1차원 최적 수송) + 한 번 상한, greedy = 이전 욕심쟁이
    "flat_robust_search": "anneal",  # (flatten) robust 탐색 방법. anneal = 담금질 (v2 최종과 같음, 사용자 2026-12-17), local = 이전 지역 탐색. gcc 없으면 자동으로 local
    "flat_anneal_iters": 1200000,  # (flatten) 담금질 횟수 (노트북에서 약 30~40초)
    "flat_anneal_max_s": 60.0,  # (flatten) 담금질 최대 시간 s. 넘으면 그때까지 가장 좋은 계획
    "flat_robust_iters": 3000, # (flatten) local 탐색 횟수: 4번 따로 출발해 750번씩 → 가장 좋은 것으로 2000번 더 (v2 최종)
    "flat_robust_max": 20,   # (flatten) robust 쓸기 최대 수 (10 → 20, v2 최종: 한 번에 조금씩 나눠 옮김)
    "flat_robust_lost": 0.02,  # (flatten) 점수에서 벽 밖으로 잃는 양 + 벽 윗면보다 높게 쏟는 양 1 mm² 의 벌점. 90° 쓸기(plan_y)도 같은 값 (v2 최종)
    "flat_robust_seed": 0,   # (flatten) robust 무작위 seed (같으면 같은 계획)
    "flat_wall_top_z": 21.2, # (flatten) 인도 레고 벽 윗면 z = 스터드 윗면 6.2 + 15 (사용자 2026-12-16, v2 최종). 이전 31.2 (6.2 + 25) 는 실제보다 10 높아 넘침을 막지 못함
    "flat_wall_margin": 1.0, # (flatten) 날 앞 더미 꼭대기를 벽 윗면보다 이만큼 낮게 (3 → 1: 벽이 낮아 3 이면 거의 못 옮김, v2 최종)
    "flat_repose_tan": 0.2,  # (flatten) 날 앞 더미 비탈 tan. 실제 각도가 아니라 2026-12-14 쓸기 전후 실측에 맞춘 값 (이전 0.7 은 가정, v2 최종). robust 는 0.2·0.35 둘 다 가정
    "flat_max_load": 0.0,    # (flatten) 한 번에 옮기는 양 상한 mm² 를 직접 줄 때 (0 = 벽 높이로 계산)
    "flat_finish_up": 0.0,   # 제거 (사용자 2026-12-14). 이전 1.0 — (flatten) 마무리 쓸기마다 날을 이만큼 더 높임: 1번째 T + flat_finish_dz, 2번째(돌아오는 쓸기) + 1.0 = T + 3 (사용자 2026-12-13)
    "flat_end_margin": 10.0, # (flatten) 벽 쪽으로 밀고 나가는 쓸기는 끝 x 를 벽 쪽 끝에서 이만큼 덜 가서 든다. 20 → 10 (사용자 2026-12-14 "양쪽 끝을 더 잘 가게")
                             # 벽 쪽 끝에서 출발하는 쓸기는 끝에 정확히 꽂는다 (사용자 2026-12-13)
    "sweep_z": [18.2],       # sweep 마다 날 높이 (절대 z). 18.2 = 자갈 윗면(16.2) 2 mm 위, 닿지 않음 (2026-12-12 사용자)
    "sweep_far_x": 652.0,    # sweep 전 start_z 높이 그대로 +X 로 이 x 까지 가서 인도 먼 쪽 끝에 붙임 (≤ start_x 면 안 함). flatten 에서는 flat_far_x 로 덮어씀
                             # x 620 위로는 z 80 에서 수직으로 못 내려가서(특이점) 낮은 높이에서 수평으로 간다. 손으로 놓았던 끝 x 658.8~660
    "sweep_end_x": 520.0,    # sweep 끝 x (당기는 길이 = 시작 x − 끝 x)
    "floor_z": 6.2,          # 스터드 윗면 z
    "floor_margin": 2.0,     # sweep 은 floor_z + floor_margin (8.2) 아래로 내려가지 않음
    # 4단계 깊이 시험: 실측 자갈 윗면 z ≈ 11.3~12.7 (surface_probe 2026-12-12) 기준. 깊이 10.2/11.2 → z 11.0/10.0 (윗면 1~2 mm 아래)
    "drag_args": '-p floor_z:=6.2 -p max_depth_mm:=11.3 -p length_mm:=100.0 -p depths:="[0.0, 10.2, 11.2, 10.2, 11.2, 10.2, 11.2]"',
    "pause_at_start": True,  # 시작점에서 멈추고 Enter 를 기다림 (날 양옆 벽 틈 확인, Ctrl+C 면 중단)
    "interactive": False,    # (기본, 사용자 2026-12-16) Enter 를 하나도 기다리지 않음 (시작점 확인·계획 승인·반납 전 확인 생략, 로그에 "자동"으로 남김). 중단은 SIGINT(Ctrl+C) 그대로
    "force_max_n": 30.0,     # 하위 노드(surface_probe·drag_probe) 힘 한계 N. 20 → 30 (사용자 2026-12-14: V5 는 탄성 없어 힘이 바로 오름, 거짓 정지 줄임). config force.limit_n 30 과 같음
    "run_drag": True,        # False 면 시작점에 두고 drag_probe 없이 반납 단계로
    "return_scraper": True,
    "log_root": "~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten",
}

# 롤러가 로봇 쪽으로 5 mm/s 로 움직일 때 안 닿아도 읽히는 힘 N [x, N]. 공중 3번(20261215_195710, 20261216_074944 1·2회) 10 mm 평균.
# x 450 아래는 오늘 값이 모래에 부딪혀 어제 값 + 0.1(세 번 평균과 어제의 차). 아침 첫 실행은 이보다 약 0.6 N 컸음
ROLL_FAKE_FZ = [[560.0, 1.62], [550.0, 1.61], [540.0, 1.58], [530.0, 1.57], [520.0, 1.43], [510.0, 1.33], [500.0, 1.28], [490.0, 1.34],
                [480.0, 1.36], [470.0, 1.42], [460.0, 1.45], [450.0, 1.35], [440.0, 1.34], [430.0, 1.21], [420.0, 1.21], [410.0, 1.21], [400.0, 1.26]]
