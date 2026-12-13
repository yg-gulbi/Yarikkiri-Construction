# 파트1 평탄화 실행 로그 (로그 전용 브랜치)

- 내용: `logs/flatten/<실행 ID>/` (run.json, events.log, samples.csv, summary.json, 해석 파일)
- 코드·문서는 `feat/part1-flatten`에 있다. 이 브랜치는 코드가 없고 **main 에 합치지 않는다** (AGENTS.md: 실행 로그는 작업 브랜치에 커밋하지 않음).
- 문서(`docs/parts/flatten/`)에 적힌 실행 ID로 원본을 찾는다.
- 갱신: 작업 저장소에서
  ```
  git worktree add <임시경로> logs/part1-flatten
  rsync -a logs/flatten/ <임시경로>/logs/flatten/
  cd <임시경로> && git add -A && git commit -m "logs(flatten): <날짜> 실행 로그" && git push
  ```
