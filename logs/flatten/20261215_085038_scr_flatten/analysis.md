# 해석: 20261215_085038_scr_flatten (+ 20261215_085130_s04_drag) — 2026-12-15 작성

## 현상
- 실행 명령(run.json): scraper_pick -p tool:=roller -p action:=roll -p roll_args:="-p mode:=hold -p force_n:=1.0" -p start_z:=31.2
- 기대: 롤러 집기 → 시작점 → roller_map(s05_roll) 실행
- 실제: 롤러 집기·시작점(620, -119.5, 31.2)까지 정상 → **drag_probe(s04_drag)** 가 실행됨 → rc=1
- s04_drag/events.log: "툴/TCP 불일치: 현재 툴 'F1_ROLL_W', TCP 'F1_ROLL_TCP' — 필요 툴 'F1_V5_W', TCP 'F1_V5_TCP'" → 움직이기 전 거부 (samples.csv 헤더만)
- 이후 반납(put_back) 정상, 결과 "ok"로 기록됨 (drag rc=1 인데도 ok)

## 원인
- 설치본 ws_cobot1/install/.../scraper_pick.py 수정시각 2026-12-14 21:41
- action:=roll 분기를 넣은 커밋 cd8a84e 는 2026-12-15 08:45 → **커밋 후 colcon build 를 안 해서 옛 코드가 실행됨**
- 옛 코드 experiment() 에는 roll 분기가 없어 else → drag_probe(drag_args) 로 떨어짐. 알 수 없는 action 도 check_start 에서 거부하지 않음.
- drag_probe 는 스크래퍼(F1_V5) 툴/TCP 를 요구 → 롤러 툴이라 안전하게 거부.

## 근거 계산
- grep -c 'action == "roll"': install 0, src 1

## 부수 관찰
- 08:51:33 "이동 명령이 실행되지 않음 (1/3)" 후 재전송으로 정상 진행 (Z 129.3 → 130.0)
- ros2_control_node: FIFO RT 스케줄링 권한 없음, 활성화 시 1회 overrun 151 ms (기동 시점, 실행과 무관)

## 조치
- cd ws_cobot1 && colcon build --packages-select paving_flatten 후 같은 명령 재실행
