# 코드 정리 전후 비교 (2026-12-13)
- 사용자 "지금 내가 하는 거 단계에 맞춰서 정리" → params.py / flatten_steps.py / sweep_model.py 로 나눔, 옛 3번 쓸기·첫 구조 삭제.
- baseline_old.py: 정리 전 scraper_pick 계획 경로(409~488줄)를 그대로 옮겨 before.json 저장. compare_new.py: 정리 뒤 flatten_steps.make_plan 결과와 비교.
- 대상: 실측 윗면 로그 5개(155043, 161536, 113131, 113721, 172924) × 계획 robust/ot/greedy = 15개. 비교 항목 T, T_plan, drag_probe 인자 전체 문자열, 예상(z, σ, 잃음).
- 결과: 15/15 같음 (compare.txt). pytest 33 passed (옛 runner·sim 시험 5개 삭제, flatten_steps 시험 2개 추가). 노드 10개 import 정상.
- 발견(고치지 않음): robust 계획일 때 scraper_pick 의 "예상 결과 σ" 는 이상 모델(δ 2, η 1) 하나로 계산해 0.00 처럼 낙관적으로 나옴 (155043 robust 예상 σ 0.0). 12가지 가정 평균을 보여 주는 것이 맞음.

## 2차: 단계 함수 (사용자 "들기, 내려놓기, 측정, 계획쓸기, 기본쓸기", 기본쓸기 = 마무리 왕복)
- scraper_pick.main() → pick_up / measure / flatten(계획·승인·쓸기·재측정) / experiment / put_back 순서만. check_start 로 시작 전 검사 분리.
- plan_sweep: 기본쓸기(마무리 왕복)를 finish_sweeps 로 분리. robust 는 기본쓸기 0번 (검증 조건 그대로). 승인 화면에 계획쓸기 / 기본쓸기 묶음 표시.
- flow_compare.py: 가짜 로봇으로 커밋 f3db587 판과 새 판의 동작 기록 비교, 13가지 상황 모두 같음 (flow_compare.txt).
  처음 실행은 가짜 get_current_posx 형식 오류로 두 판 모두 이동 전에 멈춰 기록 0 → 고친 뒤 다시 돌림.
- 계획 결과 15개 다시 같음, pytest 33 passed.

## 3차: 남은 빈 곳 1·2·5 (사용자 "어", 2026-12-13)
- 1 `offset_report` 계획 방식 구분:
  - robust 면 바꿀 값 `flat_drag_mm` 하나, T = Tw (plan.T).
  - ot·greedy 는 그대로 (`flat_plan_dz` · `flat_finish_dz` · `flat_drag_mm`, T = 점 사다리꼴).
  - 계획 방식은 run.json `flatten.plan.planner` → 실행 때 바꾼 `flat_planner` → 없으면 ot.
    - 처음 판은 merged cfg 의 기본값 robust 를 옛 실행(125723)에 써서 knob 이 flat_drag_mm 로 잘못 나옴. 실행 기록 config 에는 바꾼 값만 있어서 생긴 문제 → 고침.
  - 함께 고침: 재측정이 힘 한계로 1점에서 멈춘 실행(142322 → 143720)이 최신이면 자동 선택이 IndexError (f3db587 판도 같음) → 닿은 점 < 3 인 재측정은 건너뜀.
  - `offset_compare.py` → `offset_compare.txt` / `.log`: 옛 실행 5개(113046·114457·120451·122201·125723)가 f3db587 판과 11/11 항목 같음.
    - robust 경로(125723 자료 + 가짜 plan.planner robust, flat_drag_mm 1.5): T 11.375 → Tw 11.384, knob flat_drag_mm, 지금 1.5. OK.
- 2 승인 화면 예상 범위: `flatten_steps.predict_ens` 가 12가지 가정의 σ 평균·가장 나쁜 값·잃음 평균을 계산해 `plan_lines` 둘째 줄에 낸다.
  - `predict.z`·`predict.sd` (이상 모델) 는 그대로 둔다 (live_view 가 사용).
  - `predict_ens.txt`:

    | 측정 | 계획 | 이상 모델 σ | 12가지 평균 / 가장 나쁜 |
    |---|---|---|---|
    | 155043 | robust | 0.0 | 0.53 / 1.23 |
    | 155043 | ot | 0.59 | 0.94 / 1.53 |
    | 113131 | robust | 0.0 | 0.34 / 1.09 |
    | 113131 | ot | 1.19 | 1.01 / 1.92 |

- 5 `실행_환경.md`: `flat_plan_dz`·`flat_finish_*` 행에 robust 는 안 씀, `flat_drag_mm` 행에 robust 의 offset 이라고 적음. offset 절에 계획 방식별 규칙을 적음.
- 4 시뮬레이션: `logs/flatten/20261213_robust_finish/result.md` (robust 에 기본쓸기를 붙이면 112개 모두 나빠짐).
- 검증:
  - pytest 36 passed (test_offset_report 3개 추가, test_flatten_steps 에 예상 범위 확인 추가).
  - compare_new 0/15 다름 (`predict.ens` 는 새 항목이라 비교에서 뺌).
  - flow_compare 0/13 다름.
  - 실수 1건: test_offset_report.py 를 새로 쓰면서 기존 시험 2개를 덮어씀 → git HEAD 에서 되살려 합침.
