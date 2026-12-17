# V5 평탄화에서 쓸기 시간과 공중 이동 시간의 차이
2026-12-16 · 이전 실기 및 5991c98 오프라인 비교 · 실기 단축 미확인

[기존 계획 점수](https://github.com/yg-gulbi/c-1/blob/5991c98/ws_cobot1/src/paving_flatten/paving_flatten/plan_sweep.py#L221-L234)는 다음 출발점으로 옮기는 수평 거리를 따로 계산하지 않는다. 기존 실기 20261214_204853_scr_flatten의 10회 쓸기 전체 22분 26초 중 전후 측정이 15분 50초다. 이 실험의 최초 30점을 현 계획기에 넣어 얻은 별도의 20회 계획에서 영향 범위가 겹치지 않는 쓸기의 순서를 조정하자 19번의 수평 이동 합이 1736에서 1286 mm로 줄었다. 약 9.2초 절감은 이상 속도 모델로 계산한 값이다. 실기 표면과 넘침, 힘 측정의 차이는 확인되지 않았다.

[검증 기록](/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/해석.md) · [로그](/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/logs/flatten/20261216_111702_timing_mOWfa3/review.log)
