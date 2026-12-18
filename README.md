<div align="center">

# 로봇팔의 바닥 평탄화와 보도블록 포설

**보도마다 30곳의 높이를 측정해 스크래퍼의 쓸기 경로를 계획합니다.**<br>
블록이 경계석이나 앞줄에 닿을 때의 힘을 감지해 위치를 맞추고, 롤러로 단차를 검사합니다.

![ROS 2 Jazzy](https://img.shields.io/badge/ROS_2-Jazzy-22314E)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Doosan M0609와 OnRobot RG2](https://img.shields.io/badge/Doosan_M0609-OnRobot_RG2-146B63)
[![ROS 패키지별 라이선스](https://img.shields.io/badge/ws__cobot1-MIT_%C2%B7_Apache--2.0-59636E)](#라이선스)

[시공 순서도](#시공-순서도) · [검증 결과](#검증-결과) · [단차 판정](#단차-판정) · [빠른 시작](#빠른-시작) · [실행 옵션](#실행-옵션) · [FAQ](#faq)

<a href="docs/images/demonstration/paving-demo.gif"><img src="docs/images/demonstration/paving-demo.gif" width="720" alt="재고와 바닥 높이를 확인하고 계획한 경로를 따라 바닥을 고른 뒤, 다짐판으로 다지고 경계석과 앞줄에 맞춰 블록 24장을 놓고 롤러로 검사하는 실물 시연"></a>

양쪽 보도 정밀 모드 · 1차 실물 시연 (배속)<br>
**[▶ 스크래퍼 평탄화와 블록 포설 · 25초 MP4](docs/images/demonstration/paving-demo.mp4)**

블록 **24장 모두 합격** · 최대 높이 편차 **1.17 mm**

</div>

## 시공 순서도

```mermaid
sequenceDiagram
    participant O as 작업자
    participant R as M0609 · RG2
    participant T as 시공 트레이
    participant M as 단차 검사 및 기록
    O->>R: 구역 선택 및 작업 시작
    R-->>O: ① 적재대 4곳 재고 표시
    R->>T: ② 보도별 30곳 높이 측정
    R->>T: ③ 스크래퍼 경로 계획 및 평탄화
    R->>T: ④ 다짐판으로 바닥 다지기
    R->>T: ⑤ 접촉을 감지해 블록 정렬·안착
    R->>M: ⑥ 롤러 측정값 전달
    alt 허용 범위 이내
        M-->>O: 칸별 편차와 합격 결과 표시
    else 허용 범위 초과
        M-->>O: 불합격 위치와 편차 표시
        O->>M: 재설치 요청·승인·정지 중 선택
    end
```

<table>
  <tr>
    <td align="center" valign="top" width="33%">
      <a href="docs/images/demonstration/01-stock.gif"><img src="docs/images/demonstration/01-stock.gif" width="100%" alt="그리퍼가 적재대 위 블록에 차례로 닿는 모습"></a><br>
      <sub><b>① 재고 확인</b></sub><br>
      <sub>적재대 4곳</sub>
    </td>
    <td align="center" valign="top" width="33%">
      <a href="docs/images/demonstration/02-height.gif"><img src="docs/images/demonstration/02-height.gif" width="100%" alt="스크래퍼 날을 내렸다가 들어 올리며 골재 높이를 재는 모습"></a><br>
      <sub><b>② 높이 측정</b></sub><br>
      <sub>보도별 30곳</sub>
    </td>
    <td align="center" valign="top" width="33%">
      <a href="docs/images/demonstration/03-sweep.gif"><img src="docs/images/demonstration/03-sweep.gif" width="100%" alt="스크래퍼로 수북한 골재를 밀어 펴는 모습"></a><br>
      <sub><b>③ 바닥 평탄화</b></sub><br>
      <sub>쓸기 경로 계획</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top" width="33%">
      <a href="docs/images/demonstration/04-tamp.gif"><img src="docs/images/demonstration/04-tamp.gif" width="100%" alt="다짐판으로 고른 바닥을 두드리는 모습"></a><br>
      <sub><b>④ 다지기</b></sub><br>
      <sub>6곳에 각 5회</sub>
    </td>
    <td align="center" valign="top" width="33%">
      <a href="docs/images/demonstration/05-place.gif"><img src="docs/images/demonstration/05-place.gif" width="100%" alt="그리퍼로 블록을 기울여 모서리부터 끼우는 모습"></a><br>
      <sub><b>⑤ 블록 포설</b></sub><br>
      <sub>접촉 감지·정렬</sub>
    </td>
    <td align="center" valign="top" width="33%">
      <a href="docs/images/demonstration/06-roller.gif"><img src="docs/images/demonstration/06-roller.gif" width="100%" alt="블록 윗면을 따라 롤러를 굴리는 모습"></a><br>
      <sub><b>⑥ 롤러 검사</b></sub><br>
      <sub>편차·기울기</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>블록 포설은 줄마다 어떻게 달라지나요?</b></summary>

보도 한쪽에 **4줄 × 3장**씩 놓습니다. [통합 실행](ws_dsr/src/rokey/launch/block_place_hmi.launch.py)의 기본 설정에서 로봇은 [접촉력을 감지해 블록 위치를 조정](ws_dsr/src/rokey/rokey/block_place_stock.py)합니다.

| 작업 단계 | 위치 보정 | 후속 동작 |
| --- | --- | --- |
| 집기 | 그리퍼가 걸리면 접촉 방향 추정 | **5 mm**씩 옮겨 최대 **2회** 재시도 |
| 1~3줄 | **12°** 기울여 경계석 또는 앞줄에 맞춤 | 뒤에서 밀고 윗면 **가운데**를 누름 |
| 4줄 | 수평으로 놓고 뒤와 옆에서 밀어 정렬 | 윗면 **뒤쪽과 가운데**를 차례로 누름 |

- **집기** 중 접촉 방향을 알 수 없거나 계속 걸리면 작업자가 재시도·건너뛰기·정지 중 하나를 선택합니다.
- **첫 줄**은 경계석, **2~3줄**은 앞줄 블록을 기준으로 삼습니다. 접촉을 감지하지 못하면 좌표를 기준으로 놓습니다.
- **아래쪽 보도 마지막 칸**은 스크래퍼 받침과 가까워 블록을 놓은 뒤 옆에서 미는 동작을 생략합니다.

</details>

<details>
<summary><b>제어 화면에서 시공을 시작하면 각 노드는 어떻게 동작하나요?</b></summary>

작업자가 제어 화면(HMI)에서 위쪽·아래쪽·양쪽 보도를 선택합니다. 양쪽을 선택하면 위쪽 1–12번, 아래쪽 13–24번 순으로 설치하고 검사합니다.

```mermaid
sequenceDiagram
    participant H as 작업자 HMI
    participant W as 작업 노드
    participant F as 평탄화 노드
    participant I as 검사 노드
    H->>W: 구역과 허용 단차를 적용하고 시작
    W->>W: ① 적재대 네 곳의 높이로 수량 계산
    W->>F: ② 스크래퍼 평탄화 요청
    F-->>W: 스크래퍼 작업 완료
    W->>F: 다지기 요청
    F-->>W: 다짐판 작업 완료
    W->>I: ③ 블록을 놓을 때마다 칸 번호와 설치 결과 전달
    W->>I: ④ 구역별 롤러 검사 요청
    I-->>H: 칸별 높이 편차와 판정 표시
```

| 공정 | 로봇이 하는 일 | 설정과 예외 처리 |
| --- | --- | --- |
| [적재대 확인](ws_dsr/src/rokey/rokey/block_place_stock.py) | 네 기둥의 맨 위 높이를 재서 남은 블록 수를 계산합니다. | 수량이 부족하면 보충 후 재측정하거나 남은 수량으로 진행합니다. |
| [바닥 평탄화](ws_cobot1/src/paving_scraper/paving_scraper/scraper_node.py) | 스크래퍼로 바닥을 고른 뒤 [다짐판](ws_cobot1/src/paving_inspect/config/tamp_flat.yaml)으로 다집니다. | 고속 모드는 기본 4회 쓸고, [정밀 모드](ws_cobot1/src/paving_scraper/paving_scraper/flat_precise.py)는 쓸기 전후로 표면 30곳의 높이를 잽니다. |
| [블록 포설](ws_dsr/src/rokey/rokey/block_place_stock.py) | 경계석과 앞줄을 기준으로 블록을 정렬하고 윗면을 눌러 안착시킵니다. | [제어 화면](ws_dsr/src/rokey/rokey/hmi_link.py)에 칸별 설치 결과를 표시합니다. 롤러는 미설치 칸을 건너뜁니다. |
| [단차 검사](ws_cobot1/src/paving_inspect/paving_inspect/roller_inspect.py) | 이어진 블록 위를 롤러로 지나며 높이를 기록합니다. | 불합격 칸마다 재설치 요청, 승인, 정지 중 하나를 선택합니다. |

**정밀 모드에서는 쓸기 경로를 어떻게 계획하나요?** [경로 계획 모듈](ws_cobot1/src/paving_scraper/paving_scraper/flat_plan.py)은 30곳의 측정값으로 바닥의 높이 지도를 만듭니다. 쓸기 횟수와 각 구간의 시작점·끝점·날 높이를 바꿔 가며 골재가 어떻게 이동할지 시뮬레이션합니다. 경로별로 예상 높이 편차와 골재 유실량, 작업 시간을 비교해 실행할 경로를 정합니다.

기본 탐색 방식은 [모의 담금질](ws_cobot1/src/paving_scraper/paving_scraper/anneal.py)입니다. GCC가 없어 계산 모듈을 빌드할 수 없으면 지역 탐색으로 전환합니다.

[초기 설계 순서도](docs/parts/system/system-flowchart.md) · [작업대 평면도](docs/parts/system/작업맵/작업맵_평면도.svg) · [공구 CAD](hardware/cad/README.md) · [HMI와 ROS 2 토픽](docs/parts/hmi/README.md) · [작업 이력과 CSV](backend/app/main.py)

</details>

## 검증 결과

**1차 실물 시연에서 양쪽 보도에 설치한 24장이 모두 롤러 검사를 통과했습니다.** 작업자가 별도로 승인한 칸은 없었습니다.

| 설치 완료 | 검사 합격 | 최대 높이 편차 | 허용 범위 |
| :---: | :---: | :---: | :---: |
| **24장** | **24장** | **1.17 mm** | **±1.50 mm** |

[![1차 시연의 시공 완료 화면. 합격 24장, 작업자 통과 0장, 최대 단차 1.17 mm와 아래쪽 보도의 롤러 높이 단면](docs/images/demonstration/inspection.png)](docs/images/demonstration/inspection.png)

제어 화면(HMI)의 ‘최대 단차’는 각 보도의 평균 높이에서 가장 크게 벗어난 칸의 편차입니다. 이 시연에서는 아래쪽 보도 **20번 칸**이 평균보다 **1.17 mm** 높았습니다.

### 공정별 실기 시험

| 시험 | 조건 | 확인한 결과 |
| --- | --- | --- |
| [정밀 평탄화](docs/parts/flatten/정밀모드_flat맞춤_2026-12-17.md) | 위쪽 보도 30곳, 30 mm/s로 13회 쓸기 | 바닥 높이의 표준편차 **3.95 → 1.09 mm** · 약 **72% 감소** |
| [롤러 반복 측정](docs/parts/inspect/롤러_시험.md) | 가운데 줄 4장, 5 N 설정으로 2회 측정 | 같은 블록을 두 번 잰 높이 차가 최대 **0.22 mm**로 시험 기준 **0.50 mm** 이내 |
| [재고 확인](docs/parts/pick-place/1차통합테스트_실기검증.md) | 적재대의 빈 칸과 1장·2장 적재 상태 | 세 조건에서 수량을 각각 **0장, 1장, 2장**으로 판별 |

<details>
<summary><b>평탄화 전후 30곳의 높이 비교 그래프</b></summary>

2026년 12월 18일 위쪽 보도 시험입니다. 파란색은 쓸기 전, 주황색은 쓸기 후입니다. 표준편차는 30곳의 높이가 얼마나 고른지 나타냅니다. 쓸기 후 목표 높이 ±1.5 mm 안에 들어온 지점은 25곳입니다.

[![위쪽 보도 30곳에서 측정한 스크래퍼 작업 전후의 모래 높이와 목표 범위](https://raw.githubusercontent.com/yg-gulbi/Yarikkiri-Construction/d3261d9669b47d6ae080d0ca2bf77752fc00aeb5/logs/flatten/20261218_integration_flat/fig_upper_0819_before_after.png)](https://github.com/yg-gulbi/Yarikkiri-Construction/tree/d3261d9669b47d6ae080d0ca2bf77752fc00aeb5/logs/flatten/20261218_integration_flat)

</details>

## 단차 판정

롤러가 한 블록 위에서 기록한 높이의 **중앙값**을 그 칸의 높이로 씁니다. 각 보도에서 미설치·측정 실패 칸을 제외한 뒤 유효한 칸들의 **평균**을 기준 높이로 정합니다.

| 검사 항목 | 기본 허용 범위 | 범위를 벗어났을 때 |
| --- | --- | --- |
| 기준 높이와의 차이 | 평균 ±1.5 mm | 해당 칸을 표시합니다. HMI에서 적용한 허용값이 우선합니다. |
| 인접 블록 간 단차 | 상하좌우 이웃과 2.0 mm 이하 | 평균에서 더 먼 칸을 표시합니다. 편차가 같으면 높은 칸을 표시합니다. |
| 블록 한 개의 기울기 | 측정 구간 양 끝의 높이 차 2.0 mm 이하 | 양 끝 8 mm 구간의 중앙값을 비교해 기울어진 칸을 표시합니다. |

예를 들어 이웃한 두 칸이 평균보다 각각 **1.3 mm 높고 1.0 mm 낮으면** 둘 다 평균 기준을 통과합니다. 하지만 두 칸의 단차가 **2.3 mm**이므로 이웃 검사에서 높은 쪽이 불합격합니다. [판정 코드](ws_cobot1/src/paving_inspect/paving_inspect/step_eval.py) · [설정값](ws_cobot1/src/paving_inspect/config/inspect.yaml)

## 빠른 시작

**로봇이나 ROS 2 없이** 가상 롤러로 검사 로직을 시험할 수 있습니다. Ubuntu 24.04와 Python 3.12에서 확인했습니다.

**1. 환경 준비**

```bash
git clone https://github.com/yg-gulbi/Yarikkiri-Construction.git
cd Yarikkiri-Construction
sudo apt install python3-pytest python3-yaml
```

**2. 롤러 검사** · 저장소 루트에서 실행합니다.

```bash
(
  cd ws_cobot1/src &&
  PYTHONPATH=paving_common:paving_inspect \
    python3 -m pytest -q paving_inspect/test/test_roller_inspect.py
)
```

기준 결과는 **`21 passed`**입니다. [모의 시험](ws_cobot1/src/paving_inspect/test/test_roller_inspect.py)은 평평한 12칸이 모두 통과하는지, 7번을 2.5 mm 높이면 그 칸만 불합격하는지, 5번이 기울거나 블록이 빠졌을 때 원인을 구분하는지 확인합니다.

**3. 통합 실행 옵션 조회** · ROS 2 Jazzy가 설치된 PC에서 노드를 시작하지 않고 설정을 확인합니다.

```bash
source /opt/ros/jazzy/setup.bash
ros2 launch ws_dsr/src/rokey/launch/block_place_hmi.launch.py --show-args
```

> [!WARNING]
> `--show-args`를 빼면 로봇 작업 노드가 실행됩니다. `bringup:=false`는 이미 실행 중인 드라이버에 연결하는 설정입니다. 실기 전 [실행 전 점검 기록](READ_BEFORE_RUN.md)과 [현재 통합 런치](ws_dsr/src/rokey/launch/block_place_hmi.launch.py)를 함께 확인하세요.

<details>
<summary><b>소프트웨어 시험 200건의 재현 방법과 실패 1건</b></summary>

2026-12-18 기준 커밋 `68f256a`에서 공통 모듈·검사·평탄화 시험 **199건 통과, 1건 실패**입니다. 빠른 시작의 21건을 포함합니다. ROS 2 Jazzy, Python 3.12, pytest, PyYAML, GCC를 사용합니다.

```bash
source /opt/ros/jazzy/setup.bash
(
  cd ws_cobot1/src &&
  PYTHONPATH="paving_common:paving_inspect:paving_scraper:$PYTHONPATH" \
    python3 -m pytest -q paving_common/test paving_inspect/test paving_scraper/test
)
```

[다짐 설정](ws_cobot1/src/paving_inspect/config/tamp_flat.yaml#L90)의 `tap.abort_force_n`은 80 N이고 [설정 검증 시험](ws_cobot1/src/paving_inspect/test/test_tamp_flat.py#L219)은 60 N을 기대합니다. [변경 커밋](https://github.com/yg-gulbi/Yarikkiri-Construction/commit/94d03185c1b5a831bbbd0a8f128968fba087d1a5)에서 설정과 HMI 감시값을 함께 바꿨고 시험의 기대값은 유지됐습니다.

</details>

## 실행 옵션

[통합 런치](ws_dsr/src/rokey/launch/block_place_hmi.launch.py)의 기본값입니다. 로봇 환경은 [Doosan·RG2 설치 안내](docs/ws_dsr/README.md)에서 확인할 수 있습니다.

| 인자 | 기본값 | 동작 |
| --- | --- | --- |
| `area` | `upper` | 위쪽 `upper`, 아래쪽 `lower`, 양쪽 `both`. HMI에서 적용한 구역이 우선합니다. |
| `flat` | `true` | 평탄화와 다지기를 함께 실행합니다. 고속·정밀 모드는 HMI에서 선택합니다. |
| `inspect` | `true` | 블록 설치 후 롤러로 검사합니다. |
| `web` · `web_port` | `true` · `8000` | 읽기 전용 [관제 화면](frontend/src/index.html)과 [작업 이력](frontend/src/history.html)을 제공합니다. |
| `db` | `true` | [기록 노드](ws_cobot1/src/paving_hmi/paving_hmi/db_logger.py)가 SQLite에 작업과 알람을 저장합니다. |
| `bringup` | `false` | `true`로 설정하면 실물 로봇 드라이버도 함께 시작합니다. |

## FAQ

<details>
<summary><b>불합격 칸을 승인하거나 재설치를 요청하면 어떻게 되나요?</b></summary>

[검사 노드](ws_cobot1/src/paving_inspect/paving_inspect/inspector.py)는 측정 판정과 작업자 선택을 따로 기록합니다. 승인해도 불합격 기록은 남습니다. 재설치 요청은 해당 칸에 기록되며 로봇이 자동으로 블록을 교체하지 않습니다.

</details>

<details>
<summary><b>다지기 노드를 따로 실행해야 하나요?</b></summary>

통합 실행에서는 `scraper_node`가 평탄화와 다지기를 차례로 처리합니다. 별도 `tamp_flat` 노드를 함께 띄우면 두 노드가 같은 요청을 받습니다. [통합 변경 기록](docs/parts/flatten/다지기_평탄화노드합침_2026-12-18.md)

</details>

<details>
<summary><b>웹에서 로봇을 조작하거나 결과를 내려받을 수 있나요?</b></summary>

조작은 HMI에서 합니다. 웹에서는 `/`에서 현재 상태를 보고 `/history`에서 저장된 작업을 조회합니다. `/api/results`는 마지막 완료 작업의 칸별 결과를 CSV로 제공합니다. [웹 API](backend/app/main.py)

</details>

### 라이선스

`ws_cobot1`의 패키지별 라이선스는 [공통 모듈](ws_cobot1/src/paving_common/package.xml)·[검사](ws_cobot1/src/paving_inspect/package.xml)가 Apache-2.0, [평탄화](ws_cobot1/src/paving_scraper/package.xml)·[HMI](ws_cobot1/src/paving_hmi/package.xml)·[재고 측정](ws_cobot1/src/paving_stock/package.xml)이 MIT입니다.

[요구사항과 설계](docs/README.md) · [개발 및 시험 기록 원칙](docs/development-evidence.md) · [팀 마일스톤](https://app.notion.com/p/432a62bb32db81bd83c4cfeefe6073a4?v=432a62bb32db817abc6b000c89c5d28d)
