# 힘 값 끊김 원인 규명 (2026-12-13, 1차)

자료: logs/flatten/*_s04_surf, *_s04_drag 의 samples.csv (36 실행) · ping_server.log · rt_latency(_10s).csv/txt · slow_calls.txt
스크립트: gap_stats.py → gap_stats.txt, gap_rate.py → gap_rate.txt, rt_latency.py (읽기 전용 서비스만 호출)

## 1. 기존 로그 (같은 점·phase 안 샘플 간격)
- 정상 간격 중앙 13~29 ms. >0.5 s 끊김이 실행마다 수십 번, 최대 약 3.1 s (그 이상 없음).
- 길이가 0.5~0.6 s, 1.0~1.1 s 에 몰림 = 우리 쪽 대기 제한(read 0.5 s, check_motion 1.0 s)과 같음 → 응답이 늦으면 제한만큼 기다린 뒤 버리고 다시 부르는 구조.
- phase 별 >0.5 s 빈도(/분): 움직이는 구간(down 9.7, drag 7.2, return 7.0) > 정지 읽기(base 1.8, after 0.6). 단 정지 구간은 check_motion 을 안 부름.

## 2. 네트워크
- 이 PC 는 Wi-Fi(wlo1, DT_Campus_A, ch 116, 신호 −45 dBm)로 연결. 로봇 드라이버는 이 PC 에 없음 (디스커버리 서버 172.24.0.136 경유).
- ping 150회(30 s): 손실 0, 왕복 평균 78 ms, 최대 219 ms, 100 ms 초과 39회(26%). 유선 LAN 이면 보통 1 ms 안팎.
- Wi-Fi 절전 켜짐: /etc/NetworkManager/conf.d/default-wifi-powersave-on.conf wifi.powersave = 3.

## 3. 서비스 응답 시간 직접 측정 (로봇 정지, 대기 제한 5 s)
| 서비스 | 호출 | 실패 | 중앙 | p99 | 최대 | >0.5 s | >1 s |
|---|---|---|---|---|---|---|---|
| read_data_rt | 5500 | 0 | 14 ms | 57 ms | 2416 ms | 11 | 10 |
| check_motion | 5500 | 0 | 15 ms | 43 ms | 2662 ms | 4 | 4 |
- 응답은 사라지지 않고 **늦게 온다** (3.5분에 0.3 s 넘는 것 20번, 0.3~2.7 s 고르게 퍼짐, 간격 불규칙 1~36 s).
- 로봇이 정지해 있어도 생긴다 → 로봇 동작·쓸기 부하는 원인이 아님.

## 해석
- 가장 맞는 설명: Wi-Fi 에서 UDP 패킷이 가끔 빠짐 → DDS(Fast DDS) 신뢰성 재전송이 다음 heartbeat(기본 주기 약 3 s)까지 기다렸다가 다시 보냄 → 응답이 0~3 s 늦음. 최대가 약 3 s 에서 끊기고 그 안에서 고르게 퍼진 모양이 이 설명과 맞는다. (heartbeat 3 s 는 Fast DDS 기본값으로 알고 있으나 이 설치에서 직접 확인하지 않음)
- 우리 코드는 0.5/1.0 s 제한으로 늦은 응답을 버리고 다시 부르므로, 끊김이 0.5·1.0 s 단위로 보였다. 그동안 move_line 은 로봇 쪽에서 계속 실행됐다.
- ping 손실이 0 인데 DDS 는 늦는 이유: read_data_rt 응답은 크다(관절·토크 배열 다수) → IP 조각으로 나뉘어 하나만 빠져도 전체가 버려짐 (확인 안 됨).

## 확인 안 된 것 / 다음 시험
1. 로봇 컨트롤러 PC 가 유선인지 Wi-Fi 인지 (사용자 확인)
2. Wi-Fi 절전 끄고 같은 3.5분 측정 → 늦은 응답 수 비교
3. 가능하면 이 PC 를 유선으로 연결하거나, 측정 노드를 컨트롤러 PC 에서 실행해 같은 측정
