"""롤러 TCP 에서만 (620,-119.5,130) 이동이 ~1 mm 모자라게 멈추는 현상: 그 자세가 팔이 펴진(특이점 근처) 자세인지 오프라인 IK 로 확인. 2026-12-15"""
import json, math, time, sys
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, '/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/ws_cobot1/src/paving_flatten')
from paving_flatten.core import _M0609, _rpy
LOG = open('run.log', 'w')
def L(s): print(s); LOG.write(s + '\n'); LOG.flush()
def fk(q_deg, tcp):
    T = np.eye(4)
    for (xyz, rpy), qi in zip(_M0609, np.radians(q_deg)):
        A = np.eye(4); A[:3, :3], A[:3, 3] = _rpy(*rpy), xyz; T = T @ A
        R = np.eye(4); R[:3, :3] = _rpy(0, 0, qi); T = T @ R
    return (T[:3, :3] @ np.array([0, 0, tcp / 1000.0]) + T[:3, 3]) * 1000.0, T[:3, :3]
def rz(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def ry(a): c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def zyz(a, b, c): return rz(math.radians(a)) @ ry(math.radians(b)) @ rz(math.radians(c))
s = json.load(open('../20261214_v5_ik/summary.json')); off = np.array(s['urdf_offset']); ORI = (171.80, 179.02, 82.32)
seed = np.array([o for o in s['out'] if o['name'] == 'travel' and o['x'] == 620][0]['q'])
def solve(t, tcp, seed):
    Rt = zyz(*ORI)
    def f(q):
        p, R = fk(q, tcp); e = R.T @ Rt
        return np.concatenate([p + off - t, 100 * np.array([e[2, 1] - e[1, 2], e[0, 2] - e[2, 0], e[1, 0] - e[0, 1]]) / 2])
    r = least_squares(f, seed, xtol=1e-12, ftol=1e-12); return r.x, float(np.max(np.abs(f(r.x))))
def manip(q, tcp):   # 위치 자코비안 최소 특이값 (mm/deg) — 작을수록 특이점에 가까움
    J = np.zeros((3, 6)); p0, _ = fk(q, tcp)
    for i in range(6):
        dq = np.array(q, float); dq[i] += 1e-3; J[:, i] = (fk(dq, tcp)[0] - p0) / 1e-3
    return float(np.linalg.svd(J, compute_uv=False)[-1])
L(f'start {time.strftime("%F %T")}')
for name, tcp in (('스크래퍼 F1_V5_TCP', 275.3), ('롤러 F1_ROLL_TCP', 315.3)):
    for t in ((620, -119.5, 130.0), (620, -119.5, 31.2), (508.2, -201.0, 130.0)):
        q, res = solve(np.array(t, float), tcp, seed)
        L(f'{name} {t}: q {np.round(q, 2).tolist()}  잔차 {res:.4f}  q3 {q[2]:.1f}°  q5 {q[4]:.1f}°  최소 특이값 {manip(q, tcp):.3f} mm/deg')
L(f'end {time.strftime("%F %T")}')
