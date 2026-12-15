# 6단계 0: 저장된 윗면 로그로 계획만 계산 (로봇 없음)

- 코드: feat/part1-flatten a2c01ff, params.py 기본값 (robust, flat_wall_top_z 31.2, flat_drag_mm 2.0)
- 스크립트: plan0.py (summarize_surface → make_plan → plan_lines/approval_lines)
- out.txt: 20261213_175252_s04_surf → 유효 2점 (어제 user_stop 로그). 계획 1번만 나옴 → 입력으로 부적합
- out_174300.txt: 20261213_174300_s04_surf (27점, 어제 마지막 쓸기 전 상태)
  - 쓸기 전 σ 3.05 (7.20~16.46), T 11.01, Tw 10.93
  - robust: 출발 ot_점T, 1500번 중 49번 채택, J 0.649, 쓸기 8번, 날 z 12.93~14.01
  - 예상 σ: 이상 모델 0.00, 12가지 가정 평균 0.49, 가장 나쁨 1.40 mm, 잃는 양 평균 6 mm²
  - 계산 4.9 s
- 판정: 통과 (예외 없이 계획·승인 화면 출력, 예상 범위 출력)
- 주의: 계획의 load_cap 213 mm² 는 flat_wall_top_z 31.2 기준. 4단계 실측 벽 높이 20 mm(땅 기준) → 땅이 BASE z 0 이면 벽 윗면 z ≈ 20 으로 31.2 보다 11 낮음 → 상한·넘침 예상이 달라짐. 사용자 확인 대기
- 2단계 flat_surf_dir 후보: 174300 은 그 뒤 쓸기(174948 drag)를 했으므로 지금 자갈 상태와 다름. 2단계는 승인에서 Ctrl+C 하므로 사용 가능
