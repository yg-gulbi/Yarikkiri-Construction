# 평탄화 코드 구성 (2026-12-13 정리)

사용자 요청 2026-12-13 "지금 내가 하는 거 단계에 맞춰서 정리". 동작·명령·설정 이름은 그대로, 파일만 단계별로 나눔.
정리 전후 계획 결과 비교: 실측 윗면 로그 5개 × 계획 방법 3개 = 15개 모두 같음 (`logs/flatten/20261213_refactor_check/compare.txt`).

## 평탄화 순서와 파일 (`ros2 run paving_flatten scraper_pick --ros-args -p action:=flatten`)

`scraper_pick.main()` 은 아래 단계 함수의 순서만 가진다 (2026-12-13 사용자: "들기, 내려놓기, 측정, 계획쓸기, 기본쓸기").

| 단계 | 함수 | 하는 일 | 계산·하위 노드 |
|---|---|---|---|
| 들기 | `pick_up()` (+ `to_pick_open()`) | 빈 그리퍼로 집는 위치 위 → 벌림 → 내려가 다묾 → Sk Weight → 들어 올림 → 시작점 | — |
| 측정 | `measure()` | 27점 윗면 | `surface_probe` 노드, `flatten_steps.summarize_surface` |
| 계획 | `flatten()` 안 | 지도·T → 계획쓸기 + 기본쓸기, 예상, 출력 | `flatten_steps.make_plan` → `plan_sweep.build_sweeps` |
| 　계획쓸기 | | robust(기본)·ot·greedy | `plan_sweep.plan_robust / plan_ot / plan` |
| 　기본쓸기 | | 마무리 왕복 flat_finish_n 번 (T+2, T+3). robust 는 0번 (탐색이 마지막까지 정함, E20 조건) | `plan_sweep.finish_sweeps` |
| 승인 | `flatten()` 안 | 계획쓸기·기본쓸기 목록, Enter 진행 / Ctrl+C 반납 | `flatten_steps.plan_lines / approval_lines` |
| 쓸기 | `to_far_end()` → drag_probe → `back_to_start()` | 계획쓸기 + 기본쓸기를 drag_probe 한 번으로 | `drag_probe` 노드 |
| 재측정 | `measure()` | 27점 다시, 전후 비교 | `flatten_steps.compare_lines` |
| 내려놓기 | `put_back()` (중단 시 `recover()`) | 집는 위치 위 → 내려놓음 → 벌림 → 올림 → Tool Weight | — |
| 설정 | | 모든 `-p 이름:=값` | `params.py` |
| 모델 | | 1 mm 지도, 쓸기 시뮬레이션, 한 번 상한 | `sweep_model.py` |
| 화면 / 분석 | | 실시간 화면 / δ 판단, 진단 | `live_view.py` / `offset_report.py`, `diag_check.py` |
| 맵 XY 확인 | 따로 실행 | 빈 그리퍼로 작업맵 기준점 위에 멈춰 XY 차이 기록, 강체 맞춤 | `map_check.py` ([실기_준비_20261214.md](실기_준비_20261214.md) C) |
| 롤러 측정 (시험 중) | 따로 실행 | 롤러로 x 연속 높이 (z 힘제어), 시험 ROLL-1~3 | `roller_map.py`, `roller_profile.py` ([steps/10_롤러_측정.md](steps/10_롤러_측정.md)) |
| 높이 지도 합치기 (시험 중) | 따로 실행 (로봇 없음) | 롤러 줄 + 스크래퍼 점 로그 → 지도 JSON·그림 | `height_map.py`, `roller_plan.py` ([steps/10_롤러_측정.md](steps/10_롤러_측정.md)) |

그 밖의 순서: `mode:=test` → `grip_test()`, `mode:=return` → `recover()`, `action:=sweep/probe/surface` → `experiment()` (단계 실험).
정리 전(커밋 f3db587)과 로봇 동작 비교: 가짜 로봇 13가지 상황(평탄화 승인·거부·측정 실패·쓸기 실패·승인 없음·저장 지도, sweep, probe, surface, run_drag false, test, return, 범위 거부)에서 movel 목표·속도, 그리퍼, 툴·TCP, 하위 노드 명령·인자, 입력 문구가 모두 같음 (`logs/flatten/20261213_refactor_check/flow_compare.txt`).

쓸기 중 재측정·재계획(폐루프)은 하지 않는다: 비전이 없어 27점을 하나씩 찍어야 하고 시간이 오래 걸림 (사용자 2026-12-13, E20).

## 툴·TCP: 팀 고정값 + 공구 끝 변환 (2026-12-15, v3)

- 결정 (사용자 2026-12-15): 코드가 컨트롤러의 툴 무게·TCP 선택을 바꾸지 않는다. 바꾸면 좌표 해석이 바뀌어 안전 문제가 생길 수 있고, 수동↔자동 모드 전환 때 통신이 끊길 수 있다. 팀 고정값 `Tool Weight`(그리퍼만 1.170 kg)·`GripperDA_v1`(펜던트 Z 280)을 그대로 쓴다.
- `tool_frame.py`: 로봇과 주고받는 자세만 공구 끝 기준으로 바꾼다. 공구 끝 = TCP + d·공구 축(두산 ZYZ 자세의 3번째 열).
  d = 플랜지→공구 끝(실측) − 280. V5 날 끝은 275.3 − 280 = −4.7, 롤러 바퀴 바닥은 315.3 − 280 = +35.3 mm.
  280이 실제 손끝 위치와 맞지 않아도 숫자만 맞으면 된다(플랜지 자세는 예전 등록 TCP 방식과 0.01 mm 안에서 같음, `test_tool_frame`).
- 설정·지도·로그 좌표는 그대로 공구 끝 기준이다(`samples.csv` 의 `tcp_*` 열 = 공구 끝). run.json `fixed_frame` 에 기준·d·실측 TCP 거리를 적는다.
- 시작 검사(읽기만, 모드 전환 없음): 툴·TCP 이름이 고정값이 아니거나, `read_data_rt` 의 `actual_tcp_position − actual_flange_position`(플랜지 좌표)이 [0, 0, 280]에서 0.5 mm 넘게 다르거나 회전 0.1° 넘게 다르면 움직이지 않는다.
- 적용: `scraper_pick`(DSR_ROBOT2 `movel`·`get_current_posx` 를 변환), `roller_map`(`TipRobot(..., 'roller')`), `drag_probe`·`surface_probe`·`stiffness_probe`·`diag_check`(`TipRobot(..., 'scraper')`). `map_check` 는 원래 빈 그리퍼 고정값이라 그대로, `force_probe` 는 이름 확인만.
- 공구 무게(V5 0.036, 롤러 0.050 kg)는 툴 무게에 없다. 측정은 공중 기준값을 빼므로 상쇄된다. 롤러 힘제어(절대값 `mod 0`)는 그만큼 덜 누를 수 있다 → ROLL-1b 재측정에서 보정한다.
- 두산 함수로 대신할 수 없는 이유 (ws_dsr 코드 확인, 실기 미확인): `trans(DR_TOOL)` 는 드라이버가 요청값을 복사하지 않음(`dsr_controller2.cpp` trans_cb), `get_current_tool_flange_posx` 는 TCP 자세를 돌려줌, 툴 선택 없이 무게만 더하는 ROS 2 함수 없음.
- 남겨 둔 것(호출 안 함): `robot.py` `select`·`register_tool_tcp`·`set_tool`·`set_tcp`, `scraper_pick.register_tool_tcp`·`apply_tool` 의 tcp/툴 값. 컨트롤러에 이미 등록된 F1_* 항목도 지우지 않는다.
- 검증: 단위시험 88 통과, 빌드·import 확인 (`logs/flatten/20261215_v3_fixed_tool/`). 실기 미확인 → 서버 공중 시험(롤러·V5 집기 → 시작점 → 반납, 관절 각도 비교)부터.

## 공통

| 파일 | 역할 |
|---|---|
| `robot.py` | 실기 어댑터 (dsr_controller2 서비스 직접 호출). surface_probe·drag_probe 가 씀 |
| `run_log.py` | 실행 로그 형식 (run.json · events.log · samples.csv · summary.json) |
| `core.py`, `config/flatten.yaml` | 설정 읽기·힘 계산 (probe 노드들이 씀) |
| `stats.py` | 측정값 요약 (force_probe) |

## 단계 실험 도구 (검증 근거용, 평탄화 흐름에서는 안 씀)

| 파일 | 단계 |
|---|---|
| `force_probe.py` | 1단계 힘·토크 읽기 (`steps/01_*`) |
| `stiffness_probe.py` | 3단계 스크래퍼 강성 |
| `drag_analysis.py` | 4단계 당기기 로그 분석 (`drag_analyze`) |
| `scraper_pick` `action:=sweep / probe / surface` | 4·7단계 절대 높이 쓸기, 깊이 시험, 측정만 |

## 지운 것 (2026-12-13)

- 첫 구조 `flatten_node.py`, `runner.py`, `sim.py`, `web_server.py`, `web/index.html`, `web/flatten.js` (2026-12-11 모의용, 지금 흐름에서 안 씀). 아래 "이력" 절이 그 설계. 코드는 태그 **`flatten-v1-first-structure`** (= 커밋 `f3db587`) 에 있음.
  - 보기: `git show flatten-v1-first-structure:ws_cobot1/src/paving_flatten/paving_flatten/runner.py`
  - 되살리기: `git checkout flatten-v1-first-structure -- <경로>`
  - 정리 전 코드 전체로 실기: `git switch --detach flatten-v1-first-structure` (서버에서, 확인 뒤 `git switch feat/part1-flatten`)
- 옛 고정 높이 3번 쓸기: `flat_plan:=false`, `flat_fixed_z`, `flat_rel`, `flat_offset`, `flat_segments` (계획 쓸기로 대체, `steps/09a_간단_평탄화.md` 이력).
- `test_core.py` 의 runner·sim 시험 5개.

## 실기 확인 순서 (정리 뒤 코드, 2026-12-13 기준 실기 미검증)

위험이 낮은 순서. 어느 단계든 정리 전과 다르면 태그 `flatten-v1-first-structure` 로 되돌려 실험을 잇고 차이를 기록한다.

| 단계 | 하는 일 | 로봇 | 확인 |
|---|---|---|---|
| 0 | 서버 pull·빌드·`pytest`, 저장된 윗면 로그로 `flatten_steps.make_plan` 만 계산 | 없음 | 계획·승인 화면 출력, 예상 범위 |
| 1 | `action:=test` | 최소 | 연결·그리퍼가 예전 실행과 같음 |
| 2 | `action:=flatten flat_surf_dir:=<저장 지도>` → 승인에서 Ctrl+C | 들기 → 반납 | 들기·반납 자세가 예전 실기 기록과 같음, 쓸기 없음 |
| 3 | 측정 → robust 계획 → 승인 → 쓸기 → 재측정 → `offset_report` | 전체 | 실제 σ 가 예상 범위 안인지, δ 측정 |


```bash
cd ~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/ws_cobot1
source ~/ws_cobot_pjt/ws_dsr/install/setup.bash
colcon build --packages-select paving_flatten && source install/setup.bash
python3 -m pytest -q src/paving_flatten/test     # 33개 (2026-12-13)
```

---

# 이력: 첫 구조와 모의 시험 (2026-12-11, 2026-12-13 삭제)

로봇을 쓸 수 없는 날 4~9단계 코드를 먼저 만들었다. 모의(sim)로만 확인했고 **실기 경로는 한 번도 실행하지 않았다.** 실기는 3단계(툴·TCP) 통과 후 4단계부터 한 동작씩 확인한다.

## 구성 (`ws_cobot1/src/paving_flatten/`)

| 파일 | 역할 |
|---|---|
| `config/flatten.yaml` | 영역·판·힘·Z·속도·계획 설정. `measured: false` 인 값은 실측 전 가정이고, 실기에서는 실행을 거부한다 |
| `paving_flatten/core.py` | 순수 계산: 설정 검사, 저항 R·모멘트 M, y_c, 칸 나누기, 높이 지도, 목표 높이, 동작 계획, 힘 한계 |
| `paving_flatten/sim.py` | 모의 로봇 + 자갈 바닥. 실기 어댑터와 같은 함수 |
| `paving_flatten/robot.py` | 실기 어댑터: dsr_controller2 서비스 직접 호출 (미검증) |
| `paving_flatten/runner.py` | 동작 순서와 안전: 바닥 찾기, 공중 기준선, 짧은 탐침 지도, 계획, 실행, 자동 반복 |
| `paving_flatten/flatten_node.py` | `/flatten/cmd` 를 받아 실행하고 `/flatten/<종류>` 로 결과를 보냄. 로그 기록 |
| `paving_flatten/web_server.py`, `web/` | 전용 화면 (http.server + SSE + canvas) |
| `test/test_core.py` | 단위시험 11개 (부호, 하한, 지도, 계획, 모의 힘) |

### 실기 서비스 (모두 `/dsr01/dsr_controller2/` 아래)

| 용도 | 서비스 | 비고 |
|---|---|---|
| 자세 + 힘 | `realtime/read_data_rt` | `actual_tcp_position`, `external_tcp_force` (베이스 좌표, 1단계 확인) |
| 이동 | `motion/move_line` | `sync_type=1` (비동기). 동기 호출은 다른 서비스 응답을 막는다 |
| 끝 확인 | `motion/check_motion` | 0 = 멈춤 |
| 정지 | `motion/move_stop` | 1 = QSTOP, 2 = SSTOP |
| 툴·TCP | `tool/get_current_tool`, `tool/set_current_tool`, `tcp/get_current_tcp`, `tcp/set_current_tcp` | 시작 때 읽어 두고 끝나면 되돌림 |

### 부호

- 가해진 힘은 `force.sign × ext_tcp_force`로 구한다. 3단계(2026-12-12)에서 +X로 밀 때 +로 나와 sign은 +1이다(1단계의 반작용 판정을 정정).
- 저항 R은 −dir × Fx다. dir은 당길 때 −1, 밀 때 +1이다. 모멘트 M도 같은 식으로 −dir × Mz다.
- y_c는 −M / R이다. 판 중심 기준이고 +는 왼쪽(+Y)이다. Mz = x·Fy − y·Fx에서 나온 식이다.
- TCP가 판 중심에서 Δy만큼 벗어나 있으면 Mz에 Δy·Fx를 더해 보정한다. 3단계의 Δy는 −Mz / Fx다.
- 실기 부호는 아직 확인하지 않았다. 5단계(한쪽에만 모래)에서 확인한다.

## 실행

```bash
cd ~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/ws_cobot1
source /opt/ros/jazzy/setup.bash && source ~/ws_cobot_pjt/ws_dsr/install/setup.bash
colcon build --packages-select paving_flatten --symlink-install && source install/setup.bash

# 터미널 1: 모의 노드 (sim_speed 1.0 = 실제 시간, 0 = 기다리지 않음)
ros2 run paving_flatten flatten_node --ros-args -p backend:=sim -p sim_speed:=1.0
# 터미널 2: 화면 → 브라우저 http://localhost:8091
ros2 run paving_flatten web_server
# 단위시험
python3 -m pytest -q src/paving_flatten/test
```

- 화면 버튼은 바닥 찾기, 공중 기준선, 지도 그리기, 계획, 계획 실행, 자동 반복, 모의 초기화, 정지다.
- 지도에는 칸별 추정값을 목표 대비 mm로 표시한다. 모의에서는 실제 높이를 옅은 격자로 겹쳐 보여 준다.
- 실기는 `-p backend:=real`이다. 다만 `area.measured`와 `plate.measured`가 false이면 노드가 시작을 거부한다.
- 실기 바닥 찾기는 화면 버튼으로 하지 않는다. `z_min`을 꼭 넣어 명령한다: `{"cmd":"floor","z_start":…,"z_min":…}`

## 안전 (코드에 들어간 것)

| 항목 | 내용 |
|---|---|
| 안전 높이 이동 | 모든 접근은 '수직 상승 → 안전 높이(바닥 + 80 mm)에서 수평 이동 → 수직 하강' 순서다. 판 비틀기(yaw)는 안전 높이에서만 한다. 바닥을 재기 전에는 `z_start`를 안전 높이로 쓴다 (2026-12-12 추가) |
| 벽 높이 검사 | 접근 높이(바닥 + 40)가 벽 높이(25 mm) + 10 mm보다 낮으면 설정 검사에서 거부한다 |
| Z 하한 | `floor + floor_margin` 아래로는 이동 명령을 보내지 않는다. 바닥을 재기 전에는 당기기를 거부한다 |
| 힘 한계 | 이동과 당기기 중에 \|F\| > `limit_n`(30 N)이면 QSTOP 후 위로 후퇴한다. 기준값은 직전 정지 상태에서 잡는다 |
| 정지 | 화면의 정지 버튼이나 `{"cmd":"stop"}`을 보내면 바로 QSTOP한다 |
| 툴·TCP | 실행 전 `Sk Weight`·`FLAT PLATE`(설정 파일의 `tool_name`·`tcp_name`)로 바꾸고, 끝나면 원래 이름으로 되돌린다. 바꾸지 못하면 실행하지 않는다 |
| 응답 끊김 | 읽기 간격이 중앙값의 2.5배를 넘는 샘플은 끊김으로 표시하고 칸 평균에서 뺀다 |

## 지도 방법 변경: 전체 당기기 → 줄마다 짧은 탐침

- 처음 안은 높이를 바꿔 가며 영역 전체 길이(약 295 mm)를 당기는 것이었다.
- 모의해 보니 당길 때마다 자갈이 판 앞에 모여 끝으로 실려 갔다. 세 번째 높이에서 끝에 쌓인 더미 때문에 힘 한계(30 N)를 넘어 정지했다(seed 0, 32.2 N).
- 당기기는 측정이면서 동시에 자갈을 옮기는 동작이므로, 낮은 높이에서 다시 당기면 이미 바뀐 바닥을 재게 된다.
- 바꾼 방법:
  - 높은 높이부터 줄마다 가운데를 20 mm(`probe_len`)만 당긴다.
  - 저항이 처음 나타난 높이 하나만 쓴다: h = z + R / a.
  - 이미 닿은 줄은 더 낮게 찔러 보지 않는다.
- 좌우는 그 높이의 y_c로 나눈다. 판의 좌우 절반 가운데에 하중이 걸린다고 가정한다.

## 모의 결과 (가정 모델 기준)

모델의 가정값:

- 끌림 저항: 깊이 1 mm당 0.8 N
- 운반 더미 저항: 0.005 N/mm²
- 잡음: 1단계 측정값
- 알갱이 튐: 8% 확률
- 둔덕·구덩이 4개

이 수치는 4단계 실측으로 바꿔야 한다. 로그와 스크립트는 `logs/flatten/20261211_sim_eval/`, 노드·화면 연동 로그는 `logs/flatten/20261211_212321_s04_sim/`에 있다.

| 시험 | 결과 |
|---|---|
| 단위시험 | 14개 통과 (`pytest.txt`) |
| 평평한 바닥에서 깊이 2 mm 당기기 | R = 1.74 / 1.64 N (기대값 1.6 N, 차이는 운반 더미 저항) |
| 지도 오차, 탐침 20 mm, 10회 | 칸 평균 0.41 mm, 최대 4.28 mm. 모의 결함을 고치기 전에는 −1.65 mm 편향이 있었다 |
| 자동 반복, 둔덕 ±10 mm, 8회, 당기기만 | 완료 4 · 막힘 3 · 힘 한계 정지 1 |
| 자동 반복, 둔덕 ±10 mm, 8회, 밀기 허용 | 8회 모두 '완료'로 판단했다. 그러나 실제 평탄도가 ±3 mm 안에 든 것은 4회다(1.61~2.92 mm). 나머지는 3.37~3.72 mm |
| 노드 + 화면 + SSE 연동 | 바닥 찾기와 자동 반복이 동작했다. 지도·계획·당기기 그래프가 갱신됐다. 두 번째 긁기에서 힘 한계 정지와 후퇴가 정상 동작했다 |

## 검토가 필요한 것 (결정 전)

1. **밀기(+X) 허용 여부**
   - 당기기만 하면 자갈은 로봇 쪽으로만 옮겨진다. 그래서 먼 쪽 줄이 모자라면 채울 수 없다(막힘 3/8).
   - 밀기를 허용하면 막힘이 없어진다. 다만 플라스틱 스크래퍼가 밀 때 휘는지는 확인이 필요하다. 지금은 `allow_push: false`다.
2. **멀리 옮길 때 힘이 커짐**
   - 두 줄 이상 떨어진 곳으로 옮기면 판 앞의 더미가 커져 힘 한계를 넘을 수 있다.
   - 안: 한 번에 한 줄씩 짧게 옮기거나, 옮길 때 목표 높이보다 조금 높게 여러 번 깎는다.
3. **지도 정밀도**
   - 줄 가운데 20 mm만 찔러 보므로 줄 안의 높이 차이를 놓친다.
   - 그래서 '완료'로 판단했지만 실제로는 허용값을 넘은 경우가 4/8 있었다.
   - 안: 줄마다 2~3곳을 찔러 보거나, 완료 판단에 여유값을 둔다(예: 추정값 ±2 mm).
4. **좌우 2구역 가정**: y_c 하나로는 좌우 두 값만 알 수 있다. 판 폭 75 mm 안에서 이보다 잘게 나누는 것은 이 방법의 한계다.
5. **모의 모델의 수치**: 저항 기울기 a, 운반 저항 c, 튐 크기는 모두 가정이다. 4단계에서 깊이별 R을 재서 a를 바꾸고, 5단계에서 y_c 부호를 확인한다.

## 실기 전에 바꿔야 하는 설정

- `area.*`: 인도 안쪽 좌표를 실측하고 `measured: true`로 바꾼다.
- `plate.orientation`: 당길 때 툴 자세를 티칭값으로 바꾼다.
- `plate.tcp_offset_y`: 3단계 EXP-F06-04의 Δy를 넣는다.
- `plate.measured`: 위 항목을 확인한 뒤 true로 바꾼다.
- `force.drag_gain_n_per_mm`: 4단계 실측값을 넣는다.
- `force.limit_n`: SR-P04 시안 30 N이다. 실측 저항을 보고 정한다.
- 바닥 찾기 위치: 기본은 영역의 가까운 끝 가운데다. 그곳의 자갈을 미리 치운다.

## 2026-12-12 추가

- **툴·TCP 확인**: `RealRobot.check_tool_tcp(tool, tcp)`는 펜던트에서 선택된 툴 무게·TCP 이름을 읽기만 하고 바꾸지 않는다. force_probe, stiffness_probe, drag_probe가 시작할 때 이 함수를 호출한다. 이름이 `flatten.yaml`의 `plate.tool_name`·`plate.tcp_name`과 다르면 시작을 거부한다.
- **관절 토크 힘 계산 (선택지 B, 시험 중)**: `core.joint_wrench(q, τ_ext, tcp_length_mm)`는 m0609 URDF 기구학으로 `W = (Jᵀ)⁻¹ τ`를 계산한다. drag_probe 샘플에 `jw_fx…jw_mz` 열로 기록하며, 제어나 판정에는 아직 쓰지 않는다. 단위시험은 x 542 정지 상태에서 컨트롤러 값과 비교한다(힘 ±0.3 N, 모멘트 ±0.3 N·m).
- drag_probe 샘플에 관절 각도 `q1~6`, 관절 속도 `qd1~6`, 관절 외부 토크 `tq1~6` 열이 추가됐다.

## scraper_pick (스크래퍼 집기 → 시작점 → drag_probe → 반납)

- 실행: `ros2 run paving_flatten scraper_pick`. 기존 집기 반복 시험은 `-p mode:=test`로 실행한다. 첫 실기에서는 `-p run_drag:=false -p return_scraper:=false`를 붙인다.
- 순서:
  1. TCP를 FLAT PLATE, 툴 무게를 Tool Weight로 선택한다.
  2. 빈 그리퍼로 150 mm/s로 거치대 위까지 간다.
  3. 10 mm/s로 7.5까지 내려가 다문다. 툴 무게를 Sk Weight로 바꾼다.
  4. 77.5로 올린 뒤 60 mm/s로 시작점 (620, −118.9) 위로 간다. 21.2까지 내려가고, 마지막 30 mm는 10 mm/s로 간다.
  5. drag_probe를 실행한다.
  6. 거치대에 반납하고, 툴 무게를 Tool Weight로 되돌린다.
- 정정 (2026-12-12 실기): 처음에는 빈 그리퍼 툴 무게를 `GripperDA_v1`로 넣었다. 그런데 이것은 팀 공용 TCP 이름이라 `set_tool`이 −1로 거부했다(로그 `20261212_163855`, `164014_scr_flatten`). 빈 그리퍼 툴 무게는 `Tool Weight`다. ROS 서비스로 `Sk Weight`를 선택하는 것은 실기에서 성공했다.
- 로그: `logs/flatten/<시각>_scr_<mode>/`
- 가상 로봇(2026-12-12)으로 찾은 제약과 대응:

| 문제 | 대응 |
|---|---|
| 날 453.5 mm를 든 채 높이 올리면 팔이 다 펴져 특이점에 걸린다. 실제 좌표 기준 최대 z: 거치대 150 이상, x 600 → 118, 620 → 97, 640 → 59, 659 → 37 | 이동 높이 80, 접근·들어 올림 70 mm, 시작점 x 620(당기기 100 mm → 끝 x 520) |
| `movel`이 success로 돌아왔는데 실행되지 않거나, 끝나기 전에 돌아온다 | 이동마다 목표 1 mm 안 도착과 정지를 확인한다. 멈춰 있는데 도착하지 않았으면 다시 보내고, 3번 실패하면 정지한다 |
| TCP·툴 선택이 자동 모드에서 거부된다 | 수동 모드에서 선택한 뒤 자동 모드로 되돌리고 1초 기다린다 |
| 가상 로봇의 z는 실제보다 102.5 mm 낮다(같은 관절 각도에서 FK 비교) | 가상 로봇에서만 FLAT PLATE를 351 mm로 등록한다 |
| 가상 로봇의 `read_data_rt`는 0을 준다 | drag_probe는 가상 로봇에서 시험할 수 없다 |

- 가상 로봇 실행: 먼저 `ros2 launch dsr_bringup2 dsr_bringup2_rviz.launch.py name:=dsr_sim mode:=virtual model:=m0609 gui:=true`를 띄운다. 그다음 `DSR_ROBOT_ID=dsr_sim ros2 run paving_flatten scraper_pick --ros-args -p run_drag:=false`를 실행한다. 로그는 `logs/flatten/sim/`에 남는다.

## drag_analysis (공중 기준선 빼기 + A/B 비교, 2026-12-12)

- drag_probe가 끝날 때 자동으로 실행되어 로그 폴더에 `analysis.json`을 쓰고 요약을 출력한다. 기존 로그는 `ros2 run paving_flatten drag_analyze <폴더> [...]`로 다시 분석한다.
- 계산 방법:
  1. 줄마다 출발 직전 정지 값을 뺀다.
  2. 당기는 동안의 샘플을 x 5 mm 칸으로 평균한다. 시작 20 mm(진입 구간)와 끝 10 mm(감속 구간)는 뺀다.
  3. 깊이 0 줄들의 칸 평균을 공중 기준선으로 삼고, 자갈 줄에서 칸마다 뺀다.
- 신호: A는 컨트롤러 `ext_*` 값이다. x 555~575 칸은 계단 때문에 뺀다. B는 관절 토크로 계산한 `jw_*` 값이다(없으면 q·tq로 계산한다).
- 출력:
  - 공중 반복 σ: 전체, x<555, x≥575로 나눠 낸다.
  - 줄별 R 평균·표준오차·y_c, 깊이별 평균, 깊이 기울기(N/mm)를 낸다.
- 기울기 유의 판정은 깊이 2개 이상에 반복 줄이 있을 때만 낸다. 그렇지 않으면 "판정 보류"로 표시한다. 깊이마다 줄이 1개뿐이면 자갈을 다시 펼 때의 흩어짐(약 ±0.5 N)이 잔차에 들어가지 않아 표준오차가 작게 나오기 때문이다.
- 단위시험 `test_drag_analysis_removes_air_baseline_and_boundary`: 합성 데이터(A에 +4 N 계단, 자갈 +1 N, y_c 20 mm)에서 두 신호 모두 R 1.0 N, y_c 20 mm를 돌려주는지 확인한다.
- 이름표(5단계): drag_probe에 `-p labels:="[air, left, ...]"`를 주면(depths와 개수가 같아야 함) run.json·summary.json에 줄마다 남는다. drag_analysis는 이름표별 y_c 평균·σ(`y_c_by_label`)를 낸다. 단위시험 `test_drag_analysis_groups_y_c_by_label`.

## scraper_pick sweep (평탄화 첫 동작, 2026-12-12)

- `action:=sweep`(기본)으로 실행하면 시작점(620, −118.9)에서 `sweep_z`의 절대 높이마다 x를 `sweep_len`(100 mm)만큼 당긴다. 당기기는 drag_probe가 한다. 그래서 힘 15 N 정지·후퇴, 툴·TCP 확인, 샘플 기록, `analysis.json` 생성이 그대로 적용된다.
- 첫 시험은 `sweep_z [18.2]`다. 자갈 윗면(16.2)보다 2 mm 위라 닿지 않고, 동작만 확인한다(사용자 결정 "안전하게 직접적으로 안닿게").
- 안전: `floor_z + floor_margin`(6.2 + 2.0 = 8.2)보다 낮거나 `start_z`(21.2)보다 높은 z는 로봇을 움직이기 전에 거부한다. drag_probe도 같은 바닥 검사를 한 번 더 한다.
- 4단계 깊이 시험은 `-p action:=probe`로 실행한다(기존 `drag_args`).
- sweep은 drag_probe에 `pause_between:=false`를 넘겨, 줄 사이 Enter 없이 다음 높이로 바로 넘어간다. probe는 기존처럼 줄마다 Enter를 기다린다(자갈 다시 펴기).
- 확인: z가 범위를 벗어나면 거부하는 것만 오프라인으로 확인했다(`logs/flatten/tests/*_sweep_reject_check.log`). 가상 로봇은 힘 값이 0이라 sweep 구간은 실기에서 처음 확인한다.

```bash
ros2 run paving_flatten scraper_pick                                   # 집기 → sweep z 18.2 → 반납
ros2 run paving_flatten scraper_pick --ros-args -p sweep_z:="[18.2, 16.2, 14.2]"   # 나중: 단계로 낮추기
```

### scraper_pick 실기 1차 (2026-12-12, `logs/flatten/20261212_165747_scr_flatten`, `run_drag:=false`)

- 결과: 통과(result=ok). 진행 순서는 다음과 같다.
  1. TCP는 FLAT PLATE, 툴 무게는 Tool Weight로 선택한다.
  2. 집고, 툴 무게를 Sk Weight로 바꾼다.
  3. 시작점 (620, −118.9, 21.2)에 도착한다.
  4. 사용자가 확인한다.
  5. 반납하고, 툴 무게를 Tool Weight로 되돌린다.
- 이동은 모두 1 mm 도착 확인을 통과했고, 다시 보낸 이동은 없었다. 사용자 평가: "집고 넣는거는 너무 좋아".
- 그전 실행:
  - `163625`: bringup 없음.
  - `163855`·`164014`·`165252`: 빈 그리퍼 툴 무게 이름 오류(`GripperDA_v1`은 TCP).
  - `165708`: 사용자 중단.
- 남은 문제: 시작점 x 620이 인도 먼 쪽 끝보다 약 25 mm 앞이라(사용자 관찰), 끝부분을 쓸지 못한다. x 620은 z 80에서 수직으로 내려갈 수 있는 한계로 정한 값이다(D-11). 개선안은 z 21.2에서 x 655까지 수평 이동한 뒤 sweep을 시작하는 것이다(사용자 결정 대기).
- 변경 (2026-12-12, 사용자 지시):
  - 집는 위치 x를 509.96 → 507.46(−2.5 mm)으로 바꿨다.
  - sweep 전에 z 21.2 그대로 x 655(`sweep_far_x`)까지 +X로 수평 이동해 인도 먼 쪽 끝에 붙인다. sweep은 x 655 → 520(135 mm)이다.
  - 끝나면 z 21.2로 x 620까지 돌아온 뒤 올린다. 먼 쪽에서 z 80으로 바로 올리면 특이점에 걸리기 때문이다.
  - 시작 x가 660을 넘으면 실행 전에 거부한다.

### 실기 2차: 공중 sweep (2026-12-12, `20261212_171130_scr_flatten` + `20261212_171228_s04_drag`)

- 결과: 통과.
  - 진행: 집기(x 507.46) → 시작점 → z 21.2로 x 655까지 수평 이동 → 사용자 확인 → z 18.2에서 x 655 → 520(135 mm) → x 620으로 복귀 → 반납.
  - drag_probe rc=0, 툴·TCP 확인 통과.
- 날 높이 z 18.12~18.30(평균 18.21). 자갈 윗면(16.2)과 약 2 mm 떨어져 있었다.
- 힘 (출발 전 정지 값 기준, x 10 mm 칸):
  - A(컨트롤러): x≥570에서 Fx −0.5~−0.7 N이다. x 555~560에서 **Fx +4 N, Fz +3 N 계단**이 나타난다. 이전 공중 줄들과 같은 추정 오차다.
  - B(관절 토크): Fx가 x 650 +6.3 → x 520 +0.4 N으로 천천히 줄고, Fz는 +5.0 → +1.7 N이다. 움직일 때 생기는 치우침이며, 계단은 없다.
  - 접촉 흔적(두 신호에 함께 나타나는 국소 증가)은 없다. 이 줄은 x 520~650 경로의 공중 기준선으로 쓸 수 있다.
- 당긴 뒤 기준값 변화: Fx −0.86, Fz +0.40 N, Mx +1.6 N·m. 날이 밀렸는지 다음 실행에서 다시 본다.
- 실패한 실행 `20261212_171009_scr_flatten`:
  - 스크래퍼를 집고 들어 올리는 중(z 7.5 → 77.5, 4.8 s 경과) movel이 −1을 돌려줘 정지했다.
  - 원인은 확인되지 않았다(보호 정지 또는 사용자 정지). 바로 다음 실행(171130)은 같은 위치에서 정상이었다.
- 실기 확인 (2026-12-12, 사용자): 맵 가운데 y −118.9에 놓으면 날의 +Y 면이 왼쪽 블록에 아슬하게 닿았다. 인도 폭과 날 폭의 차이 5.2 mm의 절반인 2.6 mm만큼 −Y로 옮겨 `start_y`를 −121.5로 했다. 맵과 실물의 y 차이는 약 −2.6 mm로 본다.

## surface_probe (자갈 윗면 높이 재기, 2026-12-12)

- 배경: 4단계 깊이 시험(`171723`, `172140`)에서 z 15.2와 13.2로 당겨도 저항이 공중과 같았다. 경로 위의 자갈 윗면이 z 13보다 낮은지 확인하려고 만들었다.
- 실행: `ros2 run paving_flatten scraper_pick --ros-args -p action:=surface`
  - 집기 → 시작점 (620, −121.5, 21.2) → 점 측정 → 반납 순서로 진행한다.
  - 날을 쥐고 있으면 `ros2 run paving_flatten surface_probe`만 실행해도 된다.
- 점마다 하는 일 (기본 x 610, 590, 545, 525):
  1. z 21.2에서 1초 정지 값을 잡는다.
  2. 1 mm/s로 내려가며 계속 읽는다. 처음 2 mm는 공중이므로 이 구간 평균을 기준으로 삼는다.
  3. 기준 대비 |ΔFz| ≥ 0.5 N이 5샘플 연속이면, 그 첫 샘플의 z를 닿은 높이로 기록한다.
  4. |ΔFz| ≥ 2 N이거나 z가 스터드 + 1 mm(7.2)에 닿으면 멈추고 올라간다.
- 안전: 힘이 10 N을 넘으면 정지하고 위로 뺀 뒤 남은 점은 생략한다. 시작 전에 툴·TCP를 확인한다. 점의 x는 490~660 안이어야 한다.
- 출력: 점별 닿은 z와 스터드 위 높이(mm), 평균, 범위. 로그는 `logs/flatten/<시각>_s04_surf/`에 남는다.
- 단위시험 `test_surface_find_contact`를 추가해 22개 통과했다. 실기는 아직이다.

### surface_probe 실기 1차 (2026-12-12, `20261212_172924_s04_surf`)

| x | 닿은 z (기록 / 판정 개선 후 재계산) | 스터드 위 | 비고 |
|---|---|---|---|
| 610 | 11.35 / 11.35 | 5.2 mm | ΔFz가 z 12.5에서 오르기 시작해 z 11.3에서 2 N이 됐다 |
| 590 | 21.06(오판) / 11.34 | 5.1 mm | 출발 직후 흔들림 때문에 공중 σ가 0.48 N이었고, 시작하자마자 닿음으로 오판했다 |
| 545 | 21.16(오판) / 없음 | — | 한 샘플이 −2.3 N으로 튀어 z 18.15에서 멈췄다. 이 아래는 데이터가 없다 |
| 525 | 12.72 / 12.72 | 6.5 mm | ΔFz가 z 13에서 오르기 시작했다. 1~1.3 N에서 더 오르지 않은 채 z 7.6까지 내려갔다(자갈이 옆으로 밀림) |

- 결론: 경로의 자갈 윗면은 **z 약 11.3~12.7(스터드 위 5~6.5 mm)**이다. 사용자가 맞춘 10 mm보다 얇다. 그래서 깊이 시험의 z 15.2와 13.2는 자갈 위를 지나 저항이 없었다.
- A와 B(관절 토크) Fz는 내려가는 동안 거의 같았다(x 525는 같음, x 610·590은 0.1~0.3 N 차이).
- 판정 개선:
  - 공중 기준에서 출발 뒤 0.5 mm를 뺀다(`air_skip_mm`).
  - 닿음 판정은 기준 구간 아래에서만 한다.
  - 멈춤(2 N)도 3샘플 연속일 때만 한다(`n_stop`).
  - 개선한 판정을 이 로그에 적용하면 x 590은 11.34가 된다.
