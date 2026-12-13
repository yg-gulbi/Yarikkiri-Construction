# 해석: 7단계 지도 당기기 1회차, 시작 직후 중단 (2026-12-13, Claude)

- drag_probe가 시작 3초 뒤 "툴/TCP 불일치: 현재 툴 None"으로 끝났다(rc=1). 로봇은 움직이지 않았다. scraper_pick이 스크래퍼를 반납했다.
- scraper_pick은 10:49:50에 'Sk Weight'를 정상으로 선택했다. 그래서 실제 불일치가 아니라 get_current_tool 읽기 실패(응답 없음 또는 success=false)로 본다. TCP는 정상으로 읽혔다.
- 조치: robot.check_tool_tcp에서 None이면 0.5 s 쉬고 3회까지 다시 읽는다. 끝까지 None이면 "읽기 실패"로 따로 알린다.
