#!/bin/bash
# run_all.sh 가 띄운 것만 끈다. 프로세스 그룹(setsid)째로 꺼서 ros2 run 안쪽 파이썬도 남지 않게 한다.
cd "$(dirname "$0")"
[ -f logs/pids ] && while read pid name; do kill -INT -- -$pid 2>/dev/null || kill -INT $pid 2>/dev/null; echo "끔: $name ($pid)"; done < logs/pids
sleep 3
[ -f logs/pids ] && while read pid name; do (kill -0 -- -$pid 2>/dev/null || kill -0 $pid 2>/dev/null) && { kill -- -$pid 2>/dev/null || kill $pid; echo "강제 종료: $name"; }; done < logs/pids
docker rm -f dsr01_emulator >/dev/null 2>&1 && echo "에뮬레이터 컨테이너 정리"
: > logs/pids
