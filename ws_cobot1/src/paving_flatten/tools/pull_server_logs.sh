#!/usr/bin/env bash
# 서버 PC 의 평탄화 로그를 이 PC 로 가져온다 (2026-12-13). 서버에서는 커밋하지 않고, 가져온 뒤 이 PC 에서 정리·푸시한다.
# 사용: tools/pull_server_logs.sh <사용자@서버IP> <서버의 logs/flatten 절대경로>
#   예: tools/pull_server_logs.sh rokey@172.24.0.136 /home/rokey/c1_flatten/logs/flatten
# 기록: logs/flatten/<시각>_pull/run.log (가져온 새 폴더 목록)
set -euo pipefail
SERVER=${1:?사용자@서버IP}; SRC=${2:?서버 logs/flatten 경로}
REPO=$(cd "$(dirname "$0")/../../../.." && pwd); DST=$REPO/logs/flatten
mkdir -p "$DST"; LOG=$DST/$(date +%Y%m%d_%H%M%S)_pull; mkdir -p "$LOG"
{
  echo "start $(date -Iseconds) server=$SERVER src=$SRC dst=$DST"
  ls "$DST" > "$LOG/before.txt"
  rsync -a --info=stats1 "$SERVER:$SRC/" "$DST/"
  ls "$DST" > "$LOG/after.txt"
  echo "new folders:"; comm -13 "$LOG/before.txt" "$LOG/after.txt" | grep -v "_pull$" || true
  echo "end $(date -Iseconds)"
} 2>&1 | tee "$LOG/run.log"
