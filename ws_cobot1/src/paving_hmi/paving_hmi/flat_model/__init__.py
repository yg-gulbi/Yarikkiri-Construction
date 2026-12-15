"""평탄화 계산 (HMI 자갈 단면·높이 지도, task_sim 정밀 흉내 공용).

12-15 사용자: "v2 에서 30점 쓰는 v2 평탄화도 가져왔어야지".
  예전(12-14)에는 파트1 태그 flatten-v2-integration 의 plan_sweep·sweep_model 복사본(27점)이었다.
  지금은 chan 의 paving_scraper/flat_plan.py (jhk 3aacb78, 파트1 feat/part1-flatten-v2-scraper-integration 그대로, 30점)를
  **직접 불러 쓴다** (복사본 없음 → 평탄화 노드와 HMI 계산이 항상 같음). 이 폴더는 예전 import 경로를 유지하는 얇은 입구.
설정 PARAMS = flat_plan.flat_config(스터드 z 6.2): 평탄화 노드 정밀 모드와 같은 값 (V5 실기, 30점, 날 끌림 0 mm, 끝 여유 10 mm).
  z 기준은 FLAT PLATE 날 끝 (스터드 6.2). 실제 scraper_node 는 인도마다 GripperDA_v1 기준 로봇 z 로 floor_z 를 채운다.
"""
from paving_scraper.flat_plan import (PLAN_DEFAULTS, WALL_X, build_sweeps, flat_config, grid, load_cap,  # noqa: F401
                                      probe_xs, simulate, trap_mean)

PARAMS = flat_config(6.2)

