"""V5 TCP 로 평탄화 경로 IK 를 오프라인으로 계산 (URDF 기구학, 로봇·제어기 안 씀). 2026-12-14
검증: 20261213_112703_ikin_check (제어기 motion/ikin, TCP FLAT PLATE 453.5) 의 관절값을 FK 해 목표 자세와 비교."""
import json, sys, time, math
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, '/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/ws_cobot1/src/paving_flatten')
from paving_flatten.core import _M0609, _rpy
LOG = open('run.log', 'a')
def L(s): print(s); LOG.write(s + '\n'); LOG.flush()

def fk(q_deg, tcp_mm):
    T = np.eye(4)
    for (xyz, rpy), qi in zip(_M0609, np.radians(q_deg)):
        A = np.eye(4); A[:3, :3], A[:3, 3] = _rpy(*rpy), xyz; T = T @ A
        R = np.eye(4); R[:3, :3] = _rpy(0, 0, qi); T = T @ R
    p = T[:3, :3] @ np.array([0, 0, tcp_mm / 1000.0]) + T[:3, 3]
    return p * 1000.0, T[:3, :3]

def rz(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def ry(a): c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def zyz(a, b, c): return rz(math.radians(a)) @ ry(math.radians(b)) @ rz(math.radians(c))

L(f'start {time.strftime("%F %T")}')
old = json.load(open('../20261213_112703_ikin_check/summary.json'))
ori_old = old['ori']
d = []
for r in old['res']:
    p, R = fk(r['q'], 453.5)
    d.append((r['x'], r['z'], p, np.degrees(np.arccos(np.clip((np.trace(R.T @ zyz(*ori_old)) - 1) / 2, -1, 1)))))
off = np.mean([np.array([x, -121.5, z]) - p for x, z, p, _ in d], axis=0)
err = max(np.linalg.norm(np.array([x, -121.5, z]) - (p + off)) for x, z, p, _ in d)
L(f'검증 {len(d)}점: URDF→BASE 원점 차 {off.round(3)} mm, 맞춘 뒤 위치 오차 최대 {err:.3f} mm, 자세 오차 최대 {max(a for *_, a in d):.3f} deg')

TCP = 267.3
ORI = (171.80, 179.02, 82.32)
def solve(target, ori, seed):
    Rt = zyz(*ori)
    def f(q):
        p, R = fk(q, TCP); e = R.T @ Rt
        return np.concatenate([(p + off - target), 100.0 * np.array([e[2, 1] - e[1, 2], e[0, 2] - e[2, 0], e[1, 0] - e[0, 1]]) / 2])
    s = least_squares(f, seed, xtol=1e-12, ftol=1e-12)
    return s.x, float(np.max(np.abs(f(s.x))))

seed = np.array(old['res'][0]['q']); seed[5] -= 90.0
out = []
pts = [('travel', x, -121.5, 130.0) for x in (660, 620, 572.2)] + [('travel_pick', 572.2, -220.0, 130.0), ('pick', 572.2, -220.0, 15.5),
       ('roller_pick', 508.2, -201.0, 16.0 + 307.3 - TCP)]
pts += [('path', x, -121.5, z) for z in (21.2, 10.2) for x in range(665, 350, -5)]
for name, x, y, z in pts:
    q, res = solve(np.array([x, y, z]), ORI, seed)
    seed = q
    out.append(dict(name=name, x=x, y=y, z=z, q=[round(float(v), 2) for v in q], res=round(res, 4)))
for z in (21.2, 10.2):
    rows = [o for o in out if o['name'] == 'path' and o['z'] == z]
    q3 = [(o['x'], o['q'][2]) for o in rows]
    cross = [(a[0], b[0]) for a, b in zip(q3, q3[1:]) if (a[1] - 57.6) * (b[1] - 57.6) <= 0]
    xs = [o['x'] for o in rows]; qs = np.array([o['q'] for o in rows])
    L(f'z {z}: x {xs[0]}~{xs[-1]} 잔차 최대 {max(o["res"] for o in rows):.4f}, q2 {qs[:,1].min():.1f}~{qs[:,1].max():.1f}, '
      f'q3 {qs[:,2].min():.1f}~{qs[:,2].max():.1f}, q5 {qs[:,4].min():.1f}~{qs[:,4].max():.1f}, q3=57.6 지나는 x 구간 {cross}')
    L(f'   q3 at x 665/658/620/360: ' + ', '.join(f'{o["x"]}:{o["q"][2]}' for o in rows if o['x'] in (665, 660, 620, 360, 355)))
for o in out:
    if o['name'] != 'path': L(f"{o['name']} ({o['x']}, {o['y']}, {o['z']}): q {o['q']} 잔차 {o['res']}")
json.dump(dict(tcp=TCP, ori=ORI, urdf_offset=off.tolist(), out=out), open('summary.json', 'w'), indent=1)
L(f'end {time.strftime("%F %T")}')
