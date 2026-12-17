# 20261217_prec_match_flat: main 정밀 모드를 flat 브랜치(2ce046e)와 맞춘 작업의 시험 증거

- 브랜치: `fix/part1-flatten-precise-match-flat` (c-1_flat, 기준 origin/main a93a6b3)
- 정리 문서: `c-1_flat/docs/parts/flatten/정밀모드_flat맞춤_2026-12-17.md`

## 파일과 판정

| 파일 | 내용 | 판정 |
|---|---|---|
| `pytest_before_fix.log` | 고치기 전 코드 + 새 시험 | 새 시험 9개 불합격 (예상대로). 시험이 문제를 잡는다는 증거. 뒷부분은 ST-PF-01을 step 0.02로 다시 돌린 것으로, x 540에서 하한 잘림 `z_contact None` |
| `pytest_after_fix.log`, `pytest_after_fix_2.log` | 고친 뒤 `test_flat_precise.py` + `test_flat_plan.py` | 32 passed (2는 주석 정정 뒤 다시 돌림) |
| `it_pf_01_plan_equivalence.py`, `it_pf_01.log`, `it_pf_01_result.json` | IT-PF-01: 같은 지도 7개에서 브랜치 계획(날끝, 바닥 6.2) vs main 계획(z − 4.70, 바닥 1.50) | 처음 기준(쓸기 x 같음) **불합격 7/7**. T 차이는 모두 4.700, J 차이 −0.004 ~ +0.034 |
| `it_pf_01b_cause.py`, `it_pf_01b_<지도>.log/json`, `it_pf_01b_result.json` | 원인 가르기. (A) main에 브랜치와 같은 숫자를 넣음, (B) 브랜치에 끝자리만 바뀐 숫자를 넣음. 시간 제한 600 s, 120만 번 반복이 모두 끝났는지 확인 | (A) **7/7 완전히 같은 계획** → 계획 로직 같음. (B) 끝자리 바뀐 값이 있는 5개 지도 모두에서 브랜치 자신의 계획도 바뀜, J −0.026 ~ +0.092 → 담금질이 입력 끝자리에 민감. main−브랜치 J 차이는 이 범위 안 → 고친 기준으로 합격 |
| `extract_runs.py`, `runs_main_vs_flat.csv` | paving.db와 브랜치 events.log에서 실행별 전후 σ, 바닥, 쓸기 속도, 쓴 깎는 단계를 뽑음 | 그림 2와 문서 표의 원본 |
| `plot_figs.py`, `fig1_floor_clip_run105.png`, `fig2_sigma_before_after.png` | 그림 1: run 105 아래쪽 첫 재기 단면 (30점 중 11점이 하한 6.79에서 멈춤). 그림 2: 전후 σ 산점도 | 문서에 복사함 (`precise_match_flat_fig*.png`) |
| `colcon_build_check.log` | `colcon build --packages-skip paving_flatten`을 scratchpad 경로로 빌드 (이 폴더 install은 그대로 둠) | 5개 패키지 성공 |
| `installed_import_check.log` | 빌드본 import | prec_floor_z 1.5, drag 10, rise_n 0.4, ROBUST_CUTS 원래 목록, HMI flat_model floor_z 1.5 / start·벽 16.5, task_sim 1.5 |
| `rise_n_revert_check.log` | UT-PF-03과 같은 가짜 로봇에서 `prec_rise_n` 0.4 vs 0.0 | 0.4는 모래 79.88에서 멈추고, 0.0은 공중 84.30에서 멈춤 (예전 판정과 같음) → `-p prec_rise_n:=0.0`으로 되돌릴 수 있음 |
| `pytest_paving_inspect.log` | 다른 파트 영향 확인 (수정 없음) | 153 passed. ROS를 source하지 않으면 `paving_common`을 못 찾아 수집 오류가 난다 (환경 문제) |

## 해석 메모
- (B)의 "끝자리 바뀐 z"는 (z − 4.70) + 4.70 부동소수 왕복으로 바뀐 개수다. 맵마다 0~3개였다. 0개인 2개 지도는 당연히 같은 계획이다.
- 지도 20261216_203533은 값 하나의 끝자리만 바뀌어도 J가 1.258 → 1.350 (+7%)이었다. 계획 품질에도 운이 섞여 있다. seed 여러 개 중 최선을 고르는 개선 여지가 있다.
- 바닥 근거(좌표 환산, 물리 확인 TCP 2.34~2.42 미접촉, 모래 평균 차이)는 `~/ws_cobot_pjt/paving_logs/analysis_20261217_precise_vs_flat.md`에 있다.

## 2026-12-18 07:31 실기: 끝 654/361 + 쓸기 30 mm/s (아래쪽 인도)

원본: `~/ws_cobot_pjt/paving_logs/paving.db` events (발췌 `run_20261218_0731_drag30_events.txt`), 결과 파일 `~/c1_logs/flatten/20261218_074704_precise.json` (취소로 끝나 areas 비어 있음).

| x | 쓸기 전 닿은 z | 쓸기 후 닿은 z |
|---|---|---|
| 654 | 12.46 | 10.43 |
| 640 | 10.92 | 7.84 |
| 630 | 9.24 | 8.36 |
| 620 | 6.36 | 8.50 |
| 610 | 5.05 | 7.23 |
| 600 | 없음 (floor, 최저 2.35) | 7.95 |

- 계획: 쓸기 14번, 목표 8.88, 예상 σ 4.80 → 1.26. 쓸기는 30 mm/s 로 들어감.
- 다시 재기는 x 600 까지(6곳)만 하고 07:46 취소 → 전체 σ·AT-PF-02 는 계산 못 함.
- 해석: 잰 6곳만 보면 7.2~10.4 (폭 3.2) 로 전(빈 곳~12.5)보다 고르고 목표 8.88 근처. 벽 쪽(654) 은 아직 1.5 높음. 6곳뿐이라 판단은 잠정.
- 사용자 판단 "지금 되게 좋은데" → 쓸기 기본 속도 30 으로 바꿈 (코드 기본값, 빌드 반영).
- 주의: 이 회차에도 평탄화 노드 2개(launch + ros2 run)가 같은 요청을 받은 기록(같은 줄 두 번)이 있다.

## 2026-12-18 끝 마무리(높을 때만 벽 → 안쪽 당기기) — 만들었다가 사용자 요청으로 되돌림

- 구현: `flat_precise.finish_ends` + `prec_finish`/`prec_finish_tol 0.5`/`prec_finish_len 80`, 시험 UT-PF-06~09, IT-PF-02. 39 passed (`pytest_finish_ends_2.log`, 첫 실행 1 failed `pytest_finish_ends.log` = 가짜 로봇 걸음 0.05 로 0.35 깊게 잼).
- 사용자 "그냥 바로 이전으로 돌릴래?" → 커밋·빌드 전 상태에서 c142221 로 되돌림. 코드 변경분은 `finish_ends_reverted.diff` 에 보관 (다시 쓰려면 `git apply`).
