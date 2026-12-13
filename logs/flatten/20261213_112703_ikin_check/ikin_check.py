"""스크래퍼 쥔 자세(FLAT PLATE)로 x 를 따라 IK 만 계산 (로봇을 움직이지 않음). 결과: logs/flatten/<ts>_ikin_check/"""
import json, os, sys, time, datetime
import rclpy
from rclpy.node import Node
from dsr_msgs2.srv import Ikin, GetCurrentTcp, GetCurrentSolutionSpace, GetCurrentPosj
P = '/dsr01/dsr_controller2/'
ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
out = os.path.expanduser(f'~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/{ts}_ikin_check')
os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, 'events.log'), 'w')
def L(m):
    line = f'{datetime.datetime.now().isoformat(timespec="milliseconds")} {m}'
    print(line); log.write(line + '\n'); log.flush()
rclpy.init(); n = Node('ikin_check')
CL = {}
def call(srv, typ, req, t=20.0):
    if srv not in CL:
        CL[srv] = n.create_client(typ, P + srv)
        if not CL[srv].wait_for_service(timeout_sec=60.0): return None
    f = CL[srv].call_async(req); rclpy.spin_until_future_complete(n, f, timeout_sec=t); return f.result()
L('start: IK only, no motion')
tcp = call('tcp/get_current_tcp', GetCurrentTcp, GetCurrentTcp.Request()); L(f'tcp {tcp and tcp.info!r}')
ss = call('aux_control/get_current_solution_space', GetCurrentSolutionSpace, GetCurrentSolutionSpace.Request()); L(f'sol_space {ss and ss.sol_space}')
q = call('aux_control/get_current_posj', GetCurrentPosj, GetCurrentPosj.Request()); L(f'posj {q and list(q.pos)}')
sol = ss.sol_space if ss else 2
ori = [171.80, 179.02, 172.32]
res = []
for z in (21.2, 10.2):
    for x in list(range(665, 355, -5)):
        r = call('motion/ikin', Ikin, Ikin.Request(pos=[float(x), -121.5, z, *ori], sol_space=sol, ref=0))
        qq = list(r.conv_posj) if r else None
        ok = bool(r and r.success)
        res.append({'x': x, 'z': z, 'ok': ok, 'q': qq})
        L(f'x {x} z {z}: ok={ok} q={[round(v, 2) for v in qq] if qq else None}')
json.dump({'tcp': tcp and tcp.info, 'sol_space': sol, 'ori': ori, 'y': -121.5, 'res': res}, open(os.path.join(out, 'summary.json'), 'w'), indent=1)
L('end'); n.destroy_node(); rclpy.shutdown()
