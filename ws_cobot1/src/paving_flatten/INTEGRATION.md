# 평탄화(파트1) 통합 안내

HMI·관제 통합 담당자가 읽는 문서입니다. 브랜치는 **`feat/part1-flatten-v2-scraper-integration-final`**(스크래퍼 V5판 최종, 2026-12-16)이고, 쓸기 계획은 담금질(`anneal`)을 씁니다. 같은 이름에서 `-final` 대신 `-fix`, `-anneal`이 붙거나 아무것도 없는 브랜치는 이전 판입니다. 2026-12-14판(`5ebd67e`)을 이미 옮겨 쓰고 있다면 7장의 변경점을 반영합니다. 이전 1차안(옛 테이프 스크래퍼)은 `feat/part1-flatten-integration`에 그대로 있습니다.

- 이 브랜치는 main에서 갈라졌고, 평탄화를 실행하는 데 필요한 코드만 담았습니다.
- 원본은 `feat/part1-flatten-v2-scraper`이고, 시험·분석 도구와 실기 기록은 그쪽에 있습니다. 기준은 main `f1aef7d`(작업맵 X480)입니다.

평탄화는 **`scraper_pick` 노드 하나**를 실행하면 끝까지 돕니다. 측정 노드와 쓸기 노드는 `scraper_pick`이 하위 프로세스로 직접 실행하므로 따로 띄우지 않습니다.

## 1. 실행

```bash
source <ws_dsr>/install/setup.bash          # 먼저 (안 하면 dsr_msgs2 import 실패)
source ws_cobot1/install/setup.bash
ros2 run paving_flatten scraper_pick --ros-args -p action:=flatten -p interactive:=false
```

- 기본값이 `interactive:=false`라서 Enter를 한 번도 기다리지 않습니다(2026-12-16 변경). 직접 확인하며 실행하려면 `interactive:=true`를 줍니다. 생략되는 확인은 세 가지이고, 로그에는 "자동"으로 남습니다.
  - 시작점 확인
  - 쓸기 계획 승인
  - 반납 전 쥠 확인
- 쓸기 계획 승인은 호출하는 쪽(HMI)의 책임입니다.

## 2. 흐름 (실기 약 20~23분)

받침에서 스크래퍼 집기 → 30점 높이 측정(x 652~362, 양 끝 포함) → 쓸기 계획 → 쓸기 → 다시 측정 → 받침에 반납

## 3. 실행 전 조건

- 로봇 bringup이 같은 PC에서 돌고 있을 것
- 그리퍼가 비어 있을 것
- 스크래퍼가 받침에 놓여 있을 것
- 스크래퍼 V5가 받침 (572.2, −220)에 꽂혀 있을 것 (작업맵 X480 위치에서 x −9.8, y +2, 실기 확인 2026-12-14)
- 펜던트에서 툴 무게 `Tool Weight`, TCP `GripperDA_v1`(Z 280)이 선택돼 있을 것 (팀 공용 그대로). 코드는 **툴·TCP를 등록하거나 바꾸지 않고** 시작할 때 확인만 하며, 다르면 움직이지 않고 `error`로 끝납니다.
- 좌표 설정값은 모두 스크래퍼 V5 날끝 기준이고, 로봇에 보낼 때 `tool_frame.py`가 `GripperDA_v1` 자세로 환산합니다 (공구 축으로 −4.7 mm = 275.3 − 280).
- 롤러 V6 집기 시험만 하려면 `-p mode:=test -p tool:=roller` (평탄화 흐름은 스크래퍼만 씁니다)

## 4. 중단

- 프로세스에 **SIGINT**를 보냅니다(Ctrl+C와 같습니다). 쓸지 않고 스크래퍼를 반납한 뒤 끝납니다.
- 반납하는 도중에 SIGINT를 한 번 더 보내면 그 자리에서 멈춥니다. 이 경우 스크래퍼는 펜던트로 회수합니다.

## 5. 결과

- 종료 코드로는 성공과 실패를 구분할 수 없습니다. 설정 오류로 시작을 거부할 때만 `2`이고, 그 밖에는 항상 `0`입니다.
- 결과는 `<log_root>/<시각>_scr_flatten/run.json`의 `result` 값으로 판단합니다.

| `result` | 의미 |
|---|---|
| `ok` | 정상 완료 |
| `user_stop_returned` | 중단되었거나 쓸기 계획을 거부함, 스크래퍼는 반납함 |
| `user_stop` | 중단됨, 반납하지 못함 → 펜던트로 회수 |
| `error: 윗면 재기 실패…` / `error: 쓸기 실패…` / `error: 쓸기 뒤 다시 재기 실패…` | 평탄화 실패, 스크래퍼는 반납함 (2026-12-16 이전에는 `ok` 로 남았음) |
| 그 밖의 `error: ...` | 오류로 정지 |

- `run.json`의 `flatten` 항목:
  - `before`, `after`: 쓸기 전후 높이(평균·σ·범위)
  - `plan`: 쓸기 계획
  - `drag_rc`, `after_rc`: 쓸기·다시 재기 종료 코드 (0 = 정상)
  - `drag_dir`: 하위 측정 로그 경로
- `events.log`: 진행 중 기록이 시각과 함께 한 줄씩 쌓입니다.
- `log_root` 기본값은 `~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten`입니다. 다른 곳에 쓰려면 `-p log_root:=<경로>`를 줍니다.

## 6. 코드 (`paving_flatten/`)

| 파일 | 역할 | 통합 쪽에서 쓰는 방식 |
|---|---|---|
| `scraper_pick.py` | **진입점.** 집기 → 측정 → 계획 → 쓸기 → 재측정 → 반납 | 이것만 실행 |
| `params.py` | `scraper_pick`의 기본 설정값(집는 위치, 쓸기 범위, `interactive` 등) | 바꿀 때 `-p 이름:=값` |
| `surface_probe.py` | 높이 측정 노드 | `scraper_pick`이 하위 프로세스로 실행 |
| `drag_probe.py` | 쓸기 노드 | `scraper_pick`이 하위 프로세스로 실행 |
| `drag_analysis.py` | 쓸기 중 힘 기록 분석 | `drag_probe`가 불러 씀 |
| `flatten_steps.py` | 측정값 요약과 쓸기 계획 | `scraper_pick`이 불러 씀 |
| `plan_sweep.py` | 쓸기 계획 계산 | `scraper_pick`이 불러 씀 |
| `anneal.py`, `anneal.c` | 담금질 계획 탐색 (C 계산 부분) | `plan_sweep`이 불러 씀. 두 파일을 같은 폴더에 둠 |
| `rl_plan.py`, `rl_policy.npz` | 강화학습 정책으로 계획 (numpy만 사용) | `plan_sweep`이 불러 씀. 두 파일을 같은 폴더에 둠 |
| `sweep_model.py` | 쓸기 결과 예측 모델 | 계획에서 불러 씀 |
| `surface_report.py` | 높이 측정값 정리 | 계획·측정 노드가 불러 씀 |
| `robot.py` | 두산 서비스 호출 | 하위 노드가 불러 씀 |
| `tool_frame.py` | 날끝 좌표 ↔ `GripperDA_v1` 자세 환산, 툴·TCP 확인 | `scraper_pick`·하위 노드가 불러 씀 |
| `core.py` | 힘 계산 | 하위 노드가 불러 씀 |
| `run_log.py` | 로그 기록(`run.json`, `events.log`) | 결과를 확인할 때 읽음 |
| `../config/flatten.yaml` | 작업 영역, 툴·TCP 이름, 힘 한계 | 하위 노드가 읽음 |

- 등록된 실행 노드는 `scraper_pick`, `surface_probe`, `drag_probe` 세 개입니다. 뒤의 둘은 `scraper_pick`이 실행합니다.
- 시험과 분석에 쓰는 노드는 이 브랜치에 넣지 않았습니다(`map_check`, `roller_map`, `offset_report`, `diag_check` 등).
- 테스트: `python3 -m pytest -q src/paving_flatten/test`

## 7. 2026-12-14판(`5ebd67e`)에서 바뀐 점

코드를 다른 패키지로 옮겨 적어 쓰는 경우 아래 항목을 반영합니다. 전체 차이는 `git diff 5ebd67e -- ws_cobot1/src/paving_flatten` 으로 봅니다. 
**실기 확인 범위 (2026-12-16):** 담금질로 3번 끝까지 돌렸습니다. 높이 편차 σ(30점)는 4.25 → 1.75, 5.84 → 1.42, 6.10 → 1.96 mm이고 쓸기 힘은 최대 7.5 N입니다. 1.75와 1.96에는 잘못 잰 것으로 보이는 점이 하나씩 들어 있습니다. 그 뒤에 넣은 **튀는 점 다시 재기**와 **쓸 때 양 끝 1 mm 더**는 시험만 통과했고 실기 확인 전입니다.

높이는 V5 날끝(플랜지에서 275.3 mm) 기준입니다. `GripperDA_v1` 기준 좌표로 쓰는 코드에는 z 숫자를 그대로 복사하지 말고 "스터드 윗면 + 값"으로 옮깁니다.

**툴·TCP:** 이전에는 `F1_V5_TCP`·`F1_V5_W`를 등록하고 전환했지만, 지금은 팀 공용 `GripperDA_v1`·`Tool Weight`를 그대로 씁니다 (`tool_frame.py`).

**꼭 반영할 것 (모래가 벽을 넘음, 날이 벽에 너무 붙음)**

| 항목 | 이전 | 지금 | 위치 |
|---|---|---|---|
| 벽 윗면 `flat_wall_top_z` | 스터드 윗면 + 25 (31.2) | 스터드 윗면 + 15 (21.2) | `params.py` |
| 벽 여유 `flat_wall_margin` | 3.0 | 1.0 | `params.py` |
| 더미 비탈 `flat_repose_tan` | 0.7 | 0.2 | `params.py` |
| 양 끝 x `flat_far_x` / `flat_end_x` | 654 / 361 | 652 / 362 | `params.py` |
| 쓸 때만 양 끝을 벽 쪽으로 더 `flat_end_extra_mm` | 없음 | 1 mm (653 / 361) | `params.py` |
| 계획 가정 `ROBUST_ENS` | (δ, η) 12가지, δ 1.0~2.5 | (δ, η, tan) 12가지, δ 0.5~1.5 | `plan_sweep.py` |
| 깎는 높이 후보 `ROBUST_CUTS` | 평균 + 0, 1 | 평균 + 0, 1, 2, 3, 4.5 | `plan_sweep.py` |
| 쓸기 최대 수 `flat_robust_max` | 10 | 20 | `params.py` |
| 탐색 횟수 `flat_robust_iters` | 1500 | 3000 (계산 약 20~30초) | `params.py` |
| 벽 밖으로 잃는 양 벌점 `flat_robust_lost` | 0.005 | 0.02 (쓸기 끝에 벽보다 높게 쏟는 양도 포함, `simulate(..., wall_top=...)`) | `params.py`, `plan_sweep.py`, `sweep_model.py` |
| 출발 계획 `one_by_one` | 없음 | 더미를 조금씩 덜어 내는 순서로 만든 출발 계획 추가 | `plan_sweep.py` |
| 탐색 방법 | 한 번 출발 | 4번 따로 출발 → 가장 좋은 것만 이어서 (나쁜 계획에 갇히는 것 방지) | `plan_sweep.py` |
| 한 번에 옮기는 양 `load_cap` | 0이 될 수 있음 (상한 없음으로 처리됨) | 최소 1 | `sweep_model.py` |

이 항목들은 서로 맞물려 있으니 한꺼번에 옮깁니다. `ROBUST_ENS` 값이 3개로 늘어 `robust_score`와 `flatten_steps.predict_ens`도 함께 바뀝니다.

**높이를 잘못 재는 것 막기 (`surface_probe.py`)**

| 항목 | 이전 | 지금 |
|---|---|---|
| 공중에서 천천히 변한 힘 `rise_n` | 공중 기준 +1 N이면 닿음 | 바로 위 1~4 mm보다 0.4 N 이상 커야 닿음 (+2 N이면 무조건) |
| 튀는 점 다시 재기 `recheck_mm` | 없음 | 다 잰 뒤 옆 점보다 5 mm 넘게 높은 점만 한 번 더 재고 낮은 값을 씀. 두 값은 `summary.json`의 `recheck`에 남음 |

`flat_near_mm`(앞 점 높이에서 빠르게 내려가기)을 옮겨 쓴다면 `rise_n`도 함께 옮깁니다. 올라온 직후 힘이 천천히 변해 모래 위에서 멈춘 적이 있습니다.

**쓸기 줄 y `start_y`:** −119.5 → −118.5 (날 끝 기준)

**쓸기 계획 방법: 담금질로 확정**

기본값 `anneal`을 그대로 쓰면 됩니다. 비교할 때만 `-p flat_robust_search:=<이름>`으로 바꿉니다. 측정, 승인, 쓸기, 반납은 모두 같고 쓸기 목록을 정하는 방법만 다릅니다.

| 이름 | 방법 | 새 지도 100개, 계획이 모르는 모래에서의 점수 J (낮을수록 좋음) |
|---|---|---|
| `anneal` (기본) | 담금질: 나빠진 변경도 가끔 받아들이며 고침 | 1.28 |
| `rl` | 강화학습으로 배운 정책이 쓸기를 하나씩 고름 (더 개발하지 않음) | 1.17 |
| `local` | 이전 방식: 점수가 낮아질 때만 남김 | 2.07 |

- 점수 식, 12가지 모래 가정, 쓸기 범위는 이전과 같습니다. J는 시뮬레이션 값입니다.
- `anneal`과 `rl`은 실행하는 PC에 `gcc`가 필요합니다. 처음 한 번 컴파일해 `~/.cache/paving_flatten`에 둡니다.
- `rl`은 끝 x, 벽 높이, 점수 계수, 모래 가정이 배울 때와 같아야 합니다. 이 값을 바꾸면 정책을 다시 배워야 합니다.
- 고른 방법을 못 쓰면 `rl` → `anneal` → `local` 순서로 넘어갑니다. 시작할 때 `쓸기 계획 방법: ...`으로 알리고, 실제로 쓴 방법은 `run.json`의 `flatten.plan.robust.search`에 남습니다.
- 계산 시간은 노트북에서 약 20~45초입니다. `anneal`과 `rl`은 60초가 지나면 그때까지 가장 좋은 계획을 씁니다 (`flat_anneal_max_s`).
- 옮겨 적을 때는 `anneal.py`, `anneal.c`, `rl_plan.py`, `rl_policy.npz`, `plan_sweep.py`를 함께 옮기고, `setup.py`의 `package_data`도 반영합니다.

**시간을 줄이는 것**

| 항목 | 이전 | 지금 | 위치 |
|---|---|---|---|
| 천천히 재기 시작하는 높이 `flat_near_mm` | 매번 26.2 | 둘째 점부터 앞 점 높이 + 10 mm. 시작부터 닿으면 26.2로 올라가 다시 잼. 공중 기준 +1 N 이면서 바로 위 1~4 mm 보다 0.4 N 클 때 닿음 (+2 N 이면 무조건) | `surface_probe.py` |
| 측정 점 사이 이동 | 40 mm/s | 100 mm/s | `surface_probe.py` |
| 쓸기 사이 이동 | 50 mm/s | 120 mm/s | `drag_probe.py` |
| 쥐고 이동 / 빈 그리퍼 이동 | 100 / 150 mm/s | 200 / 250 mm/s | `params.py` |
| 받침에서 천천히 움직이는 높이 `dock_slow_dz` | 70 mm 전부 | 30 mm | `scraper_pick.py` |

쓸기(10 mm/s), 측정 하강(1 mm/s), 날을 꽂는 속도는 그대로입니다.

**결과 기록:** 측정·쓸기·재측정이 실패하면 `result`가 `ok`가 아니라 `error: ...`로 남습니다 (5장).

## 8. 문의

평탄화 담당은 파트1입니다. 실행 환경과 실기 기록은 `docs/parts/flatten/`에 있습니다.
