"""고정 툴·TCP 로 공구 끝(스크래퍼 날 끝·롤러 바퀴 바닥) 좌표 쓰기 (2026-12-15).

컨트롤러의 툴 무게·TCP 선택은 바꾸지 않는다 (사용자 결정: 바꾸면 좌표 해석이 바뀌어 위험하고, 수동↔자동 모드 전환으로 통신이 끊길 수 있음).
팀 고정값 Tool Weight · GripperDA_v1 을 그대로 두고, 로봇과 주고받는 자세만 여기서 공구 끝 기준으로 바꾼다.

  자세 = [x, y, z, A, B, C] (mm, deg), 두산 ZYZ: R = Rz(A)·Ry(B)·Rz(C). 공구 축 = R 의 3번째 열.
  공구 끝 = TCP + d·공구 축,  d = (플랜지 → 공구 끝, 실측) − (플랜지 → 고정 TCP, 펜던트 Z 280)
  예: 롤러 315.3 − 280 = 35.3, 스크래퍼 V5 275.3 − 280 = −4.7

두산 trans(pos, delta, DR_TOOL) 가 같은 계산이지만 이 드라이버(ws_dsr dsr_controller2.cpp trans_cb)는 요청값을 복사하지 않아 못 쓴다.
get_current_tool_flange_posx 도 플랜지가 아니라 TCP 자세를 돌려준다. 그래서 여기서 직접 계산한다 (서비스 호출도 늘지 않음).
"""
import math

from paving_flatten.params import PARAMS as P

FIXED_TOOL = 'Tool Weight'     # 팀 고정 툴 무게 (그리퍼만, 1.170 kg)
FIXED_TCP = 'GripperDA_v1'     # 팀 고정 TCP
FIXED_TCP_Z = 280.0            # 펜던트 GripperDA_v1 Z (사용자 2026-12-15). 실제 손끝과는 안 맞지만 숫자만 맞으면 된다
TIP_FROM_FLANGE = {            # 플랜지 → 공구 끝 (mm, 실기 보정값 그대로)
    'scraper': P['tcp_pos'][2],          # V5 날 끝 275.3
    'roller': P['roller_tcp_pos'][2],    # 롤러 바퀴 바닥 315.3
}
OFFSET_TOL_MM = 0.5            # 시작 검사: 실측 TCP−플랜지 거리와 [0, 0, 280] 의 차이 허용
ROT_TOL_DEG = 0.1              # 시작 검사: TCP 와 플랜지 자세 각도 차이 허용 (GripperDA_v1 에 회전이 없어야 함)


def tip_d(tool):
    """공구 축 방향 TCP → 공구 끝 거리 d (mm)."""
    if tool not in TIP_FROM_FLANGE:
        raise ValueError(f'tool 은 {sorted(TIP_FROM_FLANGE)} 중 하나: {tool!r}')
    return TIP_FROM_FLANGE[tool] - FIXED_TCP_Z


def rot(a, b, c):
    """두산 ZYZ (deg) → 3×3 회전 행렬 (행 리스트)."""
    a, b, c = (math.radians(v) for v in (a, b, c))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return [[ca * cb * cc - sa * sc, -ca * cb * sc - sa * cc, ca * sb],
            [sa * cb * cc + ca * sc, -sa * cb * sc + ca * cc, sa * sb],
            [-sb * cc, sb * sc, cb]]


def _shift(pose, d):
    p = [float(v) for v in pose]
    r = rot(*p[3:6])
    return [p[0] + d * r[0][2], p[1] + d * r[1][2], p[2] + d * r[2][2], *p[3:6]]


def tip_from_tcp(pose, d):
    """로봇이 준 TCP 자세 → 공구 끝 자세 (자세 각도는 같음)."""
    return _shift(pose, d)


def tcp_from_tip(pose, d):
    """보낼 공구 끝 자세 → 로봇에 줄 TCP 자세."""
    return _shift(pose, -d)


def tcp_offset(tcp_pose, flange_pose):
    """같은 순간 TCP·플랜지 자세 → (플랜지 좌표로 본 TCP 위치 [x, y, z] mm, 두 자세 각도 차이 deg)."""
    rf, rt = rot(*flange_pose[3:6]), rot(*tcp_pose[3:6])
    dv = [tcp_pose[i] - flange_pose[i] for i in range(3)]
    local = [sum(rf[k][i] * dv[k] for k in range(3)) for i in range(3)]          # Rfᵀ·dv
    tr = sum(rf[k][i] * rt[k][i] for i in range(3) for k in range(3))           # trace(Rfᵀ·Rt)
    ang = math.degrees(math.acos(max(-1.0, min(1.0, (tr - 1.0) / 2.0))))
    return local, ang


def offset_problem(local, ang):
    """tcp_offset 결과가 고정 TCP [0, 0, 280] 과 맞으면 None, 아니면 오류 문구."""
    err = [local[0], local[1], local[2] - FIXED_TCP_Z]
    if max(abs(v) for v in err) > OFFSET_TOL_MM or ang > ROT_TOL_DEG:
        return (f'TCP {FIXED_TCP!r} 값이 예상과 다름: 플랜지 기준 [{local[0]:.2f}, {local[1]:.2f}, {local[2]:.2f}] mm, '
                f'각도 차이 {ang:.3f}° (예상 [0, 0, {FIXED_TCP_Z}], 허용 {OFFSET_TOL_MM} mm·{ROT_TOL_DEG}°). 펜던트 TCP 확인')
    return None


def check_pair(pair, info):
    """시작 검사의 거리 부분. pair = (TCP 자세, 플랜지 자세) 또는 None. info 에 실측값을 적고 (오류 문구 또는 None)."""
    if pair is None:
        return 'TCP·플랜지 자세 읽기 실패 (read_data_rt 응답 없음)'
    local, ang = tcp_offset(*pair)
    info.update(tcp_offset_mm=[round(v, 3) for v in local], tcp_rot_diff_deg=round(ang, 4))
    return offset_problem(local, ang)


def fixed_info(tool):
    return dict(pose_frame=f'공구 끝 ({tool}) = {FIXED_TCP} + {tip_d(tool):.1f} mm (공구 축)', tool=FIXED_TOOL, tcp=FIXED_TCP,
                tcp_z=FIXED_TCP_Z, tip_tool=tool, tip_d=tip_d(tool))


def names_problem(names):
    """(툴 이름, TCP 이름) 이 고정값이면 None."""
    if tuple(names) != (FIXED_TOOL, FIXED_TCP):
        return (f'툴/TCP 불일치: 현재 툴 {names[0]!r}, TCP {names[1]!r} — 필요 툴 {FIXED_TOOL!r}, TCP {FIXED_TCP!r}. '
                f'펜던트에서 선택 (코드는 바꾸지 않음)')
    return None


class TipRobot:
    """RealRobot(또는 같은 모양의 시험용 가짜)을 감싸 자세를 공구 끝 기준으로 주고받는다.
    read·get_pose·move_line 만 바꾸고 나머지(힘제어·정지·동작 확인·툴 이름 확인 등)는 그대로 넘긴다."""

    def __init__(self, robot, tool):
        self.r, self.tool, self.d = robot, tool, tip_d(tool)

    def __getattr__(self, name):
        return getattr(self.r, name)

    def read(self, timeout=None):
        p, f = self.r.read(timeout)
        return (tip_from_tcp(p, self.d) if p is not None else None), f

    def get_pose(self):
        return tip_from_tcp(self.r.get_pose(), self.d)

    def move_line(self, pos, vel, acc, wait=True):
        return self.r.move_line(tcp_from_tip(pos, self.d), vel, acc, wait)

    def check_fixed(self, read_tcp_flange=None):
        """움직이기 전 검사 (읽기만). 툴·TCP 이름이 고정값이고 TCP 거리가 [0, 0, 280] 이면 (None, 정보), 아니면 (오류 문구, 정보).
        read_tcp_flange: () → (TCP 자세, 플랜지 자세). 없으면 read_data_rt 를 직접 부른다."""
        info = fixed_info(self.tool)
        bad = self.r.check_tool_tcp(FIXED_TOOL, FIXED_TCP)
        if bad:
            return bad, info
        return check_pair((read_tcp_flange or self._read_tcp_flange)(), info), info

    def _read_tcp_flange(self):
        from dsr_msgs2.srv import ReadDataRt   # 실기에서만 (시험은 read_tcp_flange 를 넘김)
        for _ in range(3):
            res = self.r._call('rt', ReadDataRt.Request(), 2.0)
            if res is not None:
                return [float(v) for v in res.data.actual_tcp_position], [float(v) for v in res.data.actual_flange_position]
        return None


def check_robot(r, tool_name=FIXED_TOOL, tcp_name=FIXED_TCP):
    """노드 공통 시작 검사 → (오류 문구 또는 None, 정보 또는 None). 실기 TipRobot 은 이름 + 거리 280, 시험용 가짜는 이름만."""
    if hasattr(r, 'check_fixed'):
        return r.check_fixed()
    return r.check_tool_tcp(tool_name, tcp_name), None
