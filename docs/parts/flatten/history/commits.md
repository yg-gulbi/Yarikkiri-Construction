# 전체 커밋 358개와 작성자별 경계

[연표](index.md) · [검색과 필터](index.html#runs) · [검산 방법](06-audit.md) · [커밋](commits.md) · [자료](sources.md)

로컬 전체 참조에서 Git 객체 한 개당 한 줄, 작성 시각 KST 순이다. 같은 변경을 다른 브랜치에 따로 적용한 커밋도 포함한다. yg-gulbi 202개 중 공동 작성 표기가 있는 175개는 †를 붙였다. 표기가 없는 커밋도 단독 작성이라는 보장은 없다. 파일 수는 일반 커밋의 변경 경로 수다. 병합은 부모별 차이를 생략했다. 로컬 전용 해시에는 원격 링크를 만들지 않았다.

## 12-08

|시각|작성자|커밋|기록|변경 경로 수|
|---|---|---|---|---:|
|11:18:46|yg-gulbi†|[9f467a7](https://github.com/yg-gulbi/c-1/commit/9f467a7c95a0bae70e61e7d14cc15a5a25638d0b)|docs: add initial README and gitignore|2|

## 12-11

|시각|작성자|커밋|기록|변경 경로 수|
|---|---|---|---|---:|
|07:29:21|yg-gulbi|[0567018](https://github.com/yg-gulbi/c-1/commit/056701810dfd9a45276aee49121d62f221fc98b5)|docs: add C-1 paving system flowchart|1|
|07:34:57|yg-gulbi|[9cd595f](https://github.com/yg-gulbi/c-1/commit/9cd595fa572a104253dfc1012b2beb6e4901a7c4)|feat: add the C-1 cobot project workspace|1480|
|07:40:25|yg-gulbi|[fe588b1](https://github.com/yg-gulbi/c-1/commit/fe588b159132973827382eb02d215bcdd39a629f)|Make the C-1 workspace the repository root and show the workcell GIF|2963|
|14:07:40|ca5252†|[f4a9cc4](https://github.com/yg-gulbi/c-1/commit/f4a9cc44d57657ef03482561d748b293bf45e7e1)|feat(hmi): add paving control HMI, web dashboard and virtual task node|12|
|14:31:20|ca5252†|[d2cae56](https://github.com/yg-gulbi/c-1/commit/d2cae56944fd9d071871d8ac50d4336aa9f01d8b)|feat(hmi): match alarm codes to the team exception list|5|
|14:31:31|ca5252†|[9207c50](https://github.com/yg-gulbi/c-1/commit/9207c50839f36e5b8bf47d55cc8dddc86056df82)|docs(hmi): add the socket and plug structure diagram|2|
|14:32:43|ca5252†|[a0efcd9](https://github.com/yg-gulbi/c-1/commit/a0efcd951fd2f28ed03adf9470ea1325b047b002)|docs(hmi): update the structure diagram to the current alarm codes|1|
|14:56:36|ca5252†|[59aa60b](https://github.com/yg-gulbi/c-1/commit/59aa60becc0b94055066832e4d23a25b5603e3d6)|refactor: split the web dashboard into frontend, backend and ROS package|11|
|15:14:46|yg-gulbi|[b151950](https://github.com/yg-gulbi/c-1/commit/b151950ebd52a57141eee60a3fdeceb315bb3860)|docs: add robot-base workcell map and coordinates|2|
|18:04:24|yg-gulbi|[8d0652b](https://github.com/yg-gulbi/c-1/commit/8d0652bb45604404af8d3c7a7d21ebec4e13d68e)|docs: M0609 TCP Z 오프셋 +280 mm 기준 문서화|1|
|18:05:55|yg-gulbi|[5eed81c](https://github.com/yg-gulbi/c-1/commit/5eed81c5dcbd386f61fddc34355c013928638c11)|Merge docs/tcp-z-280mm: M0609 TCP 기준 문서화|—|
|18:16:47|yg-gulbi|[f923a50](https://github.com/yg-gulbi/c-1/commit/f923a50b955cdf446fde400ea8c9a2625c4bf14a)|docs: 시스템 플로우차트를 공정별로 정리|1|
|18:19:57|yg-gulbi|[4b9f9ba](https://github.com/yg-gulbi/c-1/commit/4b9f9ba3b8a5e0fd123c7e90b0d15c9e8a1bf684)|docs: 시스템 아키텍처 HTML 문서 두 파일 삭제|2|
|18:22:54|flypig341†|[5331d7b](https://github.com/yg-gulbi/c-1/commit/5331d7bb8d9b72c637b3d46e76c2b94c47d0bbb8)|feat(rokey): add paving block pick-and-place nodes|6|
|18:31:45|flypig341†|[d8b6ccd](https://github.com/yg-gulbi/c-1/commit/d8b6ccdc7b185bde81547ce4f950b8fdb1783658)|docs(pick-place): record trial and error from the block place work|1|
|18:31:54|ca5252†|[3e7f98b](https://github.com/yg-gulbi/c-1/commit/3e7f98b0d7e754ae454d52c83dbf5a69f5c06f60)|feat(stock): count stacked blocks by touching the stack tops|10|
|18:32:57|ca5252|[d44496c](https://github.com/yg-gulbi/c-1/commit/d44496c95b98a8d87614934e6573c66ae2c56e04)|Merge remote-tracking branch 'origin/main' into chan|—|
|18:33:00|flypig341|[a9a8f17](https://github.com/yg-gulbi/c-1/commit/a9a8f17a2da2ac170fde950152e221016c1cb409)|Merge remote-tracking branch 'origin/chan' into jhk|—|
|18:33:34|flypig341†|[9f4a8b2](https://github.com/yg-gulbi/c-1/commit/9f4a8b213d13c437d1123806f43908587e9d5ea0)|fix(rokey): call move_stop on the controller's real service path|5|
|18:37:18|yg-gulbi|6ada878 로컬|docs: README 작업 환경 예시 영상 교체|1|
|18:37:42|flypig341†|[8512e6e](https://github.com/yg-gulbi/c-1/commit/8512e6e63454a38d98321ced4d95d2ae5bd744e9)|docs(pick-place): record that the TCP is GripperDA_v1|1|
|19:49:06|flypig341†|[cc3e5fd](https://github.com/yg-gulbi/c-1/commit/cc3e5fdc06d805b7abe55f3dac25e9c42bcc0d43)|feat(rokey): pick from four stock slots by touching the stack top|3|
|19:56:46|flypig341†|[bbb3c42](https://github.com/yg-gulbi/c-1/commit/bbb3c4268c8b20e09992ef5be2608607debf5db0)|feat(rokey): start the stock pick with three blocks in each slot|2|
|19:56:54|flypig341†|[f6adaa6](https://github.com/yg-gulbi/c-1/commit/f6adaa6ea134ab3b465191d155159472478ab345)|feat(rokey): log how many blocks each stock slot holds|1|
|20:04:31|flypig341†|[12f52c6](https://github.com/yg-gulbi/c-1/commit/12f52c62bcc7a9d16c2edee5ecc59a7505359a06)|fix(rokey): put stock slots 3 and 4 at X -55 mm from slot 1|2|
|20:08:52|flypig341†|[6cc0d46](https://github.com/yg-gulbi/c-1/commit/6cc0d466b758453af1009c31ea66dcdc83dc5dfe)|fix(rokey): read the slot 1 height as the top of a full stack|2|
|20:22:59|flypig341†|[c96aafe](https://github.com/yg-gulbi/c-1/commit/c96aafe93a539056f8e3bda726ae438fd2483563)|fix(rokey): wait for the gripper to open fully before picking|2|
|20:27:25|flypig341†|[eb95f9c](https://github.com/yg-gulbi/c-1/commit/eb95f9c9438ace18e500b0311dd67ec48457c443)|fix(rokey): grip 57.27 mm below the measured stack top|2|
|20:31:09|flypig341†|[da62b22](https://github.com/yg-gulbi/c-1/commit/da62b223c455f4424ddb001155086af4e60f3dfa)|feat(rokey): measure the stock once at start, then step down 15 mm per pick|2|
|20:36:55|yg-gulbi|[7d106ed](https://github.com/yg-gulbi/c-1/commit/7d106ed1d2e3a114c57b594905a376a8cd65f678)|tools: 작업 중 Z축 힘을 표시하고 기록하는 관측 도구 추가|1|
|20:37:28|yg-gulbi|[76f8519](https://github.com/yg-gulbi/c-1/commit/76f851972291cc9d3b1f0d15566ce745306fb73b)|Merge main into feat/part1-flatten: Z축 힘 관측 도구 동기화|—|
|20:45:20|flypig341†|[47dbd96](https://github.com/yg-gulbi/c-1/commit/47dbd9657868bb8e0e2f7ca9f3699772c878574c)|fix(rokey): grip one block layer shallower (42.27 mm below the top)|2|
|21:34:10|flypig341†|[c25c384](https://github.com/yg-gulbi/c-1/commit/c25c3840fd3ef48b1c5103028a2f1c8f443b0acd)|fix(rokey): grip another layer shallower and make grip_depth a parameter|2|

## 12-12

|시각|작성자|커밋|기록|변경 경로 수|
|---|---|---|---|---:|
|12:15:20|flypig341†|[d942a1b](https://github.com/yg-gulbi/c-1/commit/d942a1b15fd49ee4497e66ea3a742a77a5830e6a)|tune(rokey): faster normal moves and 4 N wall-contact threshold in block_place_rows|1|
|12:30:19|yg-gulbi†|[bca4101](https://github.com/yg-gulbi/c-1/commit/bca4101f59e48cd30e1853be53a5ebd70cd05e5a)|feat(flatten): 평탄화(SR-F06) 패키지와 1~4단계 실기 검증 기록 추가|51|
|13:17:24|flypig341†|[c0b9b07](https://github.com/yg-gulbi/c-1/commit/c0b9b07809db2589454e598fdcede84ff3625536)|Merge origin/main into jhk: system flowchart, TCP doc, fz monitor tool|—|
|13:21:09|flypig341†|[485a1f6](https://github.com/yg-gulbi/c-1/commit/485a1f67bfe5fb18121e24c2e4043e9e00d056f0)|docs(system): replace the wrong 280 mm TCP note with GripperDA_v1|2|
|13:21:59|flypig341†|[fa2d3c2](https://github.com/yg-gulbi/c-1/commit/fa2d3c2831cccdb368c04c0ff32ca76add202d5b)|fix(rokey): move placement rows 1-3 to ROW1_X 415 mm in block_place_stock|1|
|13:22:32|YUCHAN1005†|[7ce2c50](https://github.com/yg-gulbi/c-1/commit/7ce2c50a662e1bb050e662360629e0326079b36c)|feat: 단차 검사 패키지(paving_common, paving_inspect) 추가|32|
|13:52:55|flypig341†|[5b15f31](https://github.com/yg-gulbi/c-1/commit/5b15f31859cb5e642effb6209367cabb40bf2c5b)|feat(rokey): touch down on the gravel when placing, push further in -X|2|
|13:58:47|flypig341†|[4105b07](https://github.com/yg-gulbi/c-1/commit/4105b07b8cbc4a0483a28d689920a35a953aaea6)|feat(rokey): connect block_place_stock to the paving HMI|3|
|14:15:37|flypig341†|[9389f50](https://github.com/yg-gulbi/c-1/commit/9389f50eee2eff5afc70358a25ca32230fe8a2b1)|feat(rokey): resume block_place_stock from where it stopped|3|
|14:19:14|flypig341†|[a2555c7](https://github.com/yg-gulbi/c-1/commit/a2555c76ee6abaeb22b01b6951cd75ff0da9b01d)|feat(rokey): launch the paving HMI and block_place_stock together|2|
|14:23:43|flypig341†|[9142cf9](https://github.com/yg-gulbi/c-1/commit/9142cf9c14a61edc7e2a033649b47d2b87f505f8)|feat(rokey): start the web dashboard from block_place_hmi.launch.py|2|
|14:28:15|yg-gulbi†|[316a0a0](https://github.com/yg-gulbi/c-1/commit/316a0a067d63e435d11ed16637608b55edf9a410)|feat(flatten): 스크래퍼 집기 자동화, 툴·TCP 확인, 관절 토크 힘 기록|11|
|14:43:38|flypig341†|[e9e3824](https://github.com/yg-gulbi/c-1/commit/e9e38246bf6bf513d5be615610e7d3a07677a535)|fix(rokey): push row 3 harder (6 N contact threshold) in block_place_stock|2|
|14:48:30|flypig341†|[634a0e5](https://github.com/yg-gulbi/c-1/commit/634a0e525270fb654dc0e526ba233facf986f948)|docs(pick-place): row 3 weak push also happens without gravel|1|
|14:58:22|yg-gulbi†|[41f1990](https://github.com/yg-gulbi/c-1/commit/41f199009867145aaa211cb130eab0801c0de6a7)|feat(flatten): drag_analysis (air baseline per bin, A/B signals, y_c by label), E9 evidence, step 5 design|13|
|15:10:40|ca5252|[a4b680a](https://github.com/yg-gulbi/c-1/commit/a4b680aa0c85df199d096ef18d403c04232edd48)|Merge remote-tracking branch 'origin/jhk' into chan|—|
|15:27:10|flypig341†|[9bd5c30](https://github.com/yg-gulbi/c-1/commit/9bd5c30ca2287daf029a72cafd3d45bbc29d961c)|fix(rokey): use the 6 N push threshold for rows 1-3|2|
|15:39:08|flypig341†|[80bbf82](https://github.com/yg-gulbi/c-1/commit/80bbf8251e1e96e30c558365b883580e0277cfab)|docs(pick-place): rows 1-3 at 6 N confirmed on the robot|1|
|15:47:53|YUCHAN1005†|[48e55d5](https://github.com/yg-gulbi/c-1/commit/48e55d50b7e4aa8fbda5aed794dfa7f94ea9d3d1)|feat(inspect): 판정 강화(닿는 순간 Z, ±1.5, 기울기·이웃 검사)와 두드려 넣기 실기 반영|14|
|15:57:44|yg-gulbi|[fa1ed6b](https://github.com/yg-gulbi/c-1/commit/fa1ed6b8c32cf092d8de499a50eb4d07f1dab5ae)|docs: 레고판에 밀착한 블록 적재대의 평면도와 BASE 좌표 갱신|2|
|16:00:39|yg-gulbi|[109d68b](https://github.com/yg-gulbi/c-1/commit/109d68bcffc196621ab17b9fb977af0c84124cc8)|Merge main into feat/part1-flatten: 블록 적재대 평면도·BASE 좌표 갱신 동기화|—|
|16:03:25|yg-gulbi†|[ca3b259](https://github.com/yg-gulbi/c-1/commit/ca3b259ebd16f8fc83d137c071724f4260050e15)|fix(flatten): 작업 영역을 갱신된 작업맵(fa1ed6b) 기준으로 변경|8|
|16:06:10|YUCHAN1005†|[4a5f7f7](https://github.com/yg-gulbi/c-1/commit/4a5f7f77b8adbd040907ef878421b3c181579482)|feat(inspect): HMI 연동 토픽(요청 대기 노드)과 HMI_INTERFACE.md 추가|9|
|16:06:27|yg-gulbi†|[fb8019b](https://github.com/yg-gulbi/c-1/commit/fb8019b62adf7fdd0f67b740cbaf4d69ecbd056a)|docs(flatten): 1차 y_c 원인 정정 — 이동 중 Mz 치우침 + Fx 계단|1|
|16:21:29|yg-gulbi†|[431aaa4](https://github.com/yg-gulbi/c-1/commit/431aaa46ed52960204d66974daa83ff2c9e9b768)|feat(flatten): scraper_pick sweep 동작 (절대 높이 sweep_z, 첫 시험 z 18.2 공중)|2|
|16:24:02|yg-gulbi†|[90afc31](https://github.com/yg-gulbi/c-1/commit/90afc3152a463cb7959775fce5e66d6d03e21496)|feat(flatten): scraper_pick 시작점 확인 대기 (pause_at_start)|1|
|16:30:38|yg-gulbi†|[fe8fb31](https://github.com/yg-gulbi/c-1/commit/fe8fb31b973d73f51d3b3c21df5b89a73b976e00)|feat(flatten): sweep 연속 실행 (drag_probe pause_between)|3|
|16:33:34|ca5252†|[c71eda4](https://github.com/yg-gulbi/c-1/commit/c71eda4fd8e64d03a885cd028393876e568191be)|feat(scraper): pick the scraper, sweep the channel 4 round trips, put it back|8|
|16:56:29|yg-gulbi†|[58559d7](https://github.com/yg-gulbi/c-1/commit/58559d73188bbc89d352107f891aa0e2a7db60f1)|fix(flatten): 빈 그리퍼 툴 무게를 Tool Weight로 정정 (GripperDA_v1은 TCP)|2|
|17:02:08|yg-gulbi†|[f4e113a](https://github.com/yg-gulbi/c-1/commit/f4e113a6ccb0d283a1ee9c7869feba0b916cd30d)|docs(flatten): scraper_pick 실기 1차 통과 기록|1|
|17:08:27|yg-gulbi†|[8f9813a](https://github.com/yg-gulbi/c-1/commit/8f9813a39b22eec32359d609bfa717a2492ac1ce)|feat(flatten): 집는 x -2.5 mm, sweep 전 인도 먼 쪽 끝(x 655)까지 낮은 높이 수평 이동|2|
|17:14:25|yg-gulbi†|[efc47c3](https://github.com/yg-gulbi/c-1/commit/efc47c37197e0c4c8395082c6933364e286ca05c)|docs(flatten): 공중 sweep 실기 결과 (x 655->520, z 18.2)|1|
|17:19:33|yg-gulbi†|[171935b](https://github.com/yg-gulbi/c-1/commit/171935be265e6b1c3589ec30551061a7fd5132e3)|fix(flatten): 시작점 y -118.9 -> -121.5 (날 +Y 면이 왼쪽 블록에 닿음, 실기)|2|
|17:28:07|yg-gulbi†|[66584da](https://github.com/yg-gulbi/c-1/commit/66584da49fbc1f86cbdf7241a7ef497b57edd76e)|feat(flatten): surface_probe 자갈 윗면 높이 측정 (scraper_pick action:=surface)|5|
|17:33:04|yg-gulbi†|[c3303a9](https://github.com/yg-gulbi/c-1/commit/c3303a956ad846522f27e0de51648e18817dd7c0)|fix(flatten): surface_probe 공중 기준 출발 구간 제외, 멈춤 연속 판정 + 실기 1차 결과|2|
|17:34:37|yg-gulbi†|[bd37285](https://github.com/yg-gulbi/c-1/commit/bd37285019983b397bb0d3af7045791aeb9cd2b2)|feat(flatten): 깊이 시험을 실측 자갈 윗면(z~12) 기준으로 (z 11/10)|2|
|17:39:12|yg-gulbi†|[52ae5bd](https://github.com/yg-gulbi/c-1/commit/52ae5bd1de21e6e09796f01054a2faaec465ede8)|fix(flatten): drag_probe 기준값 잡기에서 read_data_rt 끊김 시 최대 5 s 대기|2|
|17:48:50|yg-gulbi†|[b861d75](https://github.com/yg-gulbi/c-1/commit/b861d75735157f2c5fa0b1eb6f2f72c0b7f6bab3)|feat(flatten): 4단계 8차 깊이 시험 결과 (A 0.20 N/mm, 반복 ±7%), 분석 진입 구간을 출발 x 기준으로|2|
|17:50:25|yg-gulbi†|[47f08bc](https://github.com/yg-gulbi/c-1/commit/47f08bc57b7bd021aaf390106d604ea80050bfef)|docs(flatten): D-13 힘 신호 A 사용 결정|2|
|17:53:24|yg-gulbi†|[695a5b5](https://github.com/yg-gulbi/c-1/commit/695a5b55d4f64d504ac08586a673aac3996f7477)|feat(flatten): drag_gain 0.20 N/mm 실측 반영, 4단계 조건부 통과|4|
|17:54:06|yg-gulbi†|[b6df282](https://github.com/yg-gulbi/c-1/commit/b6df282046f0985ef86c995f01d5dccd0820a711)|fix(flatten): drag_analysis y_c 최소 저항 0.5 -> 0.2 N (실측 기울기 반영)|1|
|21:00:15|yg-gulbi†|[7118229](https://github.com/yg-gulbi/c-1/commit/711822901590aa5e1fd13c520852065242358043)|docs(flatten): E10~E12 증거 페이지·그림 (깊이 시험, 자갈 윗면, 공중 sweep)|9|
|21:20:42|yg-gulbi†|[033de8c](https://github.com/yg-gulbi/c-1/commit/033de8cd24db9a5c70054001ed095f967e70dcf1)|docs(flatten): E13 A 신호 Fx 계단은 관절3 각도 q3≈57.6°에 묶임|4|

## 12-13

|시각|작성자|커밋|기록|변경 경로 수|
|---|---|---|---|---:|
|10:00:29|ca5252|[31942e5](https://github.com/yg-gulbi/c-1/commit/31942e5e4f71405f691b6d1836c3ad02f371a736)|Merge remote-tracking branch 'origin/main' into chan|—|
|10:00:29|ca5252|[274bde7](https://github.com/yg-gulbi/c-1/commit/274bde71d3ce8b0d41a6c6cd2b2ccec06f384403)|Merge remote-tracking branch 'origin/jhk' into chan|—|
|10:00:29|ca5252|[6f1a4f2](https://github.com/yg-gulbi/c-1/commit/6f1a4f2408d9da547a8c97eacdd9e4ef794707c7)|Merge remote-tracking branch 'origin/ycs' into chan|—|
|10:33:51|yg-gulbi†|[07073a0](https://github.com/yg-gulbi/c-1/commit/07073a0acd2186adb4ee9898c1838c4f0c3b83c7)|docs(flatten): 5단계 좌우 쏠림 1차 결과 (E14), A 부호·분리 통과, 크기 불합격|6|
|10:33:54|yg-gulbi†|[1f3c95b](https://github.com/yg-gulbi/c-1/commit/1f3c95be503c2e0106aad41c8681076f0dd23d87)|docs(flatten): README 5단계 상태|1|
|10:38:40|yg-gulbi†|[6ec599d](https://github.com/yg-gulbi/c-1/commit/6ec599da459b11539e61ecefaee34b0716951c48)|docs(flatten): D-14 좌우 쏠림은 방향만 사용, 5단계 조건부 통과|3|
|10:45:12|yg-gulbi†|[1f9987d](https://github.com/yg-gulbi/c-1/commit/1f9987db6aa98b68e33dd21ffbfc57d190effdd6)|feat(flatten): 7단계 높이 지도 1차 — 칸별 당기기(starts_x·lengths), 칸별 공중 기준선, level_map|5|
|10:52:21|yg-gulbi†|[9c34c1e](https://github.com/yg-gulbi/c-1/commit/9c34c1e32357a604c287d932c9705f96dfd46f7e)|fix(flatten): 툴/TCP 확인 읽기 실패 시 3회 재시도, 불일치와 구분|1|
|11:00:18|yg-gulbi†|[8d82827](https://github.com/yg-gulbi/c-1/commit/8d828277a98a4293a0e2a6fea366dad5245df47c)|docs(flatten): 7단계 높이 지도 1차 결과 (E15)|6|
|11:02:23|yg-gulbi†|[6716158](https://github.com/yg-gulbi/c-1/commit/671615854c5844dade56787db34d12555a75d3ec)|feat(flatten): level_map 방향 표시 조건(R≥0.5, ／y_c／≤37.5), 7단계 2차 계획|3|
|11:16:56|yg-gulbi†|[fbdfdee](https://github.com/yg-gulbi/c-1/commit/fbdfdeef449a191808d5bf44b6a03adee80eb9ac)|fix(flatten): 스크래퍼 집기·놓기 x −2.5 (504.96)|1|
|11:18:29|yg-gulbi†|[4ec9b27](https://github.com/yg-gulbi/c-1/commit/4ec9b27cd9778078bbfd04a2cde69218e556a775)|docs(flatten): 7단계 높이 지도 2차 결과 (E16), 높이·순서 통과|7|
|11:22:25|yg-gulbi†|[04a33f0](https://github.com/yg-gulbi/c-1/commit/04a33f03c2e06e1234193daa1d03ae7bc96d4f76)|feat(flatten): scraper_pick action:=flatten — 윗면 재기 → 평균 +2·+1·0 mm 3번 쓸기 → 다시 재기|3|
|11:28:48|yg-gulbi†|[3018588](https://github.com/yg-gulbi/c-1/commit/3018588a130b4620cd71376b23ec3d310a11f954)|feat(flatten): 간단 평탄화를 인도 전체 길이(x 658→372)로, IK 확인 근거|5|
|11:38:25|yg-gulbi†|[cc012f5](https://github.com/yg-gulbi/c-1/commit/cc012f5f08375f8316372718fab2014a136153f7)|feat(flatten): 간단 평탄화를 양쪽에서 가운데로 (먼 쪽 당기기 + 가까운 쪽 밀기), drag_probe 밀기(음수 길이) 지원|6|
|11:43:29|yg-gulbi†|[4d4d369](https://github.com/yg-gulbi/c-1/commit/4d4d369e9bb96244ae1e5cf8cd6c3023cfaadc23)|feat(flatten): 간단 평탄화 가까운 쪽 끝 365, 빈 곳을 하한으로 평균에 포함, 1차 결과(E17)|7|
|12:02:03|yg-gulbi†|[b529bb8](https://github.com/yg-gulbi/c-1/commit/b529bb89c61db3a8a14dd3d1ffac23a90d5f40c8)|feat(flatten): 윗면 측정 20 mm 간격 14점, 양쪽 쓸기 전후 그림 e18|3|
|12:15:36|yg-gulbi†|[149e5ec](https://github.com/yg-gulbi/c-1/commit/149e5ec64508d95f26e9c7b16fa8c972911908f2)|fix(flatten): 가까운 쪽 끝 365→360 (실측 틈 10.4 mm, 맵 x −7.5 어긋남)|2|
|12:20:34|yg-gulbi†|[85b4f20](https://github.com/yg-gulbi/c-1/commit/85b4f20b8dab0776b7420d2e7353923a3dc24d42)|feat(flatten): 쓸기 높이 h+2 → h+0.5 → h (내리는 폭 점점 줄임, flat_rel)|2|
|12:20:51|ca5252†|[a39dee6](https://github.com/yg-gulbi/c-1/commit/a39dee6b94c7a9d5063957f1c9ca518e59e9087c)|feat: integrate 4-stage paving process (stock, flatten, place, inspect)|22|
|12:39:30|yg-gulbi†|[368989c](https://github.com/yg-gulbi/c-1/commit/368989cafc1f4fab6dcca5071a2af789ac2bed1d)|feat(flatten): 윗면 x 방향 보고 surface_report (남음·모자람, 측정 중 들어간 깊이)|5|
|12:47:55|yg-gulbi†|[71e92cf](https://github.com/yg-gulbi/c-1/commit/71e92cfcb9437af84ddc7b1c5905bbb28e0b2418)|feat(flatten): 처음 잰 높이 지도와 쓸기 계획을 보여 주고 y 승인 뒤에만 쓸기|2|
|12:54:19|yg-gulbi†|[4b523ff](https://github.com/yg-gulbi/c-1/commit/4b523ff902351461ee4617c58a465bd2199f4edd)|feat(flatten): 한 방향 3구간 ×2 + 가운데에서 바깥으로, 측정 멈춤 1 N, 중단 시 스크래퍼 반납|4|
|13:13:27|ca5252†|[3ca1ca0](https://github.com/yg-gulbi/c-1/commit/3ca1ca08364ca7f6dc08abae62b7a0dfd6220817)|feat: refill-and-resume on empty stock, HMI defaults and stock count fix|6|
|13:14:01|ca5252†|[e558349](https://github.com/yg-gulbi/c-1/commit/e558349cbb92b7fae02ecaffae15387e66d99bf7)|docs: add sim verification results and change history|2|
|13:16:03|yg-gulbi†|[8630a39](https://github.com/yg-gulbi/c-1/commit/8630a3969faf38a9b8c74b16e0506b6b936be984)|feat(flatten): 쓸기 높이 고정 flat_fixed_z [12.5, 11.0, 10.5], 측정은 기록·확인용|2|
|13:17:41|yg-gulbi†|[e226f6b](https://github.com/yg-gulbi/c-1/commit/e226f6b3395d3bea7ea3dcccc1548ed85afd6995)|fix(flatten): 쓸기 높이 = 측정 T 한 높이 (세 번 같음), 고정값 기본 해제|2|
|13:31:00|yg-gulbi†|[b89e452](https://github.com/yg-gulbi/c-1/commit/b89e452a7f9cc2b7b03c141f045e528132721772)|fix(flatten): 윗면 측정점에서 x 650 제외 (공중 Fz 경사로 거짓 닿음, 벽 쓸림 의심)|1|
|13:36:26|yg-gulbi†|[6cf4b14](https://github.com/yg-gulbi/c-1/commit/6cf4b14f1b25d2e1bd3ae70f67df694768fa8229)|revert(flatten): 윗면 측정점 x 650 다시 포함 (사용자: 첫 위치 아까 것으로)|1|
|13:41:34|yg-gulbi†|[bf8a000](https://github.com/yg-gulbi/c-1/commit/bf8a0006698478d11a2e700d75f82ead7b0e6a56)|fix(flatten): 먼 쪽에서 반납 시 x 620 으로 먼저 수평 이동, mode:=return (쥔 스크래퍼 반납만)|1|
|14:01:11|yg-gulbi†|[3706c4a](https://github.com/yg-gulbi/c-1/commit/3706c4af6d1435387e9c8e9ab2f33d1631e3471e)|fix(flatten): 닿은 높이를 멈춘 곳에서 거슬러 찾기(드리프트 제외, 하한까지 가면 빈 곳), 멈춤은 + 방향만|2|
|14:05:45|yg-gulbi†|[89175c3](https://github.com/yg-gulbi/c-1/commit/89175c309fad6966b289d5d8e254a4780e74939b)|perf(flatten): 공중 이동 속도 올림 (모래에 닿는 하강·쓸기·측정 하강은 그대로)|3|
|14:21:36|yg-gulbi†|[a45e13f](https://github.com/yg-gulbi/c-1/commit/a45e13f2dbaf7824292cec2760a509f4ea969aa3)|feat(flatten): 높이 지도 남는 곳→모자란 곳 계획 쓸기 + T+0.5 마무리 왕복|4|
|14:43:59|yg-gulbi†|[69acb27](https://github.com/yg-gulbi/c-1/commit/69acb27cd884687a5df3720d2614a473650ab410)|feat(flatten): plan strokes at T+0.5, finish passes from heavier to lighter side|4|
|15:23:16|yg-gulbi†|[13cd400](https://github.com/yg-gulbi/c-1/commit/13cd400520a23c240030bda93bcd7a5732042d2e)|feat(flatten): 힘 안전 한계 20 N(측정 10, 쓸기 15에서), 윗면 측정점 10 mm 간격 27점|2|
|15:23:16|yg-gulbi†|[bd39325](https://github.com/yg-gulbi/c-1/commit/bd393254adceaaf07125dfe3a42e360cf806d306)|fix(flatten): 윗면 측정 하강 중 힘 값이 0.1 s 넘게 끊기면 정지 후 이어감|2|
|15:35:17|yg-gulbi†|[06e0574](https://github.com/yg-gulbi/c-1/commit/06e057424c68e713a16b51455b2f9bbedff30456)|docs(flatten): 초기 자갈 배치 시나리오 10종, E18 힘 값 끊김 원인(Wi-Fi 서비스 응답 지연), 증거 그림 갱신|20|
|15:36:41|yg-gulbi†|[06857cf](https://github.com/yg-gulbi/c-1/commit/06857cf2ef0ad02e054083f7b3d9529a927ff356)|logs(flatten): 파트1 평탄화 실행 로그 2026-12-11~12-13 (210 실행)|742|
|15:37:02|yg-gulbi†|[dd73697](https://github.com/yg-gulbi/c-1/commit/dd736979fceeead015a338070f128a75cfd9e6d2)|docs(flatten): 원본 로그는 logs/part1-flatten 브랜치에 공유|1|
|16:29:15|yg-gulbi†|[91aa3cc](https://github.com/yg-gulbi/c-1/commit/91aa3cc59bd048b1bf706d6a2e28e0dcb299c2d8)|feat(flatten): 이미 잰 윗면 로그로 평탄화(flat_surf_dir), 기준값 모을 때 응답 지연이면 gap_abort_s 까지 기다림|2|
|16:29:26|yg-gulbi†|[a1f53ff](https://github.com/yg-gulbi/c-1/commit/a1f53ff2bd633c1e59dc0501107da1798a4b48c1)|logs(flatten): 2026-12-13 오후 실행 로그 추가 (끊김 원인·끊김 정지 실기·유선 시도)|36|
|16:52:41|yg-gulbi†|[f332daf](https://github.com/yg-gulbi/c-1/commit/f332daf7ced4d783a8a5f4d834ad10c495d7b136)|fix(flatten): scraper_pick 의 log_root 를 하위 노드(surface_probe, drag_probe)에도 넘김|1|
|17:19:33|yg-gulbi†|[20c30a6](https://github.com/yg-gulbi/c-1/commit/20c30a6abc6ea053883b0777fb532766899f6615)|feat(flatten): 계획·마무리 쓸기 날 높이 T+2, 끌려 나오는 깊이 flat_drag_mm 2 mm 를 계획 모델에 반영|2|
|17:19:41|yg-gulbi†|[d87b506](https://github.com/yg-gulbi/c-1/commit/d87b506fabe705271f7f518bcd4f77e2a254c8cd)|logs(flatten): AGENTS.md·CLAUDE.md 공유, 새 실행 로그 추가|3|
|17:39:54|yg-gulbi†|[99ed2ac](https://github.com/yg-gulbi/c-1/commit/99ed2aca6ad063d606767420418b0064c4ed748f)|feat(flatten): 마무리 쓸기 왕복, 벽 쪽으로 가는 쓸기는 끝에서 flat_end_margin(20 mm) 앞에서 듦|4|
|19:13:00|yg-gulbi†|[f3db587](https://github.com/yg-gulbi/c-1/commit/f3db5875734885d39c3e8264383b4568c1b49847)|feat(flatten): 진단·실시간 지도·offset 분석 추가, 마무리 돌아오는 쓸기 T+3, 승인 Enter/Ctrl+C|14|
|22:05:06|yg-gulbi†|[4a91aeb](https://github.com/yg-gulbi/c-1/commit/4a91aeba9c94ddb2fd3f8a3214b5975a69b0a00f)|refactor(flatten): 단계별 구조 정리, robust 계획 기본값, offset·예상 범위 보강|20|
|22:05:17|yg-gulbi†|[9b586a2](https://github.com/yg-gulbi/c-1/commit/9b586a21bffcf46e398522fd40765fc44ea38f4f)|docs(flatten): 계획 방법 비교(E19·E20), robust 결정, 코드 구성·실기 확인 순서|20|
|23:09:13|yg-gulbi|[93def59](https://github.com/yg-gulbi/c-1/commit/93def59a23478cea6e17cd7fcd89882dcda8db0a)|docs: 작업맵에 롤러와 스크래퍼 거치 위치 및 RG2 파지 높이 표시|2|
|23:12:40|yg-gulbi†|[1b03ca7](https://github.com/yg-gulbi/c-1/commit/1b03ca74b9fbe48ba104d1003095a239d16013bd)|Merge main 93def59: 작업맵 롤러·스크래퍼 거치 위치 (파트1 평탄화 설정 기준)|—|
|23:26:01|yg-gulbi†|[9846073](https://github.com/yg-gulbi/c-1/commit/98460730ce1c0569eceaa91840f69024ceed7718)|feat(flatten): 롤러 측정(roller_map)·맵 XY 확인(map_check), 힘·순응 제어 호출, 받침 위치 설정|9|
|23:26:01|yg-gulbi†|[bcc0f1f](https://github.com/yg-gulbi/c-1/commit/bcc0f1fed4e9e4b454ce66d7de2e8a1997e27aac)|docs(flatten): 2026-12-14 실기 준비(순서·맵 XY 확인·공구 체크리스트·TCP 계산), 롤러 측정 단계; 쓰지 않는 TCP_기준 문서 삭제|3|
|23:31:49|yg-gulbi†|[8cd7137](https://github.com/yg-gulbi/c-1/commit/8cd713732f8822da1f23cf7726fb417164ee6a2c)|feat(cad): 파트1 공구 최종 CAD — 스크래퍼 V5·받침 V1, 측정 롤러 V6 Ø64, 받침 배치|178|
|23:32:08|yg-gulbi†|[62d9c1e](https://github.com/yg-gulbi/c-1/commit/62d9c1e2d699e78bbccb81ea0f4b35684997243a)|docs(flatten): 공구 적재대와 RG2 파지 기준 섹션 추가, 배치 도면 링크는 hardware/cad/rg2_docks_layout 기준|1|
|23:39:08|yg-gulbi†|[2ca50b5](https://github.com/yg-gulbi/c-1/commit/2ca50b5bbdd2f70332ad410d87eca248646981f9)|docs(flatten): 12-14 실기 준비를 아침(빈 그리퍼)·저녁(공구 도착)으로 나눔, 저녁 V5 코드 변경 목록|1|
|23:42:38|yg-gulbi†|[1bf96ad](https://github.com/yg-gulbi/c-1/commit/1bf96adf3c474bede429410215c81655ae0fdaec)|fix(flatten): 아침 실험은 지금 스크래퍼 — 집는 위치를 실기 티칭값으로 되돌림, 실기 준비 순서 갱신|2|
|23:44:04|yg-gulbi†|[a2c01ff](https://github.com/yg-gulbi/c-1/commit/a2c01fff8550fc11b110f592eca37c84f2addac6)|docs(flatten): 아침 평탄화 실기 시간 1시간으로 정정|1|

## 12-14

|시각|작성자|커밋|기록|변경 경로 수|
|---|---|---|---|---:|
|08:59:51|yg-gulbi†|[e1c6df9](https://github.com/yg-gulbi/c-1/commit/e1c6df9066ee08b9e531448be75d360e4fea9929)|docs(flatten): 아침 뒤 서버 로그 가져오기 절차(F)|1|
|09:22:35|yg-gulbi†|[af59150](https://github.com/yg-gulbi/c-1/commit/af59150e248aaff0a5632129e1d0969942fae844)|feat(flatten): interactive:=false 로 Enter 대기 없이 통합 실행|4|
|09:37:51|yg-gulbi†|[4017034](https://github.com/yg-gulbi/c-1/commit/4017034409669ee457a7758681edff4b56308824)|feat(flatten): 통합용 1차안 — 평탄화 실행에 필요한 코드만 (scraper_pick 진입점)|23|
|09:42:11|flypig341†|[3c7400d](https://github.com/yg-gulbi/c-1/commit/3c7400dccb4a29f3f2e8421bae43d6ff4229bc73)|fix(hmi): restore the 130 deg J3 guard stop line|3|
|09:58:30|yg-gulbi†|[e0fbaf9](https://github.com/yg-gulbi/c-1/commit/e0fbaf955035cbc24aab2d0ea299f62d67fba4c2)|docs(flatten): 차수 구분 기록 — 2차 통합 브랜치·태그, 3차(롤러) 브랜치 시작|1|
|09:58:50|yg-gulbi†|[bdc5d38](https://github.com/yg-gulbi/c-1/commit/bdc5d382d6d4d9391b9d3ca016d550bc970cc6e4)|docs(flatten): 차수 구분 표의 빠진 브랜치·태그 이름 복구|1|
|10:27:31|ca5252†|[ab9e499](https://github.com/yg-gulbi/c-1/commit/ab9e499ebbf7fdbfb65da8a976f10e088b2aca99)|feat: per-stage progress, web run history page, skip heartbeat in DB log|13|
|10:30:09|ca5252†|[017b4f5](https://github.com/yg-gulbi/c-1/commit/017b4f5eccd104870c9e9631efbe2c7f37bf9f8b)|feat: fixed force monitor lines (warn 8 N, danger 9 N) in HMI and web|6|
|10:34:57|ca5252†|[4d60607](https://github.com/yg-gulbi/c-1/commit/4d60607c08c6c26d55540b18deb0738d352368f3)|feat: HMI force graph shows live tool force minus baseline|4|
|10:46:35|ca5252†|[c33a971](https://github.com/yg-gulbi/c-1/commit/c33a971a36076c5f625faa15511945652e885ef6)|feat: HMI login and roles, remove calibration panel, record full robot data in DB|10|
|10:58:41|yg-gulbi†|[d58e5fd](https://github.com/yg-gulbi/c-1/commit/d58e5fdc577e87eadcc172a70383ea91edd5d8ae)|docs(flatten): 트러블슈팅 기록 20건과 팀 Notion 등록 2건(센싱 지연, Fx 계단) 그림|30|
|10:58:43|ca5252†|[3be8015](https://github.com/yg-gulbi/c-1/commit/3be80153c5d779d8df906f8f0edeecb252db2656)|feat: closing the HMI stops the robot and shuts down every launched node|6|
|11:10:17|ca5252†|[599ca59](https://github.com/yg-gulbi/c-1/commit/599ca597ebbbcc879bf06fb9eac987f22fee855e)|fix: stop polling joint torque sensors and TCP pose from the HMI guard|3|
|11:36:32|ca5252†|[72f5b2e](https://github.com/yg-gulbi/c-1/commit/72f5b2e52804a9d999d04208a685bef911c68775)|fix: HMI reads force only while running, operators can reset Doosan safe stop|5|
|11:51:10|flypig341†|[6d7e9ee](https://github.com/yg-gulbi/c-1/commit/6d7e9ee57fdc7ff118453f3da644fc49361a7c34)|fix(rokey): stock count, contact detection and startup on the real robot|2|
|11:51:10|flypig341†|[0c0ec40](https://github.com/yg-gulbi/c-1/commit/0c0ec40e1bc93321a7d54336ac8173744f21cd2c)|docs(pick-place): record 2026-12-14 real-robot fixes on chan|2|
|12:13:56|ca5252†|[3b7bc9d](https://github.com/yg-gulbi/c-1/commit/3b7bc9d7662269833f6b167655119a38406f6530)|feat: HMI joint control window with J1-J6 sliders|7|
|16:13:26|flypig341†|[5aa4e73](https://github.com/yg-gulbi/c-1/commit/5aa4e735b586d7117df22517ddfc3a5213c00098)|feat: install area (upper/lower/both sidewalk) across place, flatten and inspect|13|
|16:44:51|flypig341†|[3c4f988](https://github.com/yg-gulbi/c-1/commit/3c4f988d3b098fe07dfef65324f9819af6836dd7)|fix: inspect probes +2 mm in Y, rack 6.5 mm lower, standalone inspect per area|4|
|17:01:02|yg-gulbi|[6947d04](https://github.com/yg-gulbi/c-1/commit/6947d04caff1680a9dbf77837c330b80c8e8ccc4)|docs: 레고판 오른쪽 X480부터 롤러와 스크래퍼 받침을 연속 배치|2|
|17:19:37|yg-gulbi|[f1aef7d](https://github.com/yg-gulbi/c-1/commit/f1aef7d6da45e72719fdec9f0057f9ed9b155e24)|docs: 공구 CAD에서 예전 작업맵을 분리하고 현재 배치 기준 연결|47|
|17:41:37|ca5252†|[60fd497](https://github.com/yg-gulbi/c-1/commit/60fd497717d6e822cbaca5e6c5e26c957d678c1c)|feat(hmi): V2 3D view per stage tab (2D/3D toggle)|6|
|17:41:48|ca5252†|[1a642eb](https://github.com/yg-gulbi/c-1/commit/1a642eb245bdca9ad415a0370065889e33a28f00)|feat(hmi): V3 3D robot follows live joint states|2|
|18:00:54|yg-gulbi†|[1b545e9](https://github.com/yg-gulbi/c-1/commit/1b545e914ae77b7912437de9564b7626028c8563)|feat(flatten): 툴 무게·TCP 를 F1_ 이름으로 코드 등록 (register_tool_tcp, tool_tcp_problem)|2|
|18:00:54|yg-gulbi†|[1ae329d](https://github.com/yg-gulbi/c-1/commit/1ae329d12a63a274b85d0e2f6094d4a6c422c666)|feat(flatten): 롤러 측정에 코드 등록·공중 왕복(air_roll, ROLL-1c)·B 신호 열 추가|4|
|18:00:54|yg-gulbi†|[fef9b6f](https://github.com/yg-gulbi/c-1/commit/fef9b6f308defd7ed3581f48cdec67432b9f4010)|feat(flatten): 툴 무게·TCP 를 F1_ 이름으로 코드 등록 (register_tool_tcp, tool_tcp_problem)|2|
|18:01:15|yg-gulbi†|[e68cdc1](https://github.com/yg-gulbi/c-1/commit/e68cdc1d1a77944b1994d0bf922acd7dc21fac7d)|docs(flatten): 2차-새 스크래퍼 브랜치 기록 (목적·기준 커밋·남은 일)|1|
|18:08:59|flypig341†|[aa599e2](https://github.com/yg-gulbi/c-1/commit/aa599e2ddb3d1b96d54b029f0b69430e1500588a)|feat(rokey): stop and shift when a finger snags while picking; new rack position|2|
|18:25:04|yg-gulbi†|[8af4a22](https://github.com/yg-gulbi/c-1/commit/8af4a225ef2f9ebf5950fbcd06a13e4907688a22)|merge origin/main: X480 작업맵(스크래퍼 받침 582,−222)·V5 CAD 반영|—|
|18:31:59|flypig341†|[3e4b846](https://github.com/yg-gulbi/c-1/commit/3e4b846c83f0ad72df3c1cd34d2ea3b099f91a2c)|fix(rokey): grip 5 mm shallower (GRIP_DEPTH 33.27 -> 28.27), it picked two blocks|3|
|18:32:36|yg-gulbi†|[a563246](https://github.com/yg-gulbi/c-1/commit/a5632464624b9849e4c822a5db12ed6f552df9ef)|feat(flatten): 스크래퍼 V5 값 반영 — 받침 X480 (582,−222), TCP 267.4, offset_y 0, 36 g·무게중심|4|
|18:37:32|yg-gulbi†|[bdd5f71](https://github.com/yg-gulbi/c-1/commit/bdd5f717c446e963f8f50c42685a9057116de22c)|fix(flatten): V5 TCP 267.4 → 278.8 (플랜지→닫힌 손끝 실측 245, 모델 M=0 가정 폐기), 무게중심 z 241.35|2|
|18:37:45|yg-gulbi†|[95ec99b](https://github.com/yg-gulbi/c-1/commit/95ec99b9dc1f310beea7eb470b6737e99d71cff5)|fix(flatten): V5 TCP 278.8 → 267.3 (닫힌 손끝 실측 정정 233.5, 모델과 일치), 무게중심 z 229.85|2|
|18:40:56|yg-gulbi†|[a7e6d0c](https://github.com/yg-gulbi/c-1/commit/a7e6d0c5c69ba59a694b2d37f04a5d6f7fef6aa1)|feat(flatten): scraper_pick 시작 때 F1_V5_TCP(267.3)·F1_V5_W(1.206 kg) 코드 등록, 끝나면 처음 선택 복원|4|
|18:46:35|yg-gulbi†|[acd3486](https://github.com/yg-gulbi/c-1/commit/acd348651152469b7a7296e025b2d75214a18607)|fix(flatten): scraper_pick 복원 시 이미 선택된 이름은 건너뜀, 정지 시 멈춘 위치 기록 (실기 184421)|1|
|18:47:54|yg-gulbi†|[375b515](https://github.com/yg-gulbi/c-1/commit/375b515b04527e2170cbbbd4e46cb6dc5b4f41c1)|fix(flatten): V5 집는 자세 C 172.32 → 82.32 (손가락 닫힘을 날 폭 Y 방향으로, 실기 184421)|1|
|18:53:17|yg-gulbi†|[03ee9c8](https://github.com/yg-gulbi/c-1/commit/03ee9c80cab568dd905bb1493fa5b9d573df77e7)|fix(flatten): V5 집는 위치 실기 보정 (582,−222,7.5) → (572,−220,10.5)|1|
|18:56:06|yg-gulbi†|[9c95308](https://github.com/yg-gulbi/c-1/commit/9c953082958fabc8e3dde473ce1ade65d8957847)|fix(flatten): V5 pick_z 10.5 → 15.5 (실기 사용자 보정 +5)|1|
|18:57:14|yg-gulbi†|[80ad2a8](https://github.com/yg-gulbi/c-1/commit/80ad2a82e19bb7e75eaa888137eb376e83fc645c)|fix(flatten): V5 pick_x 572.0 → 572.2 (실기 사용자 보정)|1|
|19:03:12|yg-gulbi†|[0afbc6c](https://github.com/yg-gulbi/c-1/commit/0afbc6cc27233251352eaead83d4482ff0ed1cca)|feat(flatten): 롤러 V6 집기 값을 params 에 (508.2,−201,16, F1_ROLL_TCP 307.3, F1_ROLL_W 1.22 kg), tool:=roller 로 전환|3|
|19:08:24|yg-gulbi†|[cca6eb7](https://github.com/yg-gulbi/c-1/commit/cca6eb7fdfe66679603d2c1ab9a2d8fb4f3d33c1)|feat(flatten): V5 경로 IK(F0) 반영 — travel_z 130, flat_xs 28점(650 뺌·560/570 복귀), far 652, end 363|1|
|19:14:25|yg-gulbi†|[c013c93](https://github.com/yg-gulbi/c-1/commit/c013c93a450dc782157a5977f22967737284bf67)|fix(flatten): V5 start_y −121.5 → −119.5 (실기 사용자 보정 y +2)|1|
|19:17:06|yg-gulbi†|[b7c9059](https://github.com/yg-gulbi/c-1/commit/b7c905959ea8a14aafa6ce51eecc42f0a51a9ea2)|fix(flatten): scraper_pick 중단 시 정지를 motion/move_stop(QSTOP) 서비스로 (DSR_ROBOT2 에 stop 없음, 실기 191216)|1|
|19:20:41|yg-gulbi†|[4248f2a](https://github.com/yg-gulbi/c-1/commit/4248f2ab52968f5ed8eef584feadc94b15fc2481)|fix(flatten): TCP +8 정정 — V5 267.3 → 275.3, 롤러 307.3 → 315.3, 집기 z 맵 값(7.5·8.0)으로|4|
|19:33:46|yg-gulbi†|[4e7b8c8](https://github.com/yg-gulbi/c-1/commit/4e7b8c82b9b6085dfe14051e1136e225863a96ec)|feat(flatten): 힘 한계 30 N (하위 노드에 force_max_n 전달), 양 끝 far 654·end 361·end_margin 10 (사용자 2026-12-14)|2|
|19:49:54|yg-gulbi†|[884327b](https://github.com/yg-gulbi/c-1/commit/884327b11e385c9413dd61164b4d5c2358d5a7ce)|feat(flatten): 점 측정 시작 높이 flat_probe_z 26.2 (start_z +5), 측정 뒤 start_z 로 내려 쓸기 (사용자 2026-12-14)|2|
|19:53:36|yg-gulbi†|[f180937](https://github.com/yg-gulbi/c-1/commit/f180937c967a2436f9c9e8aeba325520bc3c39df)|feat(flatten): 점 측정에 양쪽 맨 끝(flat_far_x 654, flat_end_x 361)을 항상 포함 → 30점 (사용자 2026-12-14)|2|
|19:59:18|yg-gulbi†|[b96b03e](https://github.com/yg-gulbi/c-1/commit/b96b03eb5d03e7b1494bb981b1629d1eb8700ad5)|fix(flatten): surface_probe x 하한 370 → 360 (양 끝 361 측정, 실기 195754 거부)|1|
|20:12:37|yg-gulbi†|[28ca68d](https://github.com/yg-gulbi/c-1/commit/28ca68d3bc5cf4c46e758bb4206f658f53466cdf)|feat(flatten): 쓸기 높이 오프셋 전부 0 (plan_dz·finish_dz·drag_mm·finish_up, 사용자 2026-12-14 V5 첫 실기)|1|
|21:11:42|yg-gulbi†|[b579b89](https://github.com/yg-gulbi/c-1/commit/b579b897c055bb5b363b5879183ab5173ee9bb09)|feat(flatten): 통합용 V5판 — 스크래퍼 V5 평탄화 실행에 필요한 코드만 (scraper_pick 진입점)|24|
|21:11:58|yg-gulbi†|[899d4f3](https://github.com/yg-gulbi/c-1/commit/899d4f3a63262ca5fd9c3e555d38f1ba1a531880)|docs(flatten): 2차-새 스크래퍼 마감 기록과 통합 브랜치(b579b89) 기록|1|
|21:16:08|yg-gulbi†|[726c0a5](https://github.com/yg-gulbi/c-1/commit/726c0a52c2077d17f117b133c3046ec34f75a0b0)|docs(flatten): offset +2 원인을 자갈 끌림에서 이전 스크래퍼 휨으로 정정 (사용자 2026-12-14)|2|
|21:17:47|yg-gulbi†|[0482f95](https://github.com/yg-gulbi/c-1/commit/0482f95148475e50f05d66c1d91619e106eff25a)|docs(flatten): offset +2 원인 문구를 자갈 끌림에서 이전 스크래퍼 휨으로 정정 (사용자 2026-12-14)|6|
|21:18:07|yg-gulbi†|[5ebd67e](https://github.com/yg-gulbi/c-1/commit/5ebd67e4fc50bae6c6cc8dcb57a6f44f257a5aca)|docs(flatten): offset +2 원인 주석을 이전 스크래퍼 휨으로 정정 (사용자 2026-12-14)|3|
|21:24:21|yg-gulbi†|[eaa106a](https://github.com/yg-gulbi/c-1/commit/eaa106aa3be5f506c9d075a682d8359f0338bcd8)|merge: v2-scraper 실기값(V5·롤러 집기·TCP·X480 맵·move_stop)을 v3 에, ROLL-1a 를 롤러 자동 집기로|—|
|21:30:46|yg-gulbi†|[c8cba68](https://github.com/yg-gulbi/c-1/commit/c8cba68b1f646bdb234cacb1204a2dee6a383bb5)|fix(flatten): roller_map 툴·TCP 등록을 수동 모드에서, scraper_pick 정지 서비스 이름 정정|4|
|21:36:10|yg-gulbi†|[570e165](https://github.com/yg-gulbi/c-1/commit/570e1655bed1671ec5eefc421a9df579db4fe21a)|docs(flatten): EXP-F06-ROLL-1a 실기 합격 (켠 뒤 −0.006, 끈 뒤 −0.148 mm)|1|
|21:40:44|yg-gulbi†|[c7ec1de](https://github.com/yg-gulbi/c-1/commit/c7ec1de229236215052ae2bc54e40741d5892781)|fix(flatten): roller_map x 범위 385~630 (X480 실측 벽 354.6·659.4 − 바퀴 반지름 32)|2|

## 12-15

|시각|작성자|커밋|기록|변경 경로 수|
|---|---|---|---|---:|
|08:45:16|yg-gulbi†|[cd8a84e](https://github.com/yg-gulbi/c-1/commit/cd8a84e5d4eeee9c8ae8719c7d3f9d18284fc71a)|feat(flatten): 롤러 시험 한 번 실행(action:=roll), 툴·TCP 동시 선택, 등록은 필요할 때만|8|
|09:03:37|yg-gulbi†|[acd1435](https://github.com/yg-gulbi/c-1/commit/acd1435d41c116e437c8d6dca75533a1cffa714c)|logs(flatten): 2026-12-13~15 노트북 실행 로그 (V5 집기·ROLL-1a·분석 폴더)|341|
|09:09:03|yg-gulbi†|[1ec6ce8](https://github.com/yg-gulbi/c-1/commit/1ec6ce89319b1a936695036d77f631a2521c12af)|logs(flatten): 2026-12-15 서버 실행 로그 (ROLL-1b 등)|263|
|09:12:21|yg-gulbi†|[19b3052](https://github.com/yg-gulbi/c-1/commit/19b3052df06a80255a302b361f6188d44c376444)|docs(flatten): EXP-F06-ROLL-1b 부분 합격 (부호 합격, 힘 0.18 N / 목표 1 N)|1|
|09:12:27|yg-gulbi†|[02403dc](https://github.com/yg-gulbi/c-1/commit/02403dca92db4eb13b5aeb0c8da334b17551867a)|logs(flatten): ROLL-1b 해석·그림, 이동 경고 검증 해석|2|
|09:31:48|YUCHAN1005†|[7b5885a](https://github.com/yg-gulbi/c-1/commit/7b5885a8159e28ffa926d497329964b9f0b60e91)|Add 06_tamper.stl: 70x76 tamper plate with RG2 arch-pocket handle (pocket from 04_grip_fork)|1|
|09:48:32|flypig341†|[3aacb78](https://github.com/yg-gulbi/c-1/commit/3aacb7831ef13e8e5ae00beedfb41bfe6db74085)|feat(flatten): fast / precise modes; precise uses part1's flatten algorithm|8|
|09:58:16|ca5252†|[d2a6b6d](https://github.com/yg-gulbi/c-1/commit/d2a6b6d6512f8ae8a52fa70d3b4c04b1435563f9)|feat(hmi): pick flatten mode fast / precise and show precise progress|4|
|09:59:09|flypig341†|[8f28dac](https://github.com/yg-gulbi/c-1/commit/8f28dac1805ba3a4faf21706df7634d218677279)|feat(flatten): precise mode uses part1's V5 scraper values (floor 6.2, dock, F1_V5_TCP)|4|
|10:08:27|flypig341†|[eecded5](https://github.com/yg-gulbi/c-1/commit/eecded5117ea3d2d92dddbc81844b8d5d024017c)|feat(flatten): fast mode on part1's V5 setup too; stages re-check TCP|5|
|10:10:24|flypig341†|[e31931c](https://github.com/yg-gulbi/c-1/commit/e31931c74474ca22075b7e7071ac7f63be43d9d9)|docs(flatten): note the HMI mode picker update and how it lines up|1|
|10:14:15|yg-gulbi†|[bdd40b1](https://github.com/yg-gulbi/c-1/commit/bdd40b14392193f322fa2d9eccb66c7c2f5d2e71)|docs(flatten): 12-11~12-13 실행 정리 — E21 평탄화 시도 1~11차, E22 실행 결과 분류, run_notes.py|8|
|10:14:30|yg-gulbi†|c36081d 로컬|logs(flatten): 12-11~12-13 실행 해석 143건(해석.md·run_note.png), E21·E22 그림 생성 기록|205|
|10:37:54|flypig341†|[7cedc05](https://github.com/yg-gulbi/c-1/commit/7cedc05daf010b2922c96d9e56c83e80ee5d5b50)|docs(flatten): mixed c-1 / c-1-chan launch and the stuck-at-startup home button|1|
|10:41:38|flypig341†|[6e088c4](https://github.com/yg-gulbi/c-1/commit/6e088c4f8d31fce6629c654c056bd73981338658)|fix(flatten): register/select F1_V5_TCP in manual mode like feat; same for TCP restore|4|
|11:00:33|flypig341†|[e8b71ba](https://github.com/yg-gulbi/c-1/commit/e8b71baa99f26c4491e1cde04013362ec22bf60b)|feat(flatten): go pick the scraper at 150 mm/s (empty hand, same as block travel)|2|
|11:09:56|flypig341†|[f843ecc](https://github.com/yg-gulbi/c-1/commit/f843eccfe94fdaa4efc9f7995e4d165c306e0115)|fix(rokey): ping the controller with a timeout before the first DSR call; flatten judges TCP by get_tcp|3|
|11:37:03|ca5252†|[8830841](https://github.com/yg-gulbi/c-1/commit/883084116b00aa5c7dcb74bf740eca33cab76483)|feat(hmi): V3 real-coordinate 3D, flatten section from joints, UI fixes|12|
|11:38:41|flypig341|[423680b](https://github.com/yg-gulbi/c-1/commit/423680b479fcba5ff4c5dc3e435646697fe76eec)|Merge remote-tracking branch 'origin/chan-hmi-v3' into chan|—|
|11:51:58|flypig341†|[d23ebea](https://github.com/yg-gulbi/c-1/commit/d23ebeac590608bc06f6764093c194c94d5d33d4)|feat(flatten): stay on GripperDA_v1 (no TCP switching), new scraper taught points|3|
|11:52:00|yg-gulbi†|[4cd49a5](https://github.com/yg-gulbi/c-1/commit/4cd49a5d31570e584a4ceed7e58764e260b5dedb)|feat(flatten): tool_frame — 고정 TCP(GripperDA_v1 280)·Tool Weight 로 공구 끝 좌표 변환·시작 검사|2|
|11:54:05|flypig341†|[0461552](https://github.com/yg-gulbi/c-1/commit/0461552a2660e467a0e58054abcbf37d22b47c23)|feat(hmi): flatten view uses the node's GripperDA_v1 values (floor 11.79, point = flange + 200)|6|
|11:58:44|yg-gulbi†|[b8b2b80](https://github.com/yg-gulbi/c-1/commit/b8b2b80f21174f1136bd1b6b89a31a4edb018971)|feat(flatten): 툴·TCP 선택·등록·전환 제거, 팀 고정 Tool Weight·GripperDA_v1 확인만 + 공구 끝 변환 적용|9|
|11:59:32|yg-gulbi†|[e3bb88c](https://github.com/yg-gulbi/c-1/commit/e3bb88cef457e4fffa02b7f9494ddf5ac6a9f014)|docs(flatten): 툴·TCP 팀 고정값 + 공구 끝 변환 (code.md, 03·10단계)|3|
|11:59:51|flypig341†|[4be0b35](https://github.com/yg-gulbi/c-1/commit/4be0b35c114886838df2ff3f624d7008369d4bc4)|feat(flatten): fast mode enters and lifts at the same points as precise|2|
|12:04:21|flypig341†|[b44bbbe](https://github.com/yg-gulbi/c-1/commit/b44bbbe1348370863ea05d1406d97dbe1da86d08)|fix(flatten): release the scraper 10 mm above the pick height (it hit the dock and safe-stopped)|2|
|12:13:54|flypig341†|[3f78232](https://github.com/yg-gulbi/c-1/commit/3f78232f3ad4fe6761dc0ac2f2512ba800c88e0b)|feat(flatten): precise floor reference 5 mm lower (probe and sweep limits follow)|3|
|12:14:13|flypig341†|[9915f4f](https://github.com/yg-gulbi/c-1/commit/9915f4fb9ecfde01cb79fb82d2738439d7ab61cf)|feat(flatten): fast mode blade 5 mm lower too (13.19)|2|
|12:19:01|yg-gulbi†|[b9529da](https://github.com/yg-gulbi/c-1/commit/b9529da50080d8c6caf0fab69fff6f7cf9bcb689)|feat(flatten): roller_map 힘 보정 force_bias_n, 상대값 방식 force_mode:=rel, stop_n 0.5|3|
|12:19:28|yg-gulbi†|[b98484c](https://github.com/yg-gulbi/c-1/commit/b98484cea45fcfe0b67c87bc9561151886bb1afb)|docs(flatten): E23 노트북 vs 서버 PC 끊김 비교, ROLL-1b 노트북 1/2/3 N 결과(참고용)|5|
|12:33:17|flypig341†|[d148636](https://github.com/yg-gulbi/c-1/commit/d14863661a896f228cab104e698c6dfc7e9efe26)|feat(flatten): floor reference 10 mm below the taught touch point (fast blade 8.19)|3|
|13:58:56|yg-gulbi†|c393464 로컬|feat(flatten): 2D 쓸기 모델·롤러 측정 흉내·롤러 입력 계획 추가, 강건 가정 δ 를 0 중심으로|5|
|14:01:29|flypig341†|[b316335](https://github.com/yg-gulbi/c-1/commit/b31633525b8dd953dff8b5126c0584ba47543f62)|fix(rokey): stop a push when no block is felt within 45 mm (it pushed air to max distance)|2|
|14:26:47|ca5252†|[4ac01ec](https://github.com/yg-gulbi/c-1/commit/4ac01ec289c1b45161d779ad07343f676da42ef5)|fix(hmi): flatten view fixes from the real-robot check|5|
|14:33:08|ca5252†|[4e51a19](https://github.com/yg-gulbi/c-1/commit/4e51a19cf4c88342d49e54bd9f607f3217039d2b)|feat(hmi): show sand pushed ahead of the blade in fast mode|2|
|14:34:24|ca5252†|[2df2617](https://github.com/yg-gulbi/c-1/commit/2df2617e830544db3535b776a7f593ad96d186f2)|fix(hmi): place/inspect 3D bed follows the task node install coordinates|2|
|14:35:56|flypig341|[06b1ca5](https://github.com/yg-gulbi/c-1/commit/06b1ca53fa0cf4494fdceb549145edd459ed89b8)|Merge remote-tracking branch 'origin/chan' into chan|—|
|14:54:04|ca5252†|[a175a20](https://github.com/yg-gulbi/c-1/commit/a175a201e1f8045974bd0689e18e4ee3262f9df8)|fix(hmi): grip/release from gripper state, final cell layout, block grip pose|5|
|15:07:42|ca5252†|[3546271](https://github.com/yg-gulbi/c-1/commit/3546271d6aa16674cec8ff95648a624b99a9c2d4)|feat: plan apply after stop resets progress and starts over|4|
|15:22:53|flypig341|[b047079](https://github.com/yg-gulbi/c-1/commit/b047079b70fd94f3ad527450584bf5de55725c03)|Merge remote-tracking branch 'origin/chan' into chan|—|
|15:32:44|yg-gulbi†|9dde412 로컬|feat(flatten): y 정리 계획(plan_y)과 롤러 측정 → y·x 쓸기 한 번에 만드는 build_plan_roller 추가|3|
|15:44:41|flypig341†|[ff0d71d](https://github.com/yg-gulbi/c-1/commit/ff0d71da45e54dde8d014402d2f28f85526ebcf1)|fix(hmi): GripperDA_v1 is ~281 mm (scraper was drawn flipped); flatten depth back to 5 mm|4|
|15:50:51|flypig341†|[e34b0b5](https://github.com/yg-gulbi/c-1/commit/e34b0b56a587d0a5799f50cd23d4150ec54b220e)|feat(flatten): floor reference 6 mm below the taught point (fast 12.19)|3|
|15:54:54|flypig341†|[9f087b8](https://github.com/yg-gulbi/c-1/commit/9f087b81ab8da117c9026cdb4823a16aab3063ba)|docs(hmi): 12-15 real-robot HMI check: merged UI changes, flipped scraper, missing sand motion, jumpy force|1|
|16:28:59|ca5252†|[78ac659](https://github.com/yg-gulbi/c-1/commit/78ac659a66eaa66a0fa4556389c6728898ced4fc)|fix(hmi): use measured values everywhere (TCP 281, floor, walls, sidewalk y, dock) and orient held scraper/block|4|
|16:32:55|ca5252†|[e059264](https://github.com/yg-gulbi/c-1/commit/e05926409f231ed6b86b18a1fa46b9c2c46dfc18)|fix(hmi): road and stock rack drawn from measured walls and taught slots|2|
|16:46:24|ca5252†|[eb5b532](https://github.com/yg-gulbi/c-1/commit/eb5b5323fb8c6030171d287207bdec57c29786e8)|fix(hmi): scraper held from flatten node status; dock scraper at measured pick height|3|
|17:01:35|ca5252†|[da161a9](https://github.com/yg-gulbi/c-1/commit/da161a98d9c7ed472697ce0eb8dae8bf0589ccac)|v3: add sim_local virtual test (RViz work cell, measured values) for quantitative checks|12|
|17:01:42|ca5252†|[c2d4c34](https://github.com/yg-gulbi/c-1/commit/c2d4c34603330f72b37e1186613772eff4175276)|v3: README typo|1|
|17:17:11|yg-gulbi†|[947caa7](https://github.com/yg-gulbi/c-1/commit/947caa794fc36f0f521e19c87c5d3dcfdf9dfee2)|feat(flatten): 롤러 시작 x 620 → 590 (특이점 회피), 먼 쪽 바깥은 스크래퍼로 측정|3|
|17:29:26|yg-gulbi†|[ef1926f](https://github.com/yg-gulbi/c-1/commit/ef1926f108ddd191b99c3a0d06471d0b615f713f)|logs(flatten): 2026-12-15 서버 ROLL-1b x590 (공중·A·B 각 1회) + 17:02~17:05 공중 확인|28|
|17:30:33|yg-gulbi†|[4c71ed9](https://github.com/yg-gulbi/c-1/commit/4c71ed97346f55089c79e13d3c4353225dc51ce1)|logs(flatten): 2026-12-15 서버 16:37~16:55 (x620 공중 확인, 판 올린 상태 A)|13|
|17:37:01|yg-gulbi†|[92f24ec](https://github.com/yg-gulbi/c-1/commit/92f24ecf514541dc3f5a57a462d4c74fb256010b)|logs(flatten): 2026-12-15 서버 17:33~17:36 ROLL-1b 추가 실행|12|
|17:39:46|yg-gulbi†|[a34f94d](https://github.com/yg-gulbi/c-1/commit/a34f94dfe4c4e7280f87f643e80af37cb56fa5a1)|logs(flatten): 2026-12-15 서버 17:37 ROLL-1b 추가 실행|6|
|17:41:26|ca5252†|[ab0825e](https://github.com/yg-gulbi/c-1/commit/ab0825e5dfdb5ce87e7e3b6cb3fe84abb6ca72f7)|feat(web,hmi): one-screen web layout with flatten cross-section; node-logged probe heights; cell map numbering|7|
|17:44:38|flypig341†|[c489164](https://github.com/yg-gulbi/c-1/commit/c4891646839f508dc36f3f1cb31bd597ff25715d)|docs(hmi): note afternoon UI merge and re-check of gripper/scraper orientation|1|
|18:12:25|ca5252†|[dd00fe1](https://github.com/yg-gulbi/c-1/commit/dd00fe1fa87f289d891c9030dc8670ef521997aa)|feat(hmi,sim): draw scraper V5 and scraper stand V1 from part-1 CAD|8|
|18:24:26|yg-gulbi†|[bc8d15b](https://github.com/yg-gulbi/c-1/commit/bc8d15b181671b5e0618f8393663591a9cebefae)|logs(flatten): 2026-12-15 서버 18:13 제어권 거부로 멈춘 실행, 18:20 ROLL 굴리기 x590→430 2회 (samples.csv 22.8 MB 제외)|7|
|18:25:07|yg-gulbi†|[a97bc73](https://github.com/yg-gulbi/c-1/commit/a97bc73a4ddbb71b1e8525a5ae6878c5d01df4d4)|logs(flatten): 20261215_182125_s05_roll samples.csv 를 gzip 으로 추가 (22.8 MB → 4.0 MB)|1|
|18:33:42|yg-gulbi†|[da2e742](https://github.com/yg-gulbi/c-1/commit/da2e742b55242417d002d7556637f09fb4595c07)|logs(flatten): 2026-12-15 서버 18:29~18:33 ROLL 굴리기 x→395 (2회차 sink 중단), 멈춘 시작 2건|10|
|18:35:43|yg-gulbi†|[fd37d90](https://github.com/yg-gulbi/c-1/commit/fd37d90db179c63ae9f58b2ca9cc7cc30d4f09a9)|logs(flatten): 183109 2회차 거짓 닿음 해석|1|
|19:01:40|YUCHAN1005†|[78cf1c9](https://github.com/yg-gulbi/c-1/commit/78cf1c9ecadc749508f2d76c4e124e510a615b3f)|feat(inspect): jhkzzinmak 기준 복구, 다짐판 평탄화 노드 tamp_flat 추가|15|
|20:02:34|yg-gulbi|[0612eb0](https://github.com/yg-gulbi/c-1/commit/0612eb03d081a5709d65e741741e3d7cdd1c6014)|logs(flatten): 12-15 19:54~20:01 실행 7개 (툴 확인 실패 2, 공중 굴리기, roll 2회차 거짓 닿음 분석)|19|
|20:41:48|yg-gulbi|[79c436c](https://github.com/yg-gulbi/c-1/commit/79c436c8e64f2733af882e50190f2ffa7715dad7)|logs(flatten): 12-15 20:07~20:41 롤러 굴리기 4회 (x570, force 3N, repeat 1) + 요약|25|
|20:48:20|yg-gulbi|[f3c6b7c](https://github.com/yg-gulbi/c-1/commit/f3c6b7cdfe81db86cecd9b51edfdd864ea55fd25)|logs(flatten): 12-15 20:45 롤러 굴리기 1회 (x570, force 2N) + 해석|7|
|20:51:29|yg-gulbi|[8a3950e](https://github.com/yg-gulbi/c-1/commit/8a3950eb3de90f16ebac6ef98152967a58795c08)|logs(flatten): 12-15 20:49 롤러 굴리기 1회 (x570, force 2N) + 해석|7|
|20:54:53|yg-gulbi†|[7548522](https://github.com/yg-gulbi/c-1/commit/754852297439a978584b68325660fcd3b1c5ea53)|fix(flatten): 롤러 닿음 0점을 내려가는 중에 잡고, 높이가 멈춘 뒤 굴리기 출발|3|
|20:59:57|yg-gulbi|[68fc4a5](https://github.com/yg-gulbi/c-1/commit/68fc4a58dcbbfe1cfe7b0dc40807905652d0cbaf)|logs(flatten): 12-15 20:56 롤러 굴리기 2회 연속 (x570, force 2N) + 해석, samples.csv.gz|7|
|21:07:22|yg-gulbi|[e71cb86](https://github.com/yg-gulbi/c-1/commit/e71cb863d55cacf2beec7fdce4e85a0ddfeaea73)|logs(flatten): 12-15 21:01 롤러 3줄 굴리기 (lanes 0/+17/-17, force 2N) + 해석, samples.csv.gz|7|
|21:14:13|yg-gulbi|[c03074d](https://github.com/yg-gulbi/c-1/commit/c03074dfd4edc494f3857c2957a1afd30c422e1a)|logs(flatten): 12-15 21:08 굴리기 후 윗면 측정 13점 (스크래퍼) + 해석|9|
|21:25:31|yg-gulbi†|[ad80d5b](https://github.com/yg-gulbi/c-1/commit/ad80d5bedfb2220c822aaa16e1adcec41a804866)|feat(flatten): 롤러 3줄 → 스크래퍼 끝점을 이어서 재는 measure_map.sh 추가|1|
|21:36:44|yg-gulbi|[f9540ed](https://github.com/yg-gulbi/c-1/commit/f9540ed7dba7500d69c66cbce2689526e04d917c)|logs(flatten): 12-15 21:17~21:35 롤러 3줄 x2 (lanes ±22) + 윗면 8점 + 해석, samples.csv.gz 2개|23|
|21:48:29|yg-gulbi†|[7927ecc](https://github.com/yg-gulbi/c-1/commit/7927eccbcd406d664310a13590d593378d2f9536)|feat(flatten): drag_probe 에 90° 폭 방향 쓸기 추가, 먼 쪽 끝 652·스크래퍼 7점|5|
|21:58:36|yg-gulbi|[5df1f75](https://github.com/yg-gulbi/c-1/commit/5df1f75e39ed2ad4f96a58562c5dac3cab55f777)|logs(flatten): 12-15 21:41~21:58 롤러 중단 1 + 스크래퍼 드래그 3회(사용자 중단) + 요약, samples.csv.gz|23|
|22:00:55|yg-gulbi|[d9af8b5](https://github.com/yg-gulbi/c-1/commit/d9af8b5b2d162d54fb779cbe85c81002f3cac971)|logs(flatten): measure_map 스크립트 기록 2개를 해당 롤러 실행 폴더에 추가|2|

## 12-16

|시각|작성자|커밋|기록|변경 경로 수|
|---|---|---|---|---:|
|07:02:24|yg-gulbi†|[8e97099](https://github.com/yg-gulbi/c-1/commit/8e97099e7420ddd8545683a18d1ace8f5d841b42)|feat(flatten): 롤러·스크래퍼 통합 평탄화 flatten_all, 모래 넘침 원인(지도 점 누락) 수정|19|
|07:02:39|yg-gulbi†|[1db3912](https://github.com/yg-gulbi/c-1/commit/1db3912a5a34e1fbff63970b0d5948cdddfaf101)|logs(flatten): 12-16 06:58 롤러 1줄 중단 (lift +8, 구버전 설치본으로 시작 x 620) + 해석|7|
|07:11:16|yg-gulbi†|[b07f7b9](https://github.com/yg-gulbi/c-1/commit/b07f7b929b4bf885f1ca7b6b0df51f1a86a6b79a)|logs(flatten): 12-16 07:04~07:10 롤러 1줄 x3 (1.0/1.5 N lift +8 중단, 2.0 N 완료) + 비교 해석|21|
|07:12:54|yg-gulbi†|[702bef5](https://github.com/yg-gulbi/c-1/commit/702bef54cf61317731a90a751b63c261c40024d2)|fix(part1): 평탄화 롤러 누르는 힘 기본값 2.0 -> 1.5 N|2|
|07:33:39|yg-gulbi†|[103f24a](https://github.com/yg-gulbi/c-1/commit/103f24a01d1c3ef7f744f3ef7082b5abdc1f5d63)|feat(part1): 평탄화·롤러 실행에서 Enter 대기 제거 (interactive 기본값 false)|8|
|07:38:10|yg-gulbi†|[a2eaf7b](https://github.com/yg-gulbi/c-1/commit/a2eaf7beb21ce7471fe14e3a2e015303d42ae3f5)|logs(flatten): 12-16 07:16~07:36 flatten_all 통합 1회 (롤러 구간 σ 2.95 → 0.92 mm) + 해석, samples.csv.gz 3개|31|
|07:57:36|yg-gulbi†|[06f84f7](https://github.com/yg-gulbi/c-1/commit/06f84f7ef65976bf1ff022bd556c41bbe0e77c76)|logs(flatten): 12-16 07:49~07:57 롤러 공중 굴리기(방향 따라 ±2 N) + 1.5 N 완료 + 3.0 N z_low 중단 + 해석|21|
|08:06:52|yg-gulbi†|[f191be3](https://github.com/yg-gulbi/c-1/commit/f191be3206a2254dcd1b30257f003f9637a0b158)|logs(flatten): 12-16 08:05 롤러 1줄 2.0 N, z_low 5.70 중단 (시작 때 바닥 위 1.2 mm) + 해석|7|
|08:21:45|yg-gulbi†|[e75c945](https://github.com/yg-gulbi/c-1/commit/e75c945ead846f4448d60b1a97cfb5f2b0312c7a)|feat(part1): 롤러 위치별 힘, 쓸기 후 끝점 재측정, 빠른 이동, 롤러 바닥 한계 제거|11|
|08:26:29|yg-gulbi†|[69a24a6](https://github.com/yg-gulbi/c-1/commit/69a24a6cbe924368052aebe9ddcfac6fdbadecf0)|logs(flatten): 12-16 08:14~08:25 롤러 1줄 x2회 두 번 (상대 2.0 N, 위치별 힘 press_n 1.5 N) + 비교 해석|14|
|08:31:41|yg-gulbi†|[cd7f598](https://github.com/yg-gulbi/c-1/commit/cd7f5980e873860a527047e2571168f781e84114)|feat(flatten): 위치별 힘 바꾸는 간격 10 → 30 mm, 롤러 힘 근거 문서와 그림|6|
|08:34:55|yg-gulbi†|[f9359c2](https://github.com/yg-gulbi/c-1/commit/f9359c2da137933b5a29d470de8d0bca58337aaa)|feat(flatten): 위치별 힘은 30 mm 구간 끝에서 멈춘 채 바꾸고 다시 출발|4|
|08:34:55|yg-gulbi†|[0de96de](https://github.com/yg-gulbi/c-1/commit/0de96debf93473812a358e20815e5124c0ee357d)|docs(flatten): 수정점 목록 (힘 명령 중 읽기 끊김, 먼 쪽 롤러 범위)|1|
|09:02:51|yg-gulbi†|[5da3e11](https://github.com/yg-gulbi/c-1/commit/5da3e11d8e6ee35899253e4a8ccacf2a827608bb)|logs(flatten): 12-16 08:35~09:01 롤러 1줄 x3 + flatten_all 1·2단계 (3단계 진행 중 기록 포함) + 중간 해석, samples.csv.gz|53|
|09:03:28|yg-gulbi†|[f6f8a42](https://github.com/yg-gulbi/c-1/commit/f6f8a4212ac631163864d5f757b4910a0f7f7937)|logs(flatten): flatten_all 3단계 사용자 중단·롤러 반납 실패로 해석 정정, 중단된 실행의 samples.csv 추가|2|
|09:08:34|yg-gulbi†|[febdce4](https://github.com/yg-gulbi/c-1/commit/febdce497b61feb7a1770a6e710de0a5eec2b820)|feat(flatten): 롤러 높이에서 빼는 값 1.0 → 1.28 mm, 수정점에 오르막 밀림 추가|3|
|09:23:38|yg-gulbi†|[1a3a0e2](https://github.com/yg-gulbi/c-1/commit/1a3a0e2acb2b70489d7e7d1605d0fe39ec9ea7cc)|logs(flatten): 12-16 09:08~09:20 롤러 저속 2.5 mm/s 1줄 시험 (press_n 1.5/0.5, 구버전 실행 1회 포함) + 해석|24|
|09:30:35|yg-gulbi†|[f083ca9](https://github.com/yg-gulbi/c-1/commit/f083ca9c5bb30ee5e6f3eaf63e297e67e0b156b8)|feat(flatten): 전체 실행 롤러를 누를 힘 2.0 N, 속도 2.5 mm/s 로 변경|6|
|09:34:35|ca5252†|[b63b1f0](https://github.com/yg-gulbi/c-1/commit/b63b1f043b203d6d71e150dfe663da3b3ddfaded)|feat(flatten): add ycs tamping after the scraper in stage 2, shown on HMI and web|23|
|09:37:23|flypig341†|[4761bf1](https://github.com/yg-gulbi/c-1/commit/4761bf140e92669da7848630a6dcd71850c0b608)|docs(flatten): note tamping merge and the stop path that leaves the groove diagonally|1|
|09:45:48|yg-gulbi†|[ca52171](https://github.com/yg-gulbi/c-1/commit/ca521717f22f95410906dfead5ae0989c2a1b565)|logs(flatten): 12-16 09:24 롤러 2.0 N 1줄(2회차 통신 오류) + flatten_all(09:32) 완료 단계 4개 폴더, samples.csv.gz|23|
|09:46:36|yg-gulbi†|[9cd02b3](https://github.com/yg-gulbi/c-1/commit/9cd02b38b7b66f157452d1265073e9013ad7b30d)|logs(flatten): 12-16 09:32 flatten_all 2단계 끝점 재측정 중 사용자 중단, 남은 폴더 3개 + 해석|13|
|09:52:43|flypig341†|[1646b79](https://github.com/yg-gulbi/c-1/commit/1646b7915a9109b668f13b17f8a4d2e2b93b8525)|feat(rokey): launch the tamping node with the HMI launch|2|
|10:12:10|flypig341†|[bc9fa36](https://github.com/yg-gulbi/c-1/commit/bc9fa362ba384572bfb73a9ee4ae20d7c5e43518)|docs(flatten): force log of run 63 (HMI force frozen during stage 2)|1|
|10:12:12|flypig341†|[7e802f3](https://github.com/yg-gulbi/c-1/commit/7e802f349c19b2553542dfad0fa973ab5c6cb79e)|Merge remote-tracking branch 'origin/chan' into chan|—|
|10:18:00|flypig341†|[a736e9b](https://github.com/yg-gulbi/c-1/commit/a736e9b8c48e048bd7be1280b80608655cc6d084)|feat(hmi): fix flatten height exaggeration at 2x in both the 2D section and 3D map|2|
|10:18:38|ca5252†|[cc3b0bc](https://github.com/yg-gulbi/c-1/commit/cc3b0bcbffc9911827e43ee793881e4d6ffbf7d7)|fix(hmi,web): fixed 3x vertical scale on the 2D gravel section and web section|3|
|10:25:02|ca5252†|[205ac70](https://github.com/yg-gulbi/c-1/commit/205ac70506a8415ca0dc06835b653461ea27f633)|feat(hmi): tamping presses the sand model flat in 2D and 3D|2|
|10:25:19|ca5252†|[b8110fc](https://github.com/yg-gulbi/c-1/commit/b8110fc0ce3fbcdb93807c42bdfc97cc2c51b8a1)|feat(sim): fake sand surface for the flatten run; fix rviz_world int quaternion crash|2|
|10:34:08|yg-gulbi†|[d0866dd](https://github.com/yg-gulbi/c-1/commit/d0866dd58e2cd63f96fa4e1b2df6b1c030762754)|fix(flatten): 2차 통합본 — 양 끝 벽 간격, 계획 가정, 실패 결과 기록|8|
|10:37:17|flypig341†|[b5b5980](https://github.com/yg-gulbi/c-1/commit/b5b59804be01f0d5515814cc88c3b1a382aaec6c)|fix(tamp): lift straight up before returning the plate on any stop, press at 30 N|8|
|10:42:34|flypig341†|[df76ae1](https://github.com/yg-gulbi/c-1/commit/df76ae189f760550c552e563c458b3521a0c112d)|feat(inspect): add standalone roller test that rolls one block row twice|6|
|10:46:19|flypig341†|[2778657](https://github.com/yg-gulbi/c-1/commit/27786577532f121a262004c5bd1440d5de1663cb)|fix(common): call the real move_stop service so contact stops take effect|4|
|10:48:07|flypig341†|[6d6c9f5](https://github.com/yg-gulbi/c-1/commit/6d6c9f53bb00b6bef4371861a99152a565cb01b7)|docs(flatten): record the force offset at descent start and finish the run 63 force log|3|
|10:52:29|ca5252†|[9ba17bf](https://github.com/yg-gulbi/c-1/commit/9ba17bff916a26a4e414dfade2a73225a939f26f)|fix(hmi,sim): 2D section crash with fixed 3x scale on tall windows; start tamp node later in sim|3|
|10:53:20|flypig341†|[c5f2f7d](https://github.com/yg-gulbi/c-1/commit/c5f2f7d52f3ac26989982532d4c5b512fe0c9a6a)|docs(flatten): merge the noise notes into the run 63 force log|2|
|10:53:22|flypig341†|[4e016e7](https://github.com/yg-gulbi/c-1/commit/4e016e72de4cb0786c4787539d5e53f7bcdedd4c)|docs(flatten): finish the run 63 force log and add the descent-start noise analysis|1|
|10:55:51|YUCHAN1005†|[26b7cff](https://github.com/yg-gulbi/c-1/commit/26b7cff2ddb91c9017b0d18119dfa0db65bdfc50)|feat(inspect): 다짐판 누르기 3번 기본, 두드리기 시험 노드 tamp_tap 추가|6|
|11:00:08|flypig341†|[c0f2dc3](https://github.com/yg-gulbi/c-1/commit/c0f2dc328f545bfe41692beabb71e3b1ecec1b1f)|docs(tamp): record the 30 N tamping run|2|
|11:04:36|flypig341†|[e59e16d](https://github.com/yg-gulbi/c-1/commit/e59e16d816c2bda92add8673b3063f86ed41e053)|feat(tamp): switch tamping from pressing to the ycs tamp_tap tapping method|8|
|11:05:18|flypig341†|[9a0d291](https://github.com/yg-gulbi/c-1/commit/9a0d291506573d9406239a6440e2ea24a35661ca)|Merge remote-tracking branch 'origin/chan' into chan|—|
|11:12:26|yg-gulbi|[5991c98](https://github.com/yg-gulbi/c-1/commit/5991c9816da17a43e1a72f2f81ed16559876431e)|fix(flatten): 실측 벽 높이에 맞춰 운반량을 제한하고 높은 더미를 나눠 쓸도록 조정|6|
|11:12:28|flypig341†|[31fee41](https://github.com/yg-gulbi/c-1/commit/31fee41a23c6e726733b9c05905a4288261987d7)|feat(inspect): roll all three block rows once and record the first roller run|4|
|11:16:30|ca5252†|[cedaa4b](https://github.com/yg-gulbi/c-1/commit/cedaa4b7599f8d3b5222a6aefb75eadbaa1022a6)|fix(hmi): force guard no longer freezes; graph shows only live Doosan force|3|
|11:21:06|flypig341†|[dc6fb95](https://github.com/yg-gulbi/c-1/commit/dc6fb9536992a5875aa9a07e43cca4079b1df723)|Merge remote-tracking branch 'origin/chan' into chan|—|
|11:25:54|flypig341†|[abfc0ea](https://github.com/yg-gulbi/c-1/commit/abfc0ea54eac5a8604c50cf5a74f6fd63ff88ace)|feat(inspect): measure step height with the roller in the launch; carry at 150 mm/s|18|
|11:36:12|flypig341†|[045c07c](https://github.com/yg-gulbi/c-1/commit/045c07c08e3483bf0c7b02d867e3cca48abdfafc)|feat(motion): carry at 200 mm/s and go home at 60 deg/s; keep 150 beyond x 600|8|
|11:37:56|flypig341†|[b948046](https://github.com/yg-gulbi/c-1/commit/b948046df5506097322a27bc2641ae1cb51adfa6)|feat(flatten): raise probe retract to 60 mm/s and point moves to 100 mm/s|2|
|11:39:09|flypig341†|[11f21a4](https://github.com/yg-gulbi/c-1/commit/11f21a4eaeeafe22f5e5adf3a0b86c9153bb65c4)|feat(flatten): start probing 6 mm lower, following the last measured height|3|
|11:39:32|flypig341†|[293bf5c](https://github.com/yg-gulbi/c-1/commit/293bf5cdc6fe0656db4a179a571ef2bca571765a)|feat(flatten): lower the probe start by 5 mm instead of 6|3|
|11:39:37|yg-gulbi†|[1c03f85](https://github.com/yg-gulbi/c-1/commit/1c03f85a343b796bd41c6270f30a780b5e7cc504)|perf(flatten): 공중 이동 속도를 올리고 불필요한 이동 제거|4|
|11:47:30|ca5252†|[ee7c2d7](https://github.com/yg-gulbi/c-1/commit/ee7c2d7fd83ead996bdf9ceb75880bd5fb7fe818)|feat(hmi): roller in HMI 3D and RViz, tamper in RViz, flatten heights at 1x|13|
|11:48:11|flypig341†|[6330720](https://github.com/yg-gulbi/c-1/commit/63307207ed85bf749653d238295748a2a0f05cce)|feat(launch): add tamp_only to run just the tamping from the HMI|3|
|11:50:13|yg-gulbi†|[d41695e](https://github.com/yg-gulbi/c-1/commit/d41695ef702a806abf7118ef1363f9905e5077ac)|perf(flatten): 앞 점 높이 + 6 mm 에서 측정 하강 시작|4|
|11:55:05|ca5252†|[d530ed4](https://github.com/yg-gulbi/c-1/commit/d530ed4540a4fcf7a9fb9b8635525c1be6d2db01)|feat(hmi): roller step section like flatten (2D + 3D), step exaggeration 2x|6|
|11:56:59|ca5252†|[9fd11af](https://github.com/yg-gulbi/c-1/commit/9fd11af99eec4d9f9df273f9113ccce40fb593b1)|feat(web): roller step section on the dashboard, same as the HMI|3|
|12:07:18|flypig341†|[95420b1](https://github.com/yg-gulbi/c-1/commit/95420b14a0b3f2010150fe9a9ea61d031ae91949)|Merge remote-tracking branch 'origin/jhkzzinzzinmak' into chan|—|
|12:08:05|yg-gulbi†|[03489dc](https://github.com/yg-gulbi/c-1/commit/03489dcd1930ca75256470198c7950776eb135a2)|docs(flatten): 통합 안내에 2026-12-14판 대비 변경점 추가|1|
|12:11:19|flypig341†|[6931fa5](https://github.com/yg-gulbi/c-1/commit/6931fa53f8697bdcbfbcc35cda075857d83a3618)|feat(scraper): port part 1's final scraper plan into precise mode|6|
|12:13:19|yg-gulbi†|[cdd2337](https://github.com/yg-gulbi/c-1/commit/cdd23378f677a6d1a2a1bcc401e27f6a5b9a1ae6)|fix(flatten): 툴·TCP 전환 제거, 팀 고정 GripperDA_v1·Tool Weight 그대로 사용|12|
|12:36:49|flypig341†|[033b34e](https://github.com/yg-gulbi/c-1/commit/033b34e1736128dc9a36f4ff5729f3cd85205959)|fix(scraper): shift the lower walkway scraping line by +2 mm in y|2|
|12:42:45|flypig341†|[96ee0b1](https://github.com/yg-gulbi/c-1/commit/96ee0b1d6f387b0e9ecf15bcbe31140a76553bae)|fix(scraper): release the scraper 5 mm above the pick height instead of 10|2|
|12:45:35|flypig341†|[c59bd9c](https://github.com/yg-gulbi/c-1/commit/c59bd9c41a213e87aba892f08500fa9bbdce1d68)|fix(tamp): shift the lower walkway tamping line by +2 mm in y|2|
|12:49:23|flypig341†|[178d305](https://github.com/yg-gulbi/c-1/commit/178d30593116cee19af844d83c6124c19a04f827)|fix(tamp): lift 70 mm higher before returning the plate so it clears the roller|4|
|12:53:07|yg-gulbi†|[cb2de55](https://github.com/yg-gulbi/c-1/commit/cb2de554492a546482d5d1f6f4ccb0df4e497eaf)|fix(flatten): 쓸기 끝 더미가 벽보다 높아지지 않게, 나쁜 계획에 갇히지 않게|6|
|12:55:15|ca5252†|[679a243](https://github.com/yg-gulbi/c-1/commit/679a243508828132ed763de0175c7972568de9c5)|fix(hmi): drop joint angle stop, raise joint torque stop to 60 Nm|2|
|13:39:18|flypig341†|[492ddc9](https://github.com/yg-gulbi/c-1/commit/492ddc983946f494241c32f92299543ab1cc232d)|fix(place): retry the third block toward +Y once when it lands on the wall|2|
|14:01:06|flypig341†|[c1ecaf1](https://github.com/yg-gulbi/c-1/commit/c1ecaf16f875c3916a1f4b8854142d827bdd286d)|Merge remote-tracking branch 'origin/chan' into chan|—|
|14:03:55|yg-gulbi†|[4ce0680](https://github.com/yg-gulbi/c-1/commit/4ce06803f0eb0410766bdeb8ebb603c6b0199c54)|logs(flatten): 12-16 10:36 스크래퍼 쓸기 30 N 정지, 11:53 쓸기 8번 완료 후 재측정 중단 + 해석|34|
|14:38:38|flypig341†|[1014c70](https://github.com/yg-gulbi/c-1/commit/1014c708118fb6f741accc87e316464cd2c436d7)|fix(place): shift row 4 in y as well when a block lands on the wall|2|
|14:40:28|flypig341†|[cd2d8dd](https://github.com/yg-gulbi/c-1/commit/cd2d8ddab61c6e723732e5957b945c5085cf7182)|fix(place): keep x fixed when retrying row 4|2|
|14:58:53|flypig341†|[d9e6d21](https://github.com/yg-gulbi/c-1/commit/d9e6d21ba4773370adeb395479a15ddd6c4a5a38)|feat(inspect): number cells 1 to 24 across both walkways and keep the first walkway's results on screen|8|
|14:58:54|flypig341†|[cbf1208](https://github.com/yg-gulbi/c-1/commit/cbf12085b8576dd020a7f25669905f44ea2d74ae)|fix(place): push row 4 with 25 N so blocks seat past trapped stones|3|
|15:00:48|flypig341†|[dcdb82e](https://github.com/yg-gulbi/c-1/commit/dcdb82eb758c1cb63053c298dd7c4691a210d8a0)|feat(launch): add row4_only to place just the fourth row|3|
|15:07:16|flypig341†|[d5b542d](https://github.com/yg-gulbi/c-1/commit/d5b542dd509f64fbee737ef8104f543736c6cb14)|feat(place): slide the last row 4 block toward +Y while still held|2|
|15:09:16|flypig341†|[081f76f](https://github.com/yg-gulbi/c-1/commit/081f76ffd667c0828663d7f4bd6b12e431e656fb)|feat(place): slide the third block toward +Y while held in every row|2|
|15:15:07|flypig341†|[f961ead](https://github.com/yg-gulbi/c-1/commit/f961eadf749fdf85827198d9624e4f905a4dc51b)|feat(place): press row 4 blocks down after pushing them in|2|
|15:30:03|flypig341†|[e08ea1b](https://github.com/yg-gulbi/c-1/commit/e08ea1bc4f4ff5ad54df098ab35d95d07c4da90b)|chore(launch): remove the row4_only test option; record the row 4 results|3|
|15:30:03|flypig341†|[5940e0c](https://github.com/yg-gulbi/c-1/commit/5940e0c45a59e7772ff8d8e827edf66aacd59eef)|Merge remote-tracking branch 'origin/main' into chan|—|
|17:00:50|yg-gulbi†|[c788a40](https://github.com/yg-gulbi/c-1/commit/c788a40120a678248f4e88383e5c7606bfa5689e)|feat(flatten): 쓸기 계획 탐색을 담금질로 (flat_robust_search, 기본 anneal)|11|
|17:02:59|ca5252†|[cb397fd](https://github.com/yg-gulbi/c-1/commit/cb397fdf8ecae327c5b8b7428d64425e8e912212)|fix(hmi): show planned sweep total in flat section title|2|
|17:03:23|ca5252|[45a0723](https://github.com/yg-gulbi/c-1/commit/45a0723c54c737b269de137ef6ebe7d2b04ac574)|Merge remote-tracking branch 'origin/jhkzzinzzinmak' into jhkzzinmak|—|
|17:52:31|yg-gulbi†|[6628c97](https://github.com/yg-gulbi/c-1/commit/6628c97d1db059be8657341973b7580b09e331ee)|feat(flatten): 쓸기 계획 방법을 local·anneal·rl 중에서 고름|12|
|18:33:07|flypig341†|[b6e4367](https://github.com/yg-gulbi/c-1/commit/b6e43676ea9b1d29c9cd523e9c3bfe4f04478bcf)|feat(place): push every block toward +Y while held, press every row, and detect curb hits earlier|3|
|18:44:59|yg-gulbi†|[ec2920f](https://github.com/yg-gulbi/c-1/commit/ec2920fd17dd7b5adb3d0ca95340852a7d8556b7)|logs(flatten): 12-16 18:40~18:42 스크래퍼 평탄화 시작 실패 3회 + 해석|7|
|18:45:17|yg-gulbi†|[2eec1e4](https://github.com/yg-gulbi/c-1/commit/2eec1e43f067a721cda9a935c0854983bd4e134b)|logs(flatten): 12-16 18:42 스크래퍼 평탄화 진행 중 중간본 + 해석|6|
|18:59:00|yg-gulbi†|[d16a849](https://github.com/yg-gulbi/c-1/commit/d16a84910309ec47e4d50a118324199140552e66)|fix(flatten): 공중에서 천천히 변한 힘을 모래에 닿음으로 보던 것을 막음|4|
|19:02:36|yg-gulbi†|[e599b50](https://github.com/yg-gulbi/c-1/commit/e599b509246b3eae665419d967d63553b6e6ecb5)|fix(flatten): 스크래퍼 평탄화 줄 y −119.5 → −118.5 (+1 mm)|1|
|19:05:17|yg-gulbi†|[2ce046e](https://github.com/yg-gulbi/c-1/commit/2ce046ebde4b8b0faabb26b720a1fd9e148a6125)|feat(flatten): 기본을 Enter 없이 끝까지 실행으로 (interactive 기본 false)|3|
|20:04:41|yg-gulbi†|[fec354a](https://github.com/yg-gulbi/c-1/commit/fec354a677e38db7ce6688740bf1c581772546c1)|feat(flatten): 쓸 때만 양 끝을 벽 쪽으로 1 mm 더 (653 / 361)|4|
|20:08:07|yg-gulbi†|[4aaf831](https://github.com/yg-gulbi/c-1/commit/4aaf831ff16c28d02ad4282fd4c13eac26072c93)|logs(flatten): 12-16 쓸기 계획 rl·anneal·local 전후 30점 비교, 18:42 중간본을 완성본으로 교체|89|
