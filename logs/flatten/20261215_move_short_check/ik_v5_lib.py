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


