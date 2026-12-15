#!/bin/bash
# 높이 지도 측정: 롤러 3줄 → (세 줄 모두 끝나고 반납됐을 때만) 스크래퍼 끝점. 서버 PC 에서, ROS 환경을 source 한 터미널에서 실행 (2026-12-15)
#   bash measure_map.sh
# 도구마다 시작점에서 Enter 확인을 한 번씩 받는다. scraper_pick 은 실패해도 종료 코드가 0 일 수 있어 로그(run.json, summary.json)로 확인한다.
START_Y=-118.5
ROLL="-p mode:=roll -p lanes:=[0.0,22.0,-22.0] -p x_end:=395.0 -p repeat:=1 -p force_n:=1.5 -p force_mode:=rel -p floor_z:=6.2 -p floor_margin:=-0.5 -p sink_mm:=8.0 -p lift_mm:=8.0"
SURF="-p xs:=[652.0,635.0,615.0,595.0,560.0,380.0,361.0] -p floor_z:=6.2"
N_LANES=3
N_POINTS=7   # 560 만 롤러 길과 겹침 (두 도구 높이 차이 맞춤용, 빼면 안 됨)
LOG_ROOT=${LOG_ROOT:-$HOME/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten}

T0=$(date +%Y%m%d_%H%M%S)
mkdir -p "$LOG_ROOT"
LOG="$LOG_ROOT/${T0}_measure_map.log"
say() { echo "$(date -Is) $*" | tee -a "$LOG"; }

# check <시작 시각> <접미사> <목록 이름> <개수>: 그 뒤에 생긴 로그가 모두 정상인지. 측정 폴더 경로를 출력
check() {
python3 - "$LOG_ROOT" "$@" <<'PY'
import json, os, sys
root, t0, suffix, key, n = sys.argv[1:]
def newest(s):
    ds = sorted(d for d in os.listdir(root) if d.endswith(s) and d[:15] >= t0)
    if not ds:
        sys.exit(f'로그 폴더 없음 (*{s})')
    return os.path.join(root, ds[-1])
def load(d, f):
    try:
        with open(os.path.join(d, f), encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        sys.exit(f'{d}/{f} 읽기 실패: {e}')
for s in ('_scr_flatten', suffix):
    d = newest(s)
    r = load(d, 'run.json').get('result')
    if r != 'ok':
        sys.exit(f'{os.path.basename(d)} 결과 {r}')
rows = load(d, 'summary.json').get(key) or []
bad = [f"줄 {r.get('lane')} {r.get('stop')}" for r in rows if key == 'rows' and r.get('stop') != 'done']
if bad or len(rows) != int(n):
    sys.exit(f'{os.path.basename(d)}: {len(rows)}/{n}개, 실패 {bad}')
print(d)
PY
}

say "시작. START_Y $START_Y | ROLL $ROLL | SURF $SURF"
say "1/2 롤러 $N_LANES줄"
t=$(date +%Y%m%d_%H%M%S)
ros2 run paving_flatten scraper_pick --ros-args -p tool:=roller -p action:=roll -p roller_start_x:=570.0 \
  -p start_y:=$START_Y -p start_z:=40.0 -p roll_args:="$ROLL"
roll=$(check "$t" _s05_roll rows $N_LANES 2>&1) || { say "중단: 롤러 실패 → 스크래퍼 안 함. $roll"; exit 1; }
say "롤러 정상: $roll"

say "2/2 스크래퍼 $N_POINTS점"
t=$(date +%Y%m%d_%H%M%S)
ros2 run paving_flatten scraper_pick --ros-args -p tool:=scraper -p action:=surface \
  -p start_y:=$START_Y -p start_z:=26.2 -p surface_args:="$SURF"
surf=$(check "$t" _s04_surf points $N_POINTS 2>&1) || { say "중단: 스크래퍼 실패. $surf"; exit 1; }
say "끝. 롤러 $roll | 스크래퍼 $surf"
