# 평탄화 실행 로그 계획

이 계획은 저장소 규칙 [실행 로그](../../development-evidence.md#실행-로그)를 평탄화 노드에 적용한 것이다. 모든 노드(실험, 화면, 평탄화)가 첫 실행부터 같은 형식으로 기록한다.

## 1. 실행 ID와 저장 위치

- 실행 ID는 `YYYYMMDD_HHMMSS_<단계>_<모드>` 형식이다. 예: `20261212_101500_s01_static`
- 실행 1회마다 폴더 하나를 만든다: `logs/flatten/<실행 ID>/`
- `logs/`는 .gitignore에 들어 있어 커밋하지 않는다. 단계 문서(`steps/`)에는 실행 ID, 요약 수치, 판단을 적는다.
- 원본 보존 위치(공유 드라이브 등)는 팀과 정한다. 정하기 전에는 노트북에 둔다.

| 파일 | 내용 | 쓰는 시점 |
|---|---|---|
| `run.json` | 실행 정보(2절) | 시작할 때 쓰고, 끝날 때 결과를 덧붙인다 |
| `events.log` | 사람이 읽는 시간순 기록: 상태 전이, 명령, 알람, 경고, 오류 | 일이 생길 때마다 |
| `samples.csv` | 고속 측정값(3절) | 샘플마다. 비동기로 쓴다 |
| `summary.json` | 읽기 속도, 누락 수, 축별 평균·표준편차·최소·최대 | 끝날 때 |

## 2. run.json — 실행 정보

| 항목 | 예 |
|---|---|
| 실행 ID, 시험 ID | `20261212_101500_s01_static`, `EXP-F06-01` |
| 시작·종료 시각 | ISO 8601, KST |
| 실행 명령 | `ros2 run paving_flatten ... --ros-args ...` 전체 |
| 브랜치·커밋·미커밋 변경 | `feat/part1-flatten`, 커밋 해시, `git status --short` 결과 |
| 환경 | 실기 / 모의, 로봇 모델(m0609), 로봇 IP, ROS 배포판 |
| 설정 전체 | 파라미터와 설정 파일 내용 사본(힘 한계, 속도, 깊이, 영역) |
| 툴·TCP | 등록 이름(`set_tool`, `set_tcp`)과 값 |
| 좌표계·단위 | 측정값마다 좌표계(base/tool)와 단위(N, N·m, mm, deg) |
| 수집 경로 | 실제로 쓴 경로(3절의 A·B·C)와 요청한 주기 |
| 종료 결과 | 정상 / 알람(코드) / 사용자 정지 / 예외. 실패했으면 마지막 상태와 마지막 샘플 번호 |

## 3. samples.csv — 측정값

### 수집 경로 (우선순위)

| 경로 | 방법 | 얻는 것 | 비고 |
|---|---|---|---|
| A | 서비스 `/dsr01/realtime/read_data_rt`를 반복 조회 | `RobotStateRt` 전체: 모든 토크 채널, 외력, 위치·속도, 상태 | 기본 경로. 달성 주기는 1단계에서 잰다 |
| B | 서비스 `/dsr01/aux_control/get_tool_force` (`ref` = tool) | 툴 좌표계 기준 6축 힘·모멘트 | A의 `external_tcp_force` 좌표계를 확인하는 대조용 |
| C | 제어기 RT 토픽 `/rt_topic/<필드>` (기본 10 ms) | 고른 필드를 100 Hz로 | `ws_dsr` 원본 설정(`use_rt_topic_pub: false`)을 바꿔야 한다. 원본 저장소라 팀 합의 없이 바꾸지 않는다. A가 너무 느릴 때만 제안한다 |

### 열 구성

| 묶음 | 열 | 단위 |
|---|---|---|
| 시각 | `seq`, `t_wall`(벽시계), `t_mono`(PC 단조 시계), `t_robot`(`time_stamp`), `dt`, `miss`(주기 초과 표시) | s |
| 공정 | `state`(실험 상태), `stroke`(당기기 번호) | — |
| 위치 | `tcp_x..tcp_rz`(`actual_tcp_position`), `q1..q6`(`actual_joint_position`), `qd1..qd6`(`actual_joint_velocity`) | mm, deg, deg/s |
| 힘 | `ext_fx..ext_mz`(`external_tcp_force`), `raw_ft_*`(`raw_force_torque`), 경로 B 사용 시 `tool_fx..tool_mz` | N, N·m |
| 관절 토크 | `actual_joint_torque`, `raw_joint_torque`, `external_joint_torque`, `actual_motor_torque`, `target_motor_torque`, `gravity_torque` 각각 6축(`j1..j6`) | N·m |
| 상태 | `joint_temperature` 6축, `robot_mode`, `robot_state`, `control_mode`, `operation_speed_rate` | °C, — |

- 토크 채널의 뜻(저장소 규칙): `target_motor_torque`는 지령, `raw_joint_torque`는 보정된 센서값, `actual_joint_torque`는 제어기 추정값, `actual_motor_torque`는 전류에서 환산한 값이다.
- 판 중심 기준 Mz와 y_c 같은 계산값은 원본 CSV에 섞지 않는다. 분석 단계에서 `derived.csv`로 따로 만든다.
- 얻지 못한 채널은 빈칸으로 두지 않는다. `run.json`의 `unavailable` 목록에 적는다.

## 4. 기록 방식

- 측정 루프는 샘플을 큐에 넣기만 한다. 파일 쓰기는 별도 스레드가 맡아서 측정 주기에 영향을 주지 않는다. 1초마다 디스크에 반영(flush)한다.
- 시작할 때 파일 4개를 열고 머리글을 쓴 뒤, 첫 샘플이 들어왔는지 확인하고 나서 동작을 시작한다.
- Ctrl+C, 알람, 예외가 나도 `finally`에서 남은 큐를 비우고, `run.json`에 종료 결과와 마지막 상태를 기록한 뒤 닫는다.
- 로봇 정지 명령은 로그 쓰기보다 먼저 실행한다. 로그가 실패해도 정지는 지연되지 않는다.

## 5. 첫 실행 점검 (1단계에서 확인)

- [ ] 폴더와 파일 4개가 생기고 열린다
- [ ] `samples.csv`의 모든 토크·힘 열에 값이 있다. 비어 있는 채널은 `unavailable`에 적혀 있다
- [ ] `summary.json`의 달성 주기와 누락 수가 `events.log`와 맞다
- [ ] `run.json`에 종료 결과가 있다. Ctrl+C로 중단한 실행에도 있어야 한다
- [ ] 손으로 툴을 X·Y·Z 방향으로 각각 눌러 `external_tcp_force`의 좌표계(base/tool)와 부호를 확인한다. 결과를 이 문서에 적는다

## 6. 단계 문서와 연결

단계 문서 `steps/NN_*.md`의 결과 칸에 아래를 적는다.

| 실행 ID | 시험 ID | 조건 | 핵심 수치 | 판정 |
|---|---|---|---|---|
| `20261212_101500_s01_static` | EXP-F06-01 | 정지, 그리퍼만 | 주기 ○ Hz, Fx σ ○ N, Mz σ ○ N·m | 통과 / 재시험 |
