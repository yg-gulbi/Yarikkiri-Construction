# 해석: "이동 명령이 실행되지 않음 (1/3)"과 두산 알람 대조 — 2026-12-15 작성
원본: ~/.ros/log/ros2_control_node_60769_1797321678988.log (bringup 컨트롤러 로그)
- 경고 문구는 scraper_pick.py line() 가 낸 것 (movel 은 0=성공 반환, 두산이 거부한 것 아님)
- 같은 시각 두산 OnLogAlarm level 1(정보) index 3205 "Change singularity region status(Outside -> Inside), Singularity handling mode(1)"
  17:04:21 (620 으로 수평 이동 중), 17:04:23 재전송 직후, 17:04:49 (Z130 올림 중), 17:04:50 재전송 직후. 3206(Inside -> Outside)은 거치대 쪽으로 벗어날 때
- 이 로그 파일 전체 3205 기록 14건. 경고 11건(12-14~15)은 모두 목표 (620, -119.5, 130), 정지 오차 1.1~1.3 mm, 모두 1/3에서 회복
- 판단: 시작점 위 자세가 두산 특이점 영역 안 → 두산 특이점 처리가 경로·정지를 조금 바꿔 약 1 mm 모자라게 섬 (추정, mode(1)의 뜻은 미확인: DSR_ROBOT2 상수로는 1 = DR_TASK_STOP)
- 별건: 17:05:50~17:07:02 우리 로그가 없는 동안 set_robot_mode → movej → movel/amovel 반복, 1903(level 2) "TASK_MOTION_w_COMPLIANCE_CONTROL rejected eConfigTaskComplianceControlOff" 6건 → 다른 프로그램이 로봇을 쓴 기록으로 보임 (확인 필요)
