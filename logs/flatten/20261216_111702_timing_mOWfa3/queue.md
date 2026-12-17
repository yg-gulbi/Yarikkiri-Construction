# V5 스크래퍼 쓸기 사이 공중 이동 시간

2026-12-16 · 20261216_111702_timing_mOWfa3 · 5991c98 · 로봇 미구동, 오프라인 비교

실행 폴더 /home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3

## 1. 현상 및 발견 경위

12월 14일 20시 48분에 시작한 V5 실험은 총 1,345.856초였다. [전체 기록](/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/20261214_204853_scr_flatten/run.json) 안에 각 하위 노드의 시작과 종료 시각이 들어오는지, 전후 높이와 쓸기 위치가 일치하는지 확인했다. 원본 실기의 커밋 정보는 비어 있다. 당시 10회 쓸기와 5991c98로 새로 구한 20회 쓸기는 구별한다.

| 실기 단계 | 초 | 근거 |
|---|---:|---|
| 최초 측정 |470.737|[30점](/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/20261214_205011_s04_surf/run.json)|
| 쓸기 10회 |201.050|[구간 전체](/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/20261214_205925_s04_drag/run.json)|
| 재측정 |479.700|[30점](/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/20261214_210255_s04_surf/run.json)|
| 나머지 |194.369|집기, 반납, 승인, 계획, 단계 전환 등|
| 합계 |1345.856|전후 측정 비율 70.62%|

## 2. 근본 원인 분석

[계획 비용 함수](https://github.com/yg-gulbi/c-1/blob/5991c98/ws_cobot1/src/paving_flatten/paving_flatten/plan_sweep.py#L221-L234)는 자갈을 쓸며 이동하는 시간과 횟수별 고정 시간을 반영한다. 직전 쓸기 끝에서 다음 시작점까지의 거리는 반영하지 않는다. [실행 코드](https://github.com/yg-gulbi/c-1/blob/5991c98/ws_cobot1/src/paving_flatten/paving_flatten/drag_probe.py#L227-L261)는 다음 출발 X로 바로 움직이므로 공중 이동량은 순서에 따라 달라진다. 매번 X620으로 돌아오지는 않는다.

## 3. 비교 조건과 선택 이유

[작업 전 높이 30점](/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/20261214_205011_s04_surf/summary.json)을 그대로 넣었다. 원래 양 끝은 X361과 654 mm다. 5991c98에서는 쓸기 위치를 X362~652 mm로 제한한다. 초기값 0, 후보 3,000회, 벽 상단 21.2 mm, 최대 20회로 실행한 계획기에서 20개가 나왔다. 실기 노드가 아닌 순수 계산 함수만 썼다.

- 첫 쓸기와 마지막 쓸기, 각 쓸기의 방향·두 끝점·절삭 높이·횟수는 고정했다.
- 모델이 통과하거나 재료를 쌓아 높이를 바꾼 X 범위를 구했다. 서로 겹치거나 간격이 10 mm 이내면 원래 순서를 유지했다. 10 mm는 이번 비교에 사용한 가정이며 실제 간섭 여유를 보장하지 않는다.
- 동적 계획법으로 19번의 수평 이동 시간 합이 짧은 순서를 찾았다. 기존 이동 범위 8~185 mm를 유지했다. 범위를 풀면 1,180 mm까지 줄지만 1 mm와 234 mm 이동이 새로 생겨 본 비교에서 제외했다.
- 각 구간은 정지 상태에서 시작해 정지한다고 가정했다. 거리 d가 50 mm 이하면 2√(d/50)초, 길면 d/50+1초로 추정했다. 속도 50 mm/s, 가속도 50 mm/s²를 적용했다. 제어기 지연·저크 등은 미반영이다.

## 4. 전후 정량 결과 및 교훈

| 비교 | 기존 계획 | 순서 조정안 |
|---|---:|---:|
| 쓸기 횟수 |20|20|
| 공중 X 이동 19개 합 |1,736 mm|1,286 mm|
| X 이동 이상 시간 |52.768초|43.530초|
| 수평 구간 최대 거리 |185 mm|180 mm|

기존 순서 1~20을 1 → 3 → 4 → 2 → 7 → 8 → 6 → 9 → 11 → 10 → 12 → 13 → 14 → 15 → 16 → 17 → 5 → 18 → 19 → 20 순으로 비교했다. 450 mm(25.92%), 약 9.24초 차이다. 위 수치는 쓸기와 쓸기 사이의 수평 이동만을 뜻한다. 기본 모델과 계획기의 12개 조건 모두 1 mm 간격 305칸의 최종 높이가 동일했고 재료 손실 차이의 절댓값은 최대 2.85×10⁻¹⁴ mm² 미만이다. 물리적으로 같은 결과인지는 미검증이다.

[힘 기준 수집](https://github.com/yg-gulbi/c-1/blob/5991c98/ws_cobot1/src/paving_flatten/paving_flatten/drag_probe.py#L160-L177)은 다음 출발 위치에서 직전 종료와 다음 시작에 두 번 발생한다. 20회면 경계 19개, 한 번에 기본 1초다. 연속 측정의 표본 수와 하중 안정성, 센서 드리프트가 확인되기 전에는 공유하지 않는다. 이번 비교에서는 변경하거나 절감량에 포함하지 않았다. [공정 경계](https://github.com/yg-gulbi/c-1/blob/5991c98/ws_cobot1/src/paving_flatten/paving_flatten/scraper_pick.py#L390-L398)에서도 첫 쓸기 앞에 먼 끝으로 이동하고 마지막에는 출발점에 복귀한다. 공중 통과 여유 및 먼 쪽에서의 상승 제약을 별도로 검증해야 한다.

실기 비교 시 동일한 시작면에서 쓸기 사이 시간과 전체 시간, 작업 후 표준편차, 벽 넘침, 관절 토크 및 힘의 이상 여부를 함께 확인한다. 이 분석은 기존 기록과 모델에 한정되고 신규 센서 측정은 없다. 코드 및 원격 브랜치 변경 없음.

[실행 로그](/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/review.log) · [기존 계획](/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/replay.json) · [제약을 둔 비교](/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/bounded.json) · [이동 범위 제한 없는 비교](/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/route.json) · [재계산](/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/replay.py) · [순서 비교](/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/bounded.py)
