#!/usr/bin/env bash
# 이 PC 의 logs/flatten 을 로그 전용 브랜치 logs/part1-flatten 에 올린다 (2026-12-13). 작업 브랜치·작업 트리는 건드리지 않는다.
# 사용: tools/push_logs_branch.sh ["메시지"]
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../../../.." && pwd); cd "$REPO"
WT=$(mktemp -d)/logs_wt; MSG=${1:-"logs(flatten): $(date +%Y-%m-%d) 실행 로그"}
git fetch -q origin logs/part1-flatten
git worktree add -q "$WT" logs/part1-flatten
trap 'git -C "$REPO" worktree remove --force "$WT"' EXIT
git -C "$WT" pull -q --ff-only origin logs/part1-flatten
rsync -a logs/flatten/ "$WT/logs/flatten/"
[ -f AGENTS.md ] && cp AGENTS.md CLAUDE.md "$WT/" 2>/dev/null || true
cd "$WT"; git add -A
if git diff --cached --quiet; then echo "새 로그 없음"; exit 0; fi
git commit -q -m "$MSG"; git push -q origin logs/part1-flatten
echo "올림: $(git log --oneline -1)"
echo "로컬 $(find "$REPO/logs/flatten" -type f | wc -l) / 브랜치 $(git ls-tree -r --name-only HEAD | grep -c '^logs/flatten/') 파일"
