# 출처와 확인 범위

[연표](index.md) · [실행 대장](runs.md) · [검산 방법](06-audit.md) · [커밋](commits.md) · [증거 번호](#reference) · [팀 노션](#notion) · [시험 파일](#other)

2026년 12월 8~16일의 작업 중 20:08:07에 기록된 팀 저장소의 [실기 보관판](https://github.com/yg-gulbi/c-1/commit/4aaf831)까지 반영했다. 시간은 KST다. 실험은 센서 원본·당시 설정·실행 사건을 먼저 보고 커밋·사용자 관찰·팀 기록과 대조했다. 의도와 역할은 사용자 발언과 담당표를 우선했다.

| 대상 | 확인한 범위와 주의점 |
|---|---|
| 실행 원장 | 본체와 Git 로그 보관판 `9cd02b3` 및 구 해석판 `c36081d`의 `logs/flatten`을 대조했다. CSV 압축은 풀어 SHA-256을 비교했다. 이름이 같은 파일 중 내용 차이는 `20261216_065922_s05_roll/analysis.md` 1건이다. 추가 확인 절이 있는 [본체](../../../../logs/flatten/20261216_065922_s05_roll/analysis.md)를 우선했다. |
| 저장소 | 20:08 기준 로컬 전체 참조 358개 커밋. 실행판 `f083ca9`, V2 실험 `fec354a`, 계획기 `9dde412`. 팀 `jhk`·`jhkzzinmak`·`chan`의 문서·일부 소스를 대조했다. 원격 최신 상태 전수 확인과 서버 설치본 확인은 범위 밖이다. |
| [제작·출력](02-hardware.md#sources) | 관련 제작 로그 253개를 검색하고 같은 내용은 SHA-256으로 대조했다. [기초 작업](01-foundation.md#sources)의 실습, 설계, 중앙 변경 로그와 Slack 두 채널의 사용자 게시물 25건 중 프로젝트 근거를 반영했다. |
| 대화와 보조 자료 | Claude·Codex의 C-1 작업 경로 대화와 중앙 학습·사건 메모, ROS 및 빌드 로그를 선별했다. 12/15~16 발언은 Claude `51a907d4` 443행, `80c3ec5b` 634·709행, `383fab14` 1018·2514·2758·3360·3640·4068·4131행, `9dc7ff72` 373·476·1500·2085·2108·2353·2718행 등을 대조했다. 식별자는 파일명 앞 8자다. |
| 임시 폴더 | `/tmp` 복제본과 pytest·e2e·합성 입력을 별도 점검했다. `141203_s05_map`의 오프라인 성공과 `141206_s05_map`의 미완주 입력 거부, `214739·214740·215459·215500·215517`의 e2e와 다음 날 `065047`의 iters 등은 프로젝트 원장 474건 밖이다. |
| 한계 | 이 PC의 상대 위치를 유지해야 외부 작업 트리·제작 폴더·무시된 로그 링크가 열린다. GitHub·Notion·Slack은 권한이 필요하다. 팀 #63은 [보존된 표](https://github.com/yg-gulbi/c-1/blob/679a243/docs/parts/flatten/힘로그_2026-12-16.md)를 썼다. 미전송 서버 파일·삭제 자료·원 DB·녹화 전체의 완전성은 확인할 수 없다. |

<a id="checks"></a>
## 이번 대조의 검증 파일

12월 16일 저녁 추가분은 [29개 실행 원본과 커밋 재집계](../../../../logs/c1_ppt_review_20261216/full-ledger2.log), [실측 3종 검산](../../../../logs/c1_ppt_review_20261216/late.log), [실기 전후표](plans-field.csv)에 남겼다. 18:42의 진행 중 사본을 같은 실행의 완성본으로 대체했다. 이전 집계의 445개 ID와 323개 커밋은 17:35 당시 수치다.

이 PC의 Git 제외 폴더 `logs/history_audit_20261216/`에 첫 실행 오류와 후속 검증을 보존했다. 과거 자료만 읽었다. 실기와 시뮬레이터를 구동하지 않았다.

- [브랜치와 미커밋 상태](../../../../logs/history_audit_20261216/survey.log) · [보관판 대조](../../../../logs/history_audit_20261216/scan.log) · [1차 검산](../../../../logs/history_audit_20261216/an.log) · [수정 재실행](../../../../logs/history_audit_20261216/an2.log) · [계측·상태](../../../../logs/history_audit_20261216/results.txt) · [원장](../../../../logs/history_audit_20261216/ledger.log)
- [기획과 인계](../../../../logs/history_audit_20261216/foundation.log) · [제작](../../../../logs/history_audit_20261216/cad-check.log) · [초기 실기](../../../../logs/history_audit_20261216/field.log) · [반복 차이](../../../../logs/history_audit_20261216/compare.log) · [팀 #63](../../../../logs/history_audit_20261216/team.log) · [모의 100개](../../../../logs/history_audit_20261216/graphs.log)
- [정책 변환 후 계획 대조](../../../../logs/history_audit_20261216/export.log) · [문서와 링크](../../../../logs/history_audit_20261216/verify.log) · [화면 검증](../../../../logs/history_audit_20261216/browser.log)

<!-- auto -->

<a id="reference"></a>
## 증거 번호와 사건별 원문

### 시험 근거 · 24건

- [E1 읽기주기 잡음](../evidence/E1_읽기주기_잡음.md)
- [E2 힘부호](../evidence/E2_힘부호.md)
- [E3 날끝밀기 yc](../evidence/E3_날끝밀기_yc.md)
- [E4 정지반복](../evidence/E4_정지반복.md)
- [E5 날강성](../evidence/E5_날강성.md)
- [E6 무효측정](../evidence/E6_무효측정.md)
- [E7 복귀후 기준값](../evidence/E7_복귀후_기준값.md)
- [E8 모의 지도방법](../evidence/E8_모의_지도방법.md)
- [E9 x565 계단 AB신호](../evidence/E9_x565_계단_AB신호.md)
- [E10 깊이시험 실측윗면](../evidence/E10_깊이시험_실측윗면.md)
- [E11 자갈윗면 찍기](../evidence/E11_자갈윗면_찍기.md)
- [E12 공중 sweep](../evidence/E12_공중_sweep.md)
- [E13 Fx계단 관절3각도](../evidence/E13_Fx계단_관절3각도.md)
- [E14 좌우쏠림 1차](../evidence/E14_좌우쏠림_1차.md)
- [E15 높이지도 1차](../evidence/E15_높이지도_1차.md)
- [E16 높이지도 2차](../evidence/E16_높이지도_2차.md)
- [E17 간단평탄화 한쪽쓸기](../evidence/E17_간단평탄화_한쪽쓸기.md)
- [E18 힘값 끊김 원인](../evidence/E18_힘값_끊김_원인.md)
- [E19 계획 시뮬레이션 연구](../evidence/E19_계획_시뮬레이션_연구.md)
- [E20 계획 방법 비교](../evidence/E20_계획_방법_비교.md)
- [E21 평탄화 시도 1-11차](../evidence/E21_평탄화_시도_1-11차.md)
- [E22 실행결과 분류 12-11 12-13](../evidence/E22_실행결과_분류_12-11_12-13.md)
- [E23 노트북 서버 네트워크 비교](../evidence/E23_노트북_서버_네트워크_비교.md)
- [E24 롤러 실험표](../evidence/E24_롤러_실험표.md)

### 단계별 설계 · 10건

- [01 힘토크 읽기](../steps/01_힘토크_읽기.md)
- [02 재료 판폭](../steps/02_재료_판폭.md)
- [03 TCP 툴무게](../steps/03_TCP_툴무게.md)
- [04 한줄 당기기](../steps/04_한줄_당기기.md)
- [05 좌우 쏠림](../steps/05_좌우_쏠림.md)
- [07 높이 지도](../steps/07_높이_지도.md)
- [09a 간단 평탄화](../steps/09a_간단_평탄화.md)
- [10 롤러 측정](../steps/10_롤러_측정.md)
- [11 통합 평탄화](../steps/11_통합_평탄화.md)
- [12 롤러 힘 근거](../steps/12_롤러_힘_근거.md)

### 트러블슈팅 · 26건

- [2026-12-11-재료가-모래가-아닌-6mm-자갈](../troubleshooting/2026-12-11-재료가-모래가-아닌-6mm-자갈.md)
- [2026-12-11-전체-길이-당기기가-지도를-바꿈](../troubleshooting/2026-12-11-전체-길이-당기기가-지도를-바꿈.md)
- [2026-12-12-A신호-Fx-계단](../troubleshooting/2026-12-12-A신호-Fx-계단.md)
- [2026-12-12-깊이시험-앞줄-홈과-자갈-두께](../troubleshooting/2026-12-12-깊이시험-앞줄-홈과-자갈-두께.md)
- [2026-12-12-날-밀림-기준값-잔류](../troubleshooting/2026-12-12-날-밀림-기준값-잔류.md)
- [2026-12-12-먼쪽-끝-25mm-못-쓸음](../troubleshooting/2026-12-12-먼쪽-끝-25mm-못-쓸음.md)
- [2026-12-12-빈-그리퍼-툴무게-이름-오류](../troubleshooting/2026-12-12-빈-그리퍼-툴무게-이름-오류.md)
- [2026-12-12-상위-ok와-하위-실패](../troubleshooting/2026-12-12-상위-ok와-하위-실패.md)
- [2026-12-12-스크래퍼-정지하중-미기록](../troubleshooting/2026-12-12-스크래퍼-정지하중-미기록.md)
- [2026-12-12-스크래퍼-파지-홈-간섭](../troubleshooting/2026-12-12-스크래퍼-파지-홈-간섭.md)
- [2026-12-12-윗면-높이-판정-오차](../troubleshooting/2026-12-12-윗면-높이-판정-오차.md)
- [2026-12-12-작업맵-좌표와-날-벽-닿음](../troubleshooting/2026-12-12-작업맵-좌표와-날-벽-닿음.md)
- [2026-12-12-좌우쏠림-y c-크기-불일치](../troubleshooting/2026-12-12-좌우쏠림-y_c-크기-불일치.md)
- [2026-12-12-파지-실패-후-인양](../troubleshooting/2026-12-12-파지-실패-후-인양.md)
- [2026-12-12-힘-부호-판정-오류](../troubleshooting/2026-12-12-힘-부호-판정-오류.md)
- [2026-12-12-힘값-응답지연-끊김](../troubleshooting/2026-12-12-힘값-응답지연-끊김.md)
- [2026-12-13-USB랜어댑터-끊김](../troubleshooting/2026-12-13-USB랜어댑터-끊김.md)
- [2026-12-13-롤러-자갈-밀어냄과-벽-간섭](../troubleshooting/2026-12-13-롤러-자갈-밀어냄과-벽-간섭.md)
- [2026-12-13-상위-정지명령-실패](../troubleshooting/2026-12-13-상위-정지명령-실패.md)
- [2026-12-13-쓸기-높이-책정](../troubleshooting/2026-12-13-쓸기-높이-책정.md)
- [2026-12-13-자갈-끌림-offset](../troubleshooting/2026-12-13-자갈-끌림-offset.md)
- [2026-12-14-쓸기-모래-경계밖-튐](../troubleshooting/2026-12-14-쓸기-모래-경계밖-튐.md)
- [2026-12-14-집기시험-예상밖-쓸기](../troubleshooting/2026-12-14-집기시험-예상밖-쓸기.md)
- [2026-12-15-롤러-밖-끝점-누락](../troubleshooting/2026-12-15-롤러-밖-끝점-누락.md)
- [2026-12-16-AI-실기-오구동](../troubleshooting/2026-12-16-AI-실기-오구동.md)
- [2026-12-16-강화학습-점수차와-자동전환](../troubleshooting/2026-12-16-강화학습-점수차와-자동전환.md)

<a id="notion"></a>
## 팀 노션 문서 지도

[팀 documents](https://app.notion.com/p/aaba62bb32db82669dd48153989dbf5a) 72행의 제목과 유형을 조회했다. 직접 본문을 조회한 39개 문서를 연결했다. 첨부파일 전부의 내용을 검증했다는 의미는 아니다.

- [00. 블록 포설 시스템 운영 시나리오 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db815c9ddedfba16a152cd)
- [00. 통합 설계 변경 이력 · v2.0](https://app.notion.com/p/437a62bb32db81ff9098e667999a20c6)
- [00. BR](https://app.notion.com/p/432a62bb32db80959929da75a956c087)
- [00. SR · v2.0 · 2차 통합 개정안](https://app.notion.com/p/437a62bb32db81e3bb5cea10e1e3b1f1)
- [00.개발_concept](https://app.notion.com/p/432a62bb32db8087a40bd3d0fe3ad134)
- [01. 시스템 아키텍처 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db8145b04ac903e7647470)
- [02. 하드웨어 구성과 작업맵 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db81fb9a34e72ac09c7ca2)
- [03. 네트워크 구성 · v1.0 · 1·2차 공통](https://app.notion.com/p/437a62bb32db81c6aea3e484a07254ee)
- [04. ROS 2 노드 구성 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db814ebf90caebbe8395c8)
- [05. 토픽·서비스·액션 인터페이스 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db81f79098e37864a65579)
- [06. 공정 순서와 재개 조건 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db8145add2d7ffb9f7b9c3)
- [07. 파트별 상세설계 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db816cbec7eb264adf688b)
- [08. 예외 처리와 작업자 선택 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db81559595da58c7dbb99a)
- [09. HMI와 웹 화면 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db81f39ba4d892fac2518e)
- [10. SR 추적과 통합 시험 · v2.0 · 2차 통합안](https://app.notion.com/p/437a62bb32db81198202dbe69eebd9c6)
- [99. 07 파트별 상세설계 · v1.0 · 1차 통합](https://app.notion.com/p/437a62bb32db8114bc41e239af97b2a5)
- [99. 10 SR 추적과 통합 시험 · v1.0 · 1차 통합](https://app.notion.com/p/437a62bb32db819eb512dd218a1ff2ca)
- [99. SR · 통합 전 원본 · 12월 11일](https://app.notion.com/p/432a62bb32db80d78b62f8fc023d4ba7)
- [99. SR · v1.0 · 1차 통합 개정안](https://app.notion.com/p/437a62bb32db81f5af4ff486a1f27db3)
- [99. SR별 담당 및 시험 계획표 · 기존 원본](https://app.notion.com/p/432a62bb32db81a09a18fa23ec3c78d3)
- [수정될 기능사항_log_vr2](https://app.notion.com/p/433a62bb32db80b1b547f11fd2311dff)
- [2026.12.10 벽돌 포설 아이디어에 대한 feedback](https://app.notion.com/p/432a62bb32db80b297f2ef62d71b31ca)
- [2026.12.11 벽돌 포설 아이디어에 대한 feedback ](https://app.notion.com/p/433a62bb32db809e9088d779e7a0066c)
- [프로젝트 계획 시 중요사항](https://app.notion.com/p/433a62bb32db801694aef22efa23d46f)
- [하드웨어(장비, 환경, 부품배치) 구성](https://app.notion.com/p/432a62bb32db805492d1dec94e9c8ad7)
- [아이디어 dummy(시스템 설계 이후 개발에 돌입된 후 추가적으로 구현하고 싶은 상상의 나래를 펼치는 페이지)](https://app.notion.com/p/432a62bb32db807e89b6f4307e5e5174)
- [구매 예정 목록](https://app.notion.com/p/432a62bb32db800885aff697a6a353f1)
- [2026.12.14 로봇 툴 설정과 토크 이상값 처리에 대한 feedback](https://app.notion.com/p/437a62bb32db817284dcfdccfbbfbc89)
- [평탄화 2차 · 힘 판정 데이터 조사 (251점 선별·신호 특성)](https://app.notion.com/p/436a62bb32db81baba43cff979dbbcf7)
- [평탄화기능_힘신호_Fx계단_관절3각도_규명](https://app.notion.com/p/436a62bb32db81ee806fe84be311a695)
- [평탄화기능_높이지도_센싱지연_서버이전으로해결](https://app.notion.com/p/436a62bb32db81758d71f101bd405f1a)
- [평탄화 3차 · Ø64 롤러와 V5 스크래퍼 통합](https://app.notion.com/p/436a62bb32db81389356e79e3029cd1a)
- [평탄화 1차 · 기존 스크래퍼로 전체 쓸기](https://app.notion.com/p/436a62bb32db81b8baf5e967ea0f5a1a)
- [평탄화 2차 · 지형 측정과 경로 최적화](https://app.notion.com/p/436a62bb32db81f09208dc8fc0092ded)
- [로봇 실기 환경 구축 및 공구 교체 기준](https://app.notion.com/p/435a62bb32db81dd865af840027e6067)
- [평탄화 알고리즘 설계 및 선정 근거](https://app.notion.com/p/435a62bb32db8113864af0dfaacd3bb3)
- [힘·토크 기반 지형 측정 원리](https://app.notion.com/p/435a62bb32db81a3a26bd58262a2cac8)
- [평탄화 전용 공구 설계 및 제작](https://app.notion.com/p/435a62bb32db814f9d0ef5366a9c223c)
- [평탄화 실험 및 성능 검증 보고서](https://app.notion.com/p/435a62bb32db81d28ed6c623f960ab74)

<a id="other"></a>
## 실행 ID 밖의 분석과 시험 자료

각 폴더의 분석·단위시험·설계·진단 파일을 묶었다. 파일 수에는 같은 작업의 입력과 산출물이 함께 있다. 파일명은 검색용 단서이며 자동으로 성공 판정을 붙이지 않았다.

|자료 묶음|파일 수|먼저 볼 파일|
|---|---:|---|
|[20261211_184653_static](../../../../logs/flatten/20261211_184653_static/)|1|[force-static.txt](../../../../logs/flatten/20261211_184653_static/force-static.txt)|
|[20261211_184833_static](../../../../logs/flatten/20261211_184833_static/)|1|[force-static.txt](../../../../logs/flatten/20261211_184833_static/force-static.txt)|
|[20261211_sim_eval](../../../../logs/flatten/20261211_sim_eval/)|7|[convergence_after_transit_20261212.txt](../../../../logs/flatten/20261211_sim_eval/convergence_after_transit_20261212.txt) · [convergence_amp10.txt](../../../../logs/flatten/20261211_sim_eval/convergence_amp10.txt) · [convergence_amp6.txt](../../../../logs/flatten/20261211_sim_eval/convergence_amp6.txt) · [map_error_before_fix.txt](../../../../logs/flatten/20261211_sim_eval/map_error_before_fix.txt) · [pytest.txt](../../../../logs/flatten/20261211_sim_eval/pytest.txt)|
|[20261212_115346_pytest_jointlog](../../../../logs/flatten/20261212_115346_pytest_jointlog/)|2|[해석.md](../../../../logs/flatten/20261212_115346_pytest_jointlog/%ED%95%B4%EC%84%9D.md) · [pytest.txt](../../../../logs/flatten/20261212_115346_pytest_jointlog/pytest.txt)|
|[20261212_120533_jac_check](../../../../logs/flatten/20261212_120533_jac_check/)|2|[jac.py](../../../../logs/flatten/20261212_120533_jac_check/jac.py) · [run.txt](../../../../logs/flatten/20261212_120533_jac_check/run.txt)|
|[20261212_125046_pytest_tooltcp_jw](../../../../logs/flatten/20261212_125046_pytest_tooltcp_jw/)|2|[해석.md](../../../../logs/flatten/20261212_125046_pytest_tooltcp_jw/%ED%95%B4%EC%84%9D.md) · [pytest.txt](../../../../logs/flatten/20261212_125046_pytest_tooltcp_jw/pytest.txt)|
|[20261213_112435_ikin_check](../../../../logs/flatten/20261213_112435_ikin_check/)|2|[해석.md](../../../../logs/flatten/20261213_112435_ikin_check/%ED%95%B4%EC%84%9D.md) · [events.log](../../../../logs/flatten/20261213_112435_ikin_check/events.log)|
|[20261213_112703_ikin_check](../../../../logs/flatten/20261213_112703_ikin_check/)|4|[summary.json](../../../../logs/flatten/20261213_112703_ikin_check/summary.json) · [events.log](../../../../logs/flatten/20261213_112703_ikin_check/events.log) · [interpretation.md](../../../../logs/flatten/20261213_112703_ikin_check/interpretation.md) · [ikin_check.py](../../../../logs/flatten/20261213_112703_ikin_check/ikin_check.py)|
|[20261213_120018_scen_fig](../../../../logs/flatten/20261213_120018_scen_fig/)|2|[run.log](../../../../logs/flatten/20261213_120018_scen_fig/run.log) · [해석.md](../../../../logs/flatten/20261213_120018_scen_fig/%ED%95%B4%EC%84%9D.md)|
|[20261213_120044_scen_fig](../../../../logs/flatten/20261213_120044_scen_fig/)|2|[run.log](../../../../logs/flatten/20261213_120044_scen_fig/run.log) · [해석.md](../../../../logs/flatten/20261213_120044_scen_fig/%ED%95%B4%EC%84%9D.md)|
|[20261213_120415_scen_fig](../../../../logs/flatten/20261213_120415_scen_fig/)|2|[run.log](../../../../logs/flatten/20261213_120415_scen_fig/run.log) · [해석.md](../../../../logs/flatten/20261213_120415_scen_fig/%ED%95%B4%EC%84%9D.md)|
|[20261213_141423_stopn_eval](../../../../logs/flatten/20261213_141423_stopn_eval/)|4|[result.md](../../../../logs/flatten/20261213_141423_stopn_eval/result.md) · [run.log](../../../../logs/flatten/20261213_141423_stopn_eval/run.log) · [stopn_eval.png](../../../../logs/flatten/20261213_141423_stopn_eval/stopn_eval.png) · [stopn_eval.py](../../../../logs/flatten/20261213_141423_stopn_eval/stopn_eval.py)|
|[20261213_161011_gap_wired](../../../../logs/flatten/20261213_161011_gap_wired/)|2|[해석.md](../../../../logs/flatten/20261213_161011_gap_wired/%ED%95%B4%EC%84%9D.md) · [rt_latency.txt](../../../../logs/flatten/20261213_161011_gap_wired/rt_latency.txt)|
|[20261213_161214_gap_wired](../../../../logs/flatten/20261213_161214_gap_wired/)|2|[해석.md](../../../../logs/flatten/20261213_161214_gap_wired/%ED%95%B4%EC%84%9D.md) · [rt_latency.txt](../../../../logs/flatten/20261213_161214_gap_wired/rt_latency.txt)|
|[20261213_2304_MAP_DOCK](../../../../logs/flatten/20261213_2304_MAP_DOCK/)|11|[verify.log](../../../../logs/flatten/20261213_2304_MAP_DOCK/verify.log) · [cad_check.log](../../../../logs/flatten/20261213_2304_MAP_DOCK/cad_check.log) · [preflight.log](../../../../logs/flatten/20261213_2304_MAP_DOCK/preflight.log) · [render.log](../../../../logs/flatten/20261213_2304_MAP_DOCK/render.log) · [sync.log](../../../../logs/flatten/20261213_2304_MAP_DOCK/sync.log)|
|[20261213_2307_MAP_PUBLISH](../../../../logs/flatten/20261213_2307_MAP_PUBLISH/)|21|[verify.log](../../../../logs/flatten/20261213_2307_MAP_PUBLISH/verify.log) · [해석.md](../../../../logs/flatten/20261213_2307_MAP_PUBLISH/%ED%95%B4%EC%84%9D.md) · [base_merges.log](../../../../logs/flatten/20261213_2307_MAP_PUBLISH/base_merges.log) · [before.log](../../../../logs/flatten/20261213_2307_MAP_PUBLISH/before.log) · [candidate.log](../../../../logs/flatten/20261213_2307_MAP_PUBLISH/candidate.log)|
|[20261213_finish_up_sim](../../../../logs/flatten/20261213_finish_up_sim/)|4|[result.md](../../../../logs/flatten/20261213_finish_up_sim/result.md) · [cmp_finish.txt](../../../../logs/flatten/20261213_finish_up_sim/cmp_finish.txt) · [cmp_finish2.txt](../../../../logs/flatten/20261213_finish_up_sim/cmp_finish2.txt) · [live_view_test.png](../../../../logs/flatten/20261213_finish_up_sim/live_view_test.png)|
|[20261213_gap_cause](../../../../logs/flatten/20261213_gap_cause/)|14|[result.md](../../../../logs/flatten/20261213_gap_cause/result.md) · [fig_run.log](../../../../logs/flatten/20261213_gap_cause/fig_run.log) · [ping_server.log](../../../../logs/flatten/20261213_gap_cause/ping_server.log) · [fig.py](../../../../logs/flatten/20261213_gap_cause/fig.py) · [gap_rate.py](../../../../logs/flatten/20261213_gap_cause/gap_rate.py)|
|[20261213_method_cmp](../../../../logs/flatten/20261213_method_cmp/)|39|[result.md](../../../../logs/flatten/20261213_method_cmp/result.md) · [run.log](../../../../logs/flatten/20261213_method_cmp/run.log) · [summary.txt](../../../../logs/flatten/20261213_method_cmp/summary.txt) · [index.html](../../../../logs/flatten/20261213_method_cmp/local_explainer/index.html) · [anim_local.gif](../../../../logs/flatten/20261213_method_cmp/anim_local.gif)|
|[20261213_ot_plan_sim](../../../../logs/flatten/20261213_ot_plan_sim/)|4|[result.md](../../../../logs/flatten/20261213_ot_plan_sim/result.md) · [cmp.py](../../../../logs/flatten/20261213_ot_plan_sim/cmp.py) · [cmp.txt](../../../../logs/flatten/20261213_ot_plan_sim/cmp.txt) · [cmp_wall.txt](../../../../logs/flatten/20261213_ot_plan_sim/cmp_wall.txt)|
|[20261213_refactor_check](../../../../logs/flatten/20261213_refactor_check/)|14|[result.md](../../../../logs/flatten/20261213_refactor_check/result.md) · [run.log](../../../../logs/flatten/20261213_refactor_check/run.log) · [offset_compare.log](../../../../logs/flatten/20261213_refactor_check/offset_compare.log) · [baseline_old.py](../../../../logs/flatten/20261213_refactor_check/baseline_old.py) · [before.json](../../../../logs/flatten/20261213_refactor_check/before.json)|
|[20261213_robust_finish](../../../../logs/flatten/20261213_robust_finish/)|7|[result.md](../../../../logs/flatten/20261213_robust_finish/result.md) · [run.log](../../../../logs/flatten/20261213_robust_finish/run.log) · [summary.txt](../../../../logs/flatten/20261213_robust_finish/summary.txt) · [fig_robust_finish.png](../../../../logs/flatten/20261213_robust_finish/fig_robust_finish.png) · [runs.csv](../../../../logs/flatten/20261213_robust_finish/runs.csv)|
|[20261213_robust_pkg](../../../../logs/flatten/20261213_robust_pkg/)|6|[result.md](../../../../logs/flatten/20261213_robust_pkg/result.md) · [run.log](../../../../logs/flatten/20261213_robust_pkg/run.log) · [summary.txt](../../../../logs/flatten/20261213_robust_pkg/summary.txt) · [runs.csv](../../../../logs/flatten/20261213_robust_pkg/runs.csv) · [stdout.txt](../../../../logs/flatten/20261213_robust_pkg/stdout.txt)|
|[20261213_roller_code](../../../../logs/flatten/20261213_roller_code/)|4|[result.md](../../../../logs/flatten/20261213_roller_code/result.md) · [pytest.log](../../../../logs/flatten/20261213_roller_code/pytest.log) · [pytest_map_check.log](../../../../logs/flatten/20261213_roller_code/pytest_map_check.log) · [pytest_pick_revert.log](../../../../logs/flatten/20261213_roller_code/pytest_pick_revert.log)|
|[20261213_sim_study](../../../../logs/flatten/20261213_sim_study/)|8|[result.md](../../../../logs/flatten/20261213_sim_study/result.md) · [run.log](../../../../logs/flatten/20261213_sim_study/run.log) · [summary.txt](../../../../logs/flatten/20261213_sim_study/summary.txt) · [fig_delta_wall.png](../../../../logs/flatten/20261213_sim_study/fig_delta_wall.png) · [fig_maps.png](../../../../logs/flatten/20261213_sim_study/fig_maps.png)|
|[20261213_tcp_model](../../../../logs/flatten/20261213_tcp_model/)|2|[tcp_model.log](../../../../logs/flatten/20261213_tcp_model/tcp_model.log) · [tcp_model.py](../../../../logs/flatten/20261213_tcp_model/tcp_model.py)|
|[20261214_084411_s00_wallh](../../../../logs/flatten/20261214_084411_s00_wallh/)|1|[result.md](../../../../logs/flatten/20261214_084411_s00_wallh/result.md)|
|[20261214_084636_s00_tcpchk](../../../../logs/flatten/20261214_084636_s00_tcpchk/)|1|[result.md](../../../../logs/flatten/20261214_084636_s00_tcpchk/result.md)|
|[20261214_084932_s00_plan0](../../../../logs/flatten/20261214_084932_s00_plan0/)|4|[result.md](../../../../logs/flatten/20261214_084932_s00_plan0/result.md) · [out.txt](../../../../logs/flatten/20261214_084932_s00_plan0/out.txt) · [out_174300.txt](../../../../logs/flatten/20261214_084932_s00_plan0/out_174300.txt) · [plan0.py](../../../../logs/flatten/20261214_084932_s00_plan0/plan0.py)|
|[20261214_1007_phase_compare](../../../../logs/flatten/20261214_1007_phase_compare/)|6|[report.md](../../../../logs/flatten/20261214_1007_phase_compare/report.md) · [run.log](../../../../logs/flatten/20261214_1007_phase_compare/run.log) · [compare.json](../../../../logs/flatten/20261214_1007_phase_compare/compare.json) · [compare.py](../../../../logs/flatten/20261214_1007_phase_compare/compare.py) · [phaseCompare.png](../../../../logs/flatten/20261214_1007_phase_compare/phaseCompare.png)|
|[20261214_1034_phase2_algorithms](../../../../logs/flatten/20261214_1034_phase2_algorithms/)|5|[report.md](../../../../logs/flatten/20261214_1034_phase2_algorithms/report.md) · [run.log](../../../../logs/flatten/20261214_1034_phase2_algorithms/run.log) · [data.json](../../../../logs/flatten/20261214_1034_phase2_algorithms/data.json) · [phaseSearch.png](../../../../logs/flatten/20261214_1034_phase2_algorithms/phaseSearch.png) · [phaseSignal.png](../../../../logs/flatten/20261214_1034_phase2_algorithms/phaseSignal.png)|
|[20261214_integration_branch](../../../../logs/flatten/20261214_integration_branch/)|1|[run.log](../../../../logs/flatten/20261214_integration_branch/run.log)|
|[20261214_interactive](../../../../logs/flatten/20261214_interactive/)|1|[pytest.log](../../../../logs/flatten/20261214_interactive/pytest.log)|
|[20261214_offset_wording](../../../../logs/flatten/20261214_offset_wording/)|1|[pytest.log](../../../../logs/flatten/20261214_offset_wording/pytest.log)|
|[20261214_sidewalk_ends](../../../../logs/flatten/20261214_sidewalk_ends/)|5|[run.log](../../../../logs/flatten/20261214_sidewalk_ends/run.log) · [해석.md](../../../../logs/flatten/20261214_sidewalk_ends/%ED%95%B4%EC%84%9D.md) · [sidewalk_ends.json](../../../../logs/flatten/20261214_sidewalk_ends/sidewalk_ends.json) · [sidewalk_ends.png](../../../../logs/flatten/20261214_sidewalk_ends/sidewalk_ends.png) · [sidewalk_ends.py](../../../../logs/flatten/20261214_sidewalk_ends/sidewalk_ends.py)|
|[20261214_tool_tcp_code](../../../../logs/flatten/20261214_tool_tcp_code/)|2|[build.log](../../../../logs/flatten/20261214_tool_tcp_code/build.log) · [pytest.log](../../../../logs/flatten/20261214_tool_tcp_code/pytest.log)|
|[20261214_troubleshooting_docs](../../../../logs/flatten/20261214_troubleshooting_docs/)|1|[run.log](../../../../logs/flatten/20261214_troubleshooting_docs/run.log)|
|[20261214_ts_notion](../../../../logs/flatten/20261214_ts_notion/)|6|[run.log](../../../../logs/flatten/20261214_ts_notion/run.log) · [notion_publish.log](../../../../logs/flatten/20261214_ts_notion/notion_publish.log) · [fig.py](../../../../logs/flatten/20261214_ts_notion/fig.py) · [notion_pages.json](../../../../logs/flatten/20261214_ts_notion/notion_pages.json) · [notion_publish.py](../../../../logs/flatten/20261214_ts_notion/notion_publish.py)|
|[20261214_v2_filter_study](../../../../logs/flatten/20261214_v2_filter_study/)|13|[run.log](../../../../logs/flatten/20261214_v2_filter_study/run.log) · [해석.md](../../../../logs/flatten/20261214_v2_filter_study/%ED%95%B4%EC%84%9D.md) · [diag.log](../../../../logs/flatten/20261214_v2_filter_study/diag.log) · [replay.log](../../../../logs/flatten/20261214_v2_filter_study/replay.log) · [replay_meanref.log](../../../../logs/flatten/20261214_v2_filter_study/replay_meanref.log)|
|[20261214_v2_force_study](../../../../logs/flatten/20261214_v2_force_study/)|61|[run.log](../../../../logs/flatten/20261214_v2_force_study/run.log) · [해석.md](../../../../logs/flatten/20261214_v2_force_study/%ED%95%B4%EC%84%9D.md) · [notion_publish.log](../../../../logs/flatten/20261214_v2_force_study/notion_publish.log) · [ab_step.png](../../../../logs/flatten/20261214_v2_force_study/ab_step.png) · [ab_step.py](../../../../logs/flatten/20261214_v2_force_study/ab_step.py)|
|[20261214_v2_scraper_branch](../../../../logs/flatten/20261214_v2_scraper_branch/)|1|[pytest.log](../../../../logs/flatten/20261214_v2_scraper_branch/pytest.log)|
|[20261214_v2_scraper_integration](../../../../logs/flatten/20261214_v2_scraper_integration/)|1|[check.log](../../../../logs/flatten/20261214_v2_scraper_integration/check.log)|
|[20261214_v3_roll1a_fix](../../../../logs/flatten/20261214_v3_roll1a_fix/)|2|[해석.md](../../../../logs/flatten/20261214_v3_roll1a_fix/%ED%95%B4%EC%84%9D.md) · [pytest.log](../../../../logs/flatten/20261214_v3_roll1a_fix/pytest.log)|
|[20261214_v3_roll1a_prep](../../../../logs/flatten/20261214_v3_roll1a_prep/)|1|[check.log](../../../../logs/flatten/20261214_v3_roll1a_prep/check.log)|
|[20261214_v3_roll1b_prep](../../../../logs/flatten/20261214_v3_roll1b_prep/)|1|[pytest.log](../../../../logs/flatten/20261214_v3_roll1b_prep/pytest.log)|
|[20261214_v5_ik](../../../../logs/flatten/20261214_v5_ik/)|7|[run.log](../../../../logs/flatten/20261214_v5_ik/run.log) · [summary.json](../../../../logs/flatten/20261214_v5_ik/summary.json) · [해석.md](../../../../logs/flatten/20261214_v5_ik/%ED%95%B4%EC%84%9D.md) · [pytest.log](../../../../logs/flatten/20261214_v5_ik/pytest.log) · [band.py](../../../../logs/flatten/20261214_v5_ik/band.py)|
|[20261214_v5_tool_values](../../../../logs/flatten/20261214_v5_tool_values/)|6|[cog.log](../../../../logs/flatten/20261214_v5_tool_values/cog.log) · [combined.log](../../../../logs/flatten/20261214_v5_tool_values/combined.log) · [pick_pose.md](../../../../logs/flatten/20261214_v5_tool_values/pick_pose.md) · [pytest.log](../../../../logs/flatten/20261214_v5_tool_values/pytest.log) · [roller_pick.log](../../../../logs/flatten/20261214_v5_tool_values/roller_pick.log)|
|[20261214_v5_zero_offset](../../../../logs/flatten/20261214_v5_zero_offset/)|1|[replay.log](../../../../logs/flatten/20261214_v5_zero_offset/replay.log)|
|[20261215_1401_x_plan_explain](../../../../logs/flatten/20261215_1401_x_plan_explain/)|11|[해석.md](../../../../logs/flatten/20261215_1401_x_plan_explain/%ED%95%B4%EC%84%9D.md) · [execution.log](../../../../logs/flatten/20261215_1401_x_plan_explain/execution.log) · [preview.html](../../../../logs/flatten/20261215_1401_x_plan_explain/preview.html) · [x-sweep.html](../../../../logs/flatten/20261215_1401_x_plan_explain/x-sweep.html) · [check.cjs](../../../../logs/flatten/20261215_1401_x_plan_explain/check.cjs)|
|[20261215_far_x_652](../../../../logs/flatten/20261215_far_x_652/)|1|[pytest.log](../../../../logs/flatten/20261215_far_x_652/pytest.log)|
|[20261215_force_filter](../../../../logs/flatten/20261215_force_filter/)|3|[pytest.log](../../../../logs/flatten/20261215_force_filter/pytest.log) · [validate.log](../../../../logs/flatten/20261215_force_filter/validate.log) · [validate.py](../../../../logs/flatten/20261215_force_filter/validate.py)|
|[20261215_height_map_code](../../../../logs/flatten/20261215_height_map_code/)|2|[build.log](../../../../logs/flatten/20261215_height_map_code/build.log) · [pytest.log](../../../../logs/flatten/20261215_height_map_code/pytest.log)|
|[20261215_height_map_real](../../../../logs/flatten/20261215_height_map_real/)|2|[run.log](../../../../logs/flatten/20261215_height_map_real/run.log) · [해석.md](../../../../logs/flatten/20261215_height_map_real/%ED%95%B4%EC%84%9D.md)|
|[20261215_measure_map_test](../../../../logs/flatten/20261215_measure_map_test/)|3|[test.log](../../../../logs/flatten/20261215_measure_map_test/test.log) · [test_7points.log](../../../../logs/flatten/20261215_measure_map_test/test_7points.log) · [test.sh](../../../../logs/flatten/20261215_measure_map_test/test.sh)|
|[20261215_move_short_check](../../../../logs/flatten/20261215_move_short_check/)|4|[run.log](../../../../logs/flatten/20261215_move_short_check/run.log) · [해석.md](../../../../logs/flatten/20261215_move_short_check/%ED%95%B4%EC%84%9D.md) · [check.py](../../../../logs/flatten/20261215_move_short_check/check.py) · [ik_v5_lib.py](../../../../logs/flatten/20261215_move_short_check/ik_v5_lib.py)|
|[20261215_net_compare](../../../../logs/flatten/20261215_net_compare/)|7|[run.log](../../../../logs/flatten/20261215_net_compare/run.log) · [해석.md](../../../../logs/flatten/20261215_net_compare/%ED%95%B4%EC%84%9D.md) · [net_now.log](../../../../logs/flatten/20261215_net_compare/net_now.log) · [net_compare.png](../../../../logs/flatten/20261215_net_compare/net_compare.png) · [net_compare.py](../../../../logs/flatten/20261215_net_compare/net_compare.py)|
|[20261215_plan_sweep1](../../../../logs/flatten/20261215_plan_sweep1/)|39|[해석.md](../../../../logs/flatten/20261215_plan_sweep1/%ED%95%B4%EC%84%9D.md) · [check_args.log](../../../../logs/flatten/20261215_plan_sweep1/check_args.log) · [e2e.log](../../../../logs/flatten/20261215_plan_sweep1/e2e.log) · [e2e2.log](../../../../logs/flatten/20261215_plan_sweep1/e2e2.log) · [e2e3.log](../../../../logs/flatten/20261215_plan_sweep1/e2e3.log)|
|[20261215_roll1b_abs_rel](../../../../logs/flatten/20261215_roll1b_abs_rel/)|2|[compare.md](../../../../logs/flatten/20261215_roll1b_abs_rel/compare.md) · [compare.py](../../../../logs/flatten/20261215_roll1b_abs_rel/compare.py)|
|[20261215_roll2_plate](../../../../logs/flatten/20261215_roll2_plate/)|6|[air_compare.log](../../../../logs/flatten/20261215_roll2_plate/air_compare.log) · [analyze.log](../../../../logs/flatten/20261215_roll2_plate/analyze.log) · [analyze_20261215_183109_s05_roll.log](../../../../logs/flatten/20261215_roll2_plate/analyze_20261215_183109_s05_roll.log) · [detail.log](../../../../logs/flatten/20261215_roll2_plate/detail.log) · [air_compare.py](../../../../logs/flatten/20261215_roll2_plate/air_compare.py)|
|[20261215_roll3_sand](../../../../logs/flatten/20261215_roll3_sand/)|15|[depth.log](../../../../logs/flatten/20261215_roll3_sand/depth.log) · [false_touch.log](../../../../logs/flatten/20261215_roll3_sand/false_touch.log) · [force_on.log](../../../../logs/flatten/20261215_roll3_sand/force_on.log) · [pairs.log](../../../../logs/flatten/20261215_roll3_sand/pairs.log) · [pairs_2n.log](../../../../logs/flatten/20261215_roll3_sand/pairs_2n.log)|
|[20261215_singularity](../../../../logs/flatten/20261215_singularity/)|5|[map_range_check.log](../../../../logs/flatten/20261215_singularity/map_range_check.log) · [pytest_start590.log](../../../../logs/flatten/20261215_singularity/pytest_start590.log) · [sing.log](../../../../logs/flatten/20261215_singularity/sing.log) · [sing_start_x.log](../../../../logs/flatten/20261215_singularity/sing_start_x.log) · [sing.py](../../../../logs/flatten/20261215_singularity/sing.py)|
|[20261215_step_decay](../../../../logs/flatten/20261215_step_decay/)|3|[decay.log](../../../../logs/flatten/20261215_step_decay/decay.log) · [decay.csv](../../../../logs/flatten/20261215_step_decay/decay.csv) · [decay.py](../../../../logs/flatten/20261215_step_decay/decay.py)|
|[20261215_three_lanes](../../../../logs/flatten/20261215_three_lanes/)|9|[해석.md](../../../../logs/flatten/20261215_three_lanes/%ED%95%B4%EC%84%9D.md) · [lanes.log](../../../../logs/flatten/20261215_three_lanes/lanes.log) · [merge.log](../../../../logs/flatten/20261215_three_lanes/merge.log) · [lanes.py](../../../../logs/flatten/20261215_three_lanes/lanes.py) · [map_all.json](../../../../logs/flatten/20261215_three_lanes/map_all.json)|
|[20261215_touch_fix](../../../../logs/flatten/20261215_touch_fix/)|5|[pytest.log](../../../../logs/flatten/20261215_touch_fix/pytest.log) · [replay.log](../../../../logs/flatten/20261215_touch_fix/replay.log) · [replay_code.log](../../../../logs/flatten/20261215_touch_fix/replay_code.log) · [replay.py](../../../../logs/flatten/20261215_touch_fix/replay.py) · [replay_code.py](../../../../logs/flatten/20261215_touch_fix/replay_code.py)|
|[20261215_v3_fewer_mode_switch](../../../../logs/flatten/20261215_v3_fewer_mode_switch/)|1|[pytest.log](../../../../logs/flatten/20261215_v3_fewer_mode_switch/pytest.log)|
|[20261215_v3_fixed_tool](../../../../logs/flatten/20261215_v3_fixed_tool/)|7|[해석.md](../../../../logs/flatten/20261215_v3_fixed_tool/%ED%95%B4%EC%84%9D.md) · [colcon_build.log](../../../../logs/flatten/20261215_v3_fixed_tool/colcon_build.log) · [pytest_before.log](../../../../logs/flatten/20261215_v3_fixed_tool/pytest_before.log) · [pytest_commit1.log](../../../../logs/flatten/20261215_v3_fixed_tool/pytest_commit1.log) · [pytest_commit2.log](../../../../logs/flatten/20261215_v3_fixed_tool/pytest_commit2.log)|
|[20261215_x570_comm](../../../../logs/flatten/20261215_x570_comm/)|10|[check.log](../../../../logs/flatten/20261215_x570_comm/check.log) · [check2.log](../../../../logs/flatten/20261215_x570_comm/check2.log) · [check3.log](../../../../logs/flatten/20261215_x570_comm/check3.log) · [check4.log](../../../../logs/flatten/20261215_x570_comm/check4.log) · [check.py](../../../../logs/flatten/20261215_x570_comm/check.py)|
|[20261216_081939_ai_accident](../../../../logs/flatten/20261216_081939_ai_accident/)|1|[해석.md](../../../../logs/flatten/20261216_081939_ai_accident/%ED%95%B4%EC%84%9D.md)|
|[20261216_2n_check](../../../../logs/flatten/20261216_2n_check/)|5|[run.log](../../../../logs/flatten/20261216_2n_check/run.log) · [해석.md](../../../../logs/flatten/20261216_2n_check/%ED%95%B4%EC%84%9D.md) · [calc.py](../../../../logs/flatten/20261216_2n_check/calc.py) · [check_2n.png](../../../../logs/flatten/20261216_2n_check/check_2n.png) · [plot.py](../../../../logs/flatten/20261216_2n_check/plot.py)|
|[20261216_all_2n](../../../../logs/flatten/20261216_all_2n/)|1|[pytest.log](../../../../logs/flatten/20261216_all_2n/pytest.log)|
|[20261216_bare_floor](../../../../logs/flatten/20261216_bare_floor/)|7|[run.log](../../../../logs/flatten/20261216_bare_floor/run.log) · [해석.md](../../../../logs/flatten/20261216_bare_floor/%ED%95%B4%EC%84%9D.md) · [run2.log](../../../../logs/flatten/20261216_bare_floor/run2.log) · [bare_floor.png](../../../../logs/flatten/20261216_bare_floor/bare_floor.png) · [bare_floor_2N.png](../../../../logs/flatten/20261216_bare_floor/bare_floor_2N.png)|
|[20261216_experiment_table](../../../../logs/flatten/20261216_experiment_table/)|5|[graph.log](../../../../logs/flatten/20261216_experiment_table/graph.log) · [praised.log](../../../../logs/flatten/20261216_experiment_table/praised.log) · [graph.py](../../../../logs/flatten/20261216_experiment_table/graph.py) · [plot.py](../../../../logs/flatten/20261216_experiment_table/plot.py) · [praised.py](../../../../logs/flatten/20261216_experiment_table/praised.py)|
|[20261216_fake_force](../../../../logs/flatten/20261216_fake_force/)|8|[run.log](../../../../logs/flatten/20261216_fake_force/run.log) · [해석.md](../../../../logs/flatten/20261216_fake_force/%ED%95%B4%EC%84%9D.md) · [run_x.log](../../../../logs/flatten/20261216_fake_force/run_x.log) · [fake_force.png](../../../../logs/flatten/20261216_fake_force/fake_force.png) · [fake_force_x.csv](../../../../logs/flatten/20261216_fake_force/fake_force_x.csv)|
|[20261216_flatten_all_check](../../../../logs/flatten/20261216_flatten_all_check/)|4|[run.log](../../../../logs/flatten/20261216_flatten_all_check/run.log) · [해석.md](../../../../logs/flatten/20261216_flatten_all_check/%ED%95%B4%EC%84%9D.md) · [before_after.png](../../../../logs/flatten/20261216_flatten_all_check/before_after.png) · [check.py](../../../../logs/flatten/20261216_flatten_all_check/check.py)|
|[20261216_force_step30](../../../../logs/flatten/20261216_force_step30/)|1|[pytest.log](../../../../logs/flatten/20261216_force_step30/pytest.log)|
|[20261216_force_stop_go](../../../../logs/flatten/20261216_force_stop_go/)|1|[pytest.log](../../../../logs/flatten/20261216_force_stop_go/pytest.log)|
|[20261216_integrate](../../../../logs/flatten/20261216_integrate/)|6|[해석.md](../../../../logs/flatten/20261216_integrate/%ED%95%B4%EC%84%9D.md) · [iters.log](../../../../logs/flatten/20261216_integrate/iters.log) · [replan.log](../../../../logs/flatten/20261216_integrate/replan.log) · [iters.py](../../../../logs/flatten/20261216_integrate/iters.py) · [replan.png](../../../../logs/flatten/20261216_integrate/replan.png)|
|[20261216_overlap_check](../../../../logs/flatten/20261216_overlap_check/)|7|[run.log](../../../../logs/flatten/20261216_overlap_check/run.log) · [해석.md](../../../../logs/flatten/20261216_overlap_check/%ED%95%B4%EC%84%9D.md) · [run2.log](../../../../logs/flatten/20261216_overlap_check/run2.log) · [calc.py](../../../../logs/flatten/20261216_overlap_check/calc.py) · [calc2.py](../../../../logs/flatten/20261216_overlap_check/calc2.py)|
|[20261216_precut_sim](../../../../logs/flatten/20261216_precut_sim/)|3|[run.log](../../../../logs/flatten/20261216_precut_sim/run.log) · [해석.md](../../../../logs/flatten/20261216_precut_sim/%ED%95%B4%EC%84%9D.md) · [sim.py](../../../../logs/flatten/20261216_precut_sim/sim.py)|
|[20261216_roll_force_basis](../../../../logs/flatten/20261216_roll_force_basis/)|5|[run.log](../../../../logs/flatten/20261216_roll_force_basis/run.log) · [해석.md](../../../../logs/flatten/20261216_roll_force_basis/%ED%95%B4%EC%84%9D.md) · [force_basis.png](../../../../logs/flatten/20261216_roll_force_basis/force_basis.png) · [force_check.png](../../../../logs/flatten/20261216_roll_force_basis/force_check.png) · [plot.py](../../../../logs/flatten/20261216_roll_force_basis/plot.py)|
|[20261216_sleeve128](../../../../logs/flatten/20261216_sleeve128/)|1|[pytest.log](../../../../logs/flatten/20261216_sleeve128/pytest.log)|
|[20261216_slope_force](../../../../logs/flatten/20261216_slope_force/)|3|[run.log](../../../../logs/flatten/20261216_slope_force/run.log) · [해석.md](../../../../logs/flatten/20261216_slope_force/%ED%95%B4%EC%84%9D.md) · [calc.py](../../../../logs/flatten/20261216_slope_force/calc.py)|
|[20261216_v2_trouble_audit](../../../../logs/flatten/20261216_v2_trouble_audit/)|4|[calc.log](../../../../logs/flatten/20261216_v2_trouble_audit/calc.log) · [calc2.log](../../../../logs/flatten/20261216_v2_trouble_audit/calc2.log) · [calc.py](../../../../logs/flatten/20261216_v2_trouble_audit/calc.py) · [calc2.py](../../../../logs/flatten/20261216_v2_trouble_audit/calc2.py)|
|[agents/20261215_100346_log_rule](../../../../logs/agents/20261215_100346_log_rule/)|3|[해석.md](../../../../logs/agents/20261215_100346_log_rule/%ED%95%B4%EC%84%9D.md) · [execution.log](../../../../logs/agents/20261215_100346_log_rule/execution.log) · [change.diff](../../../../logs/agents/20261215_100346_log_rule/change.diff)|
|[architecture](../../../../logs/architecture/)|2|[20261210-notebook-design.log](../../../../logs/architecture/20261210-notebook-design.log) · [20261211-architecture-embed.log](../../../../logs/architecture/20261211-architecture-embed.log)|
|[fz_monitor](../../../../logs/fz_monitor/20261211_203818_239047_base/)|12|[events.log](../../../../logs/fz_monitor/20261211_203818_239047_base/events.log) · [events.log](../../../../logs/fz_monitor/20261211_204022_879850_base/events.log) · [events.log](../../../../logs/fz_monitor/20261211_204107_745221_base/events.log) · [events.log](../../../../logs/fz_monitor/20261211_211026_955161_base/events.log) · [force.csv](../../../../logs/fz_monitor/20261211_203818_239047_base/force.csv)|
|[plan/20261215_center_probe_lr](../../../../../flatten_v3_planner/logs/flatten/20261215_center_probe_lr/)|2|[mx.log](../../../../../flatten_v3_planner/logs/flatten/20261215_center_probe_lr/mx.log) · [mx.py](../../../../../flatten_v3_planner/logs/flatten/20261215_center_probe_lr/mx.py)|
|[plan/20261215_planner_v3](../../../../../flatten_v3_planner/logs/flatten/20261215_planner_v3/)|12|[run.log](../../../../../flatten_v3_planner/logs/flatten/20261215_planner_v3/run.log) · [summary.txt](../../../../../flatten_v3_planner/logs/flatten/20261215_planner_v3/summary.txt) · [run_0b.log](../../../../../flatten_v3_planner/logs/flatten/20261215_planner_v3/run_0b.log) · [curve.csv](../../../../../flatten_v3_planner/logs/flatten/20261215_planner_v3/curve.csv) · [curve0b.csv](../../../../../flatten_v3_planner/logs/flatten/20261215_planner_v3/curve0b.csv)|
|[plan/20261215_roller2d](../../../../../flatten_v3_planner/logs/flatten/20261215_roller2d/)|52|[maps2d.log](../../../../../flatten_v3_planner/logs/flatten/20261215_roller2d/maps2d.log) · [precommit_test.log](../../../../../flatten_v3_planner/logs/flatten/20261215_roller2d/precommit_test.log) · [r1_test.log](../../../../../flatten_v3_planner/logs/flatten/20261215_roller2d/r1_test.log) · [r2.log](../../../../../flatten_v3_planner/logs/flatten/20261215_roller2d/r2.log) · [r3.log](../../../../../flatten_v3_planner/logs/flatten/20261215_roller2d/r3.log)|
|[plan/20261215_roller_noise](../../../../../flatten_v3_planner/logs/flatten/20261215_roller_noise/)|7|[summary.txt](../../../../../flatten_v3_planner/logs/flatten/20261215_roller_noise/summary.txt) · [noise.log](../../../../../flatten_v3_planner/logs/flatten/20261215_roller_noise/noise.log) · [noise.py](../../../../../flatten_v3_planner/logs/flatten/20261215_roller_noise/noise.py) · [runs.csv](../../../../../flatten_v3_planner/logs/flatten/20261215_roller_noise/runs.csv) · [runs_test.csv](../../../../../flatten_v3_planner/logs/flatten/20261215_roller_noise/runs_test.csv)|
|sim|1|[20261212_134222_bringup_dsr_sim.log](../../../../logs/flatten/sim/20261212_134222_bringup_dsr_sim.log)|
|sim|1|[20261212_134301_sim_setup.log](../../../../logs/flatten/sim/20261212_134301_sim_setup.log)|
|sim|1|[20261212_134945_dbg_movel.log](../../../../logs/flatten/sim/20261212_134945_dbg_movel.log)|
|sim|1|[20261212_135000_dbg_movel.log](../../../../logs/flatten/sim/20261212_135000_dbg_movel.log)|
|sim|1|[20261212_135107_dbg_reach.log](../../../../logs/flatten/sim/20261212_135107_dbg_reach.log)|
|sim|1|[20261212_135157_dbg_reach2.log](../../../../logs/flatten/sim/20261212_135157_dbg_reach2.log)|
|sim|1|[20261212_135303_dbg_reach3.log](../../../../logs/flatten/sim/20261212_135303_dbg_reach3.log)|
|sim|1|[20261212_135338_bringup_dsr_sim.log](../../../../logs/flatten/sim/20261212_135338_bringup_dsr_sim.log)|
|sim|1|[20261212_135357_sim_setup.log](../../../../logs/flatten/sim/20261212_135357_sim_setup.log)|
|sim|1|[20261212_135427_dbg_reach3.log](../../../../logs/flatten/sim/20261212_135427_dbg_reach3.log)|
|sim|1|[20261212_135450_dbg_reach4.log](../../../../logs/flatten/sim/20261212_135450_dbg_reach4.log)|
|sim|1|[20261212_135517_dbg_reach5.log](../../../../logs/flatten/sim/20261212_135517_dbg_reach5.log)|
|sim|1|[20261212_140459_bringup_dsr_sim.log](../../../../logs/flatten/sim/20261212_140459_bringup_dsr_sim.log)|
|sim|1|[20261212_140507_sim_setup.log](../../../../logs/flatten/sim/20261212_140507_sim_setup.log)|
|sim|1|[flatten_sim.yaml](../../../../logs/flatten/sim/flatten_sim.yaml)|
|tests|1|[20261212_143204_pytest_drag_analysis.log](../../../../logs/flatten/tests/20261212_143204_pytest_drag_analysis.log)|
|tests|1|[20261212_143213_build_drag_analyze.log](../../../../logs/flatten/tests/20261212_143213_build_drag_analyze.log)|
|tests|1|[20261212_143221_pytest_all.log](../../../../logs/flatten/tests/20261212_143221_pytest_all.log)|
|tests|1|[20261212_143241_pytest_analyze2.log](../../../../logs/flatten/tests/20261212_143241_pytest_analyze2.log)|
|tests|1|[20261212_145745_pytest_labels.log](../../../../logs/flatten/tests/20261212_145745_pytest_labels.log)|
|tests|1|[20261212_145800_labels_param_check.log](../../../../logs/flatten/tests/20261212_145800_labels_param_check.log)|
|tests|1|[20261212_160309_pytest_map_fa1ed6b.log](../../../../logs/flatten/tests/20261212_160309_pytest_map_fa1ed6b.log)|
|tests|1|[20261212_162115_sweep_reject_check.log](../../../../logs/flatten/tests/20261212_162115_sweep_reject_check.log)|
|tests|1|[20261212_163026_pytest_pause.log](../../../../logs/flatten/tests/20261212_163026_pytest_pause.log)|
|tests|1|[20261212_170810_sweep_far_reject_check.log](../../../../logs/flatten/tests/20261212_170810_sweep_far_reject_check.log)|
|tests|1|[20261212_172425_analyze_172140.log](../../../../logs/flatten/tests/20261212_172425_analyze_172140.log)|
|tests|1|[20261212_172749_pytest_surface.log](../../../../logs/flatten/tests/20261212_172749_pytest_surface.log)|
|tests|1|[20261212_173833_analyze_20261212_173701_s04_drag.log](../../../../logs/flatten/tests/20261212_173833_analyze_20261212_173701_s04_drag.log)|
|tests|1|[20261212_174744_analyze_20261212_174230_s04_drag.log](../../../../logs/flatten/tests/20261212_174744_analyze_20261212_174230_s04_drag.log)|
|tests|1|[20261212_174821_analyze_xstart_fix.log](../../../../logs/flatten/tests/20261212_174821_analyze_xstart_fix.log)|
|tests|1|[20261212_175217_pytest_gain020.log](../../../../logs/flatten/tests/20261212_175217_pytest_gain020.log)|
|tests|1|[20261212_175305_pytest_gain020.log](../../../../logs/flatten/tests/20261212_175305_pytest_gain020.log)|
|[v2/20261216_111140_integration_fix_rxyl0k](../../../../../flatten_v2/logs/flatten/20261216_111140_integration_fix_rxyl0k/)|3|[해석.md](../../../../../flatten_v2/logs/flatten/20261216_111140_integration_fix_rxyl0k/%ED%95%B4%EC%84%9D.md) · [review.log](../../../../../flatten_v2/logs/flatten/20261216_111140_integration_fix_rxyl0k/review.log) · [remote.txt](../../../../../flatten_v2/logs/flatten/20261216_111140_integration_fix_rxyl0k/remote.txt)|
|[v2/20261216_111702_timing_mOWfa3](../../../../../flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/)|14|[해석.md](../../../../../flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/%ED%95%B4%EC%84%9D.md) · [learn.md](../../../../../flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/learn.md) · [queue.md](../../../../../flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/queue.md) · [review.log](../../../../../flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/review.log) · [bounded.json](../../../../../flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/bounded.json)|
|[v2/20261216_beam_cmp](../../../../../flatten_v2/logs/flatten/20261216_beam_cmp/)|5|[check.log](../../../../../flatten_v2/logs/flatten/20261216_beam_cmp/check.log) · [run1.log](../../../../../flatten_v2/logs/flatten/20261216_beam_cmp/run1.log) · [cmp.py](../../../../../flatten_v2/logs/flatten/20261216_beam_cmp/cmp.py) · [sim.c](../../../../../flatten_v2/logs/flatten/20261216_beam_cmp/sim.c) · [sim.so](../../../../../flatten_v2/logs/flatten/20261216_beam_cmp/sim.so)|
|[v2/20261216_rl_design](../../../../../flatten_v2/logs/flatten/20261216_rl_design/)|39|[final.log](../../../../../flatten_v2/logs/flatten/20261216_rl_design/final.log) · [scen100.log](../../../../../flatten_v2/logs/flatten/20261216_rl_design/scen100.log) · [contact.log](../../../../../flatten_v2/logs/flatten/20261216_rl_design/contact.log) · [perfect.log](../../../../../flatten_v2/logs/flatten/20261216_rl_design/perfect.log) · [pilot.log](../../../../../flatten_v2/logs/flatten/20261216_rl_design/pilot.log)|
|[v2/20261216_v2_integration_fix](../../../../../flatten_v2/logs/flatten/20261216_v2_integration_fix/)|60|[verify.log](../../../../../flatten_v2/logs/flatten/20261216_v2_integration_fix/verify.log) · [apply_check.log](../../../../../flatten_v2/logs/flatten/20261216_v2_integration_fix/apply_check.log) · [calib.log](../../../../../flatten_v2/logs/flatten/20261216_v2_integration_fix/calib.log) · [check.log](../../../../../flatten_v2/logs/flatten/20261216_v2_integration_fix/check.log) · [check2.log](../../../../../flatten_v2/logs/flatten/20261216_v2_integration_fix/check2.log)|
