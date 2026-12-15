# 20261214_195545_scr_flatten 실패 해석 (2026-12-14)

- 결과: scraper_pick 은 run end result=ok 이지만 평탄화는 안 함 ("윗면 재기 실패 (rc=1, 유효 점 0) → 쓸기 안 함"), 스크래퍼 반납 완료.
- 원인: 하위 노드 surface_probe (로그 20261214_195640_s04_surf) 가 시작 직후 입력 검사에서 종료.
  - surface_probe.py:145 `if any(x < 370 or x > 660 for x in xs)` → 범위 370~660.
  - 커밋 f180937 이 점 측정에 양 끝 flat_far_x 654, flat_end_x 361 을 항상 넣음 → 361 < 370 이라 거부.
  - 로봇은 측정 하강 전에 멈춤: samples.csv 는 헤더만 있고 points 는 비어 있음. 힘 이벤트 없음.
- 그 밖에 정상 확인: TCP F1_V5_TCP 275.3, F1_V5_W 1.206 kg 등록, 집기 (572.2,−220,7.5), 시작점 (620,−119.5,21.2) 도착, 측정 높이 26.2, 반납.
- 근거: events.log 19:56:40~19:56:43, s04_surf/run.json result.
- pytest 57 passed 인데 못 잡은 이유: 테스트가 측정점 목록과 surface_probe 하한 검사를 함께 확인하지 않음.
