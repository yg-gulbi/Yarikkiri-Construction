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

## 프로젝트 규칙 파일 (AGENTS.md, CLAUDE.md)
- 팀 .gitignore 가 "로컬 도구 설정"으로 제외한 파일이라 feat/main 에는 넣지 않고 이 브랜치에만 둔다.
- 다른 PC에서 받기 (feat 브랜치를 받은 폴더에서):
  ```
  git fetch origin && git show origin/logs/part1-flatten:AGENTS.md > AGENTS.md && git show origin/logs/part1-flatten:CLAUDE.md > CLAUDE.md
  ```
