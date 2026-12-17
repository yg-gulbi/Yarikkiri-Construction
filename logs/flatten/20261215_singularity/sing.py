"""롤러 시작점·이동 높이의 특이점 여유 계산 (M0609 URDF 치수, 자세 고정, 2026-12-15).
실기 관절 각도 (20261215_085533, z 31.2) 에서 출발해 1 mm 씩 수치 역기구학. 두산의 영역 문턱은 모름 → 각도와 최소 특이값만 본다."""
import sys, numpy as np
sys.path.insert(0, 'ws_cobot1/src/paving_flatten')
from paving_flatten.core import _M0609, _rpy
print('start', __import__('datetime').datetime.now().isoformat(timespec='seconds'))
L = 0.3153
def fk(q):
    T = np.eye(4); ax = []; o = []
    for (xyz, rpy), qi in zip(_M0609, q):
        A = np.eye(4); A[:3,:3] = _rpy(*rpy); A[:3,3] = xyz; T = T @ A
        o.append(T[:3,3].copy()); ax.append(T[:3,2].copy())
        R = np.eye(4); R[:3,:3] = _rpy(0,0,qi); T = T @ R
    p = T[:3,:3] @ np.array([0,0,L]) + T[:3,3]
    J = np.zeros((6,6))
    for i in range(6): J[:3,i] = np.cross(ax[i], p-o[i]); J[3:,i] = ax[i]
    return p, T[:3,:3], J, np.linalg.norm(o[4]-o[1])
q0 = np.radians([-11.229, 41.565, 44.336, 0.245, 95.078, -101.078]); p0, R0, _, _ = fk(q0)
print('FK 확인 (로그 620.0 -119.5 31.2):', np.round(p0*1000,1))
B = np.array([620.0,-119.5,31.2])/1000
def ik(q, p_t):
    for _ in range(60):
        p, R, J, _ = fk(q); E = R0 @ R.T
        e = np.r_[p_t-p, 0.5*np.array([E[2,1]-E[1,2], E[0,2]-E[2,0], E[1,0]-E[0,1]])]
        if np.linalg.norm(e) < 1e-7: return q
        q = q + np.linalg.solve(J.T@J + 1e-9*np.eye(6), J.T@e)
    return None
def path(q, a, b):
    n = max(1, int(np.linalg.norm(np.subtract(b,a)))); 
    for k in range(1, n+1):
        q = ik(q, p0 + (np.add(a, np.subtract(b,a)*k/n)/1000 - B))
        if q is None: return None, k
    return q, n
def show(x,y,z):
    q, _ = path(q0, (620,-119.5,31.2), (620,-119.5,14.3)); q, n = path(q,(620,-119.5,14.3),(x,y,14.3))
    if q is not None: q, n = path(q,(x,y,14.3),(x,y,z))
    if q is None: print(f'{x:6.0f} {y:7.1f} {z:6.1f}  해 없음'); return
    _,_,J,w = fk(q); s = np.linalg.svd(J[:3,:] if False else J)[1]
    print(f'{x:6.0f} {y:7.1f} {z:6.1f}  q3 {np.degrees(q[2]):6.1f}  q5 {np.degrees(q[4]):6.1f}  어깨~손목 {w*1000:5.0f}/779 mm  최소특이값 {s[-1]:.3f}')
for z in (14.3,31.2,51,80,100,110,120,125,130,135,140): show(620,-119.5,z)
print('굴리기 구간 z 14.3'); [show(x,-119.5,14.3) for x in (630,600,550,500,450,420,385)]
print('이동 높이 130'); [show(x,-119.5-(620-x)*0.729,130) for x in (620,610,600,590,580,560,540,508.2)]
