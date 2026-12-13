"""read_data_rt / check_motion 응답 시간 측정 (2026-12-13, 끊김 원인 규명). 읽기 전용 서비스만 부른다.
대기 제한 timeout(기본 5 s)을 길게 줘서 '늦게 오는 응답'과 '안 오는 응답'을 구분한다. 결과: rt_latency.csv, rt_latency.txt"""
import sys, time, csv, statistics as st, datetime
import rclpy
from rclpy.node import Node
from dsr_msgs2.srv import ReadDataRt, CheckMotion
N = int(sys.argv[1]) if len(sys.argv) > 1 else 300
TO = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
rclpy.init(); n = Node('gap_latency_probe')
pre = '/dsr01/dsr_controller2'
cli = {'rt': n.create_client(ReadDataRt, f'{pre}/realtime/read_data_rt'), 'cm': n.create_client(CheckMotion, f'{pre}/motion/check_motion')}
req = {'rt': ReadDataRt.Request(), 'cm': CheckMotion.Request()}
log = open('rt_latency.txt', 'w')
def p(s): print(s); log.write(s + '\n'); log.flush()
p(f'start {datetime.datetime.now().isoformat()} N={N} timeout={TO}')
for k, c in cli.items():
    if not c.wait_for_service(timeout_sec=10): p(f'{k} 서비스 없음'); sys.exit(1)
rows = []
t0 = time.monotonic()
for i in range(N):
    for k in ('rt', 'cm'):   # 측정 루프와 같은 순서로 번갈아 부름
        a = time.monotonic(); fut = cli[k].call_async(req[k])
        rclpy.spin_until_future_complete(n, fut, timeout_sec=TO)
        d = time.monotonic() - a; ok = fut.done() and fut.result() is not None
        if not ok: fut.cancel()
        rows.append((round(a - t0, 4), k, round(d, 4), int(ok)))
with open('rt_latency.csv', 'w') as f:
    w = csv.writer(f); w.writerow(['t', 'srv', 'latency_s', 'ok']); w.writerows(rows)
for k in ('rt', 'cm'):
    L = [r[2] for r in rows if r[1] == k and r[3]]; bad = sum(1 for r in rows if r[1] == k and not r[3])
    L.sort(); q = lambda x: L[min(len(L) - 1, int(x * len(L)))]
    p(f"{k}: n {len(L)} 실패 {bad} | 중앙 {1000*st.median(L):.0f} ms p90 {1000*q(.9):.0f} p99 {1000*q(.99):.0f} 최대 {1000*L[-1]:.0f} ms | >0.1 s {sum(x>0.1 for x in L)} >0.5 s {sum(x>0.5 for x in L)} >1 s {sum(x>1 for x in L)}")
p(f'end {datetime.datetime.now().isoformat()}')
