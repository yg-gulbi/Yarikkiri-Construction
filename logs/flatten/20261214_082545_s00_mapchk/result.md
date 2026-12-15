# 20261214_082545_s00_mapchk 결과 (MAP-XY-01, 1회차)

- 판정: 실행 안 됨 (시작 전 툴/TCP 검사에서 멈춤, 로봇 움직임 없음)
- 원인: 펜던트 TCP가 'FLAT PLATE'로 되어 있었음. map_check는 빈 그리퍼 기준인 'GripperDA_v1' + 'Tool Weight'를 요구함
- 해석: 안전 검사가 의도대로 동작함. 코드 문제 아님
- 조치: 펜던트에서 TCP를 GripperDA_v1로 바꾸고 다시 실행
- 참고: 이 PC는 저장소가 ~/ws_cobot_pjt/c-1_flat 이라 MAP_DEFAULT(map_check.py:28) 경로에 맵이 없음 → -p map_path:=... 로 넘겨 실행
