"""평탄화 순수 계산 (ROS·로봇 없이 시험 가능).

좌표: 로봇 베이스, mm. 스크래퍼는 −X(로봇 쪽)로 당긴다.
힘 부호: 가해진 힘 = force.sign × 읽은 ext_tcp_force (3단계 2026-12-12: 같은 부호, sign = +1).
자갈이 판을 미는 힘은 +X 이므로 저항 R = 가해진 Fx (양수).
저항 중심의 좌우 위치: Mz = x·Fy − y·Fx → y_c = −Mz / Fx (판 중심 기준, +는 왼쪽 +Y).
"""
import math
import os

import yaml


# ---------- 툴 무게·TCP 코드 등록 값 검사 (2026-12-14) ----------
def tool_tcp_problem(tool, tcp, prefix='F1_', max_kg=6.0):
    """robot.register_tool_tcp 에 넘길 값 검사. 문제 없으면 None.
    이름은 prefix 로 시작해야 한다 (팀 공용 'Tool Weight'·기존 'Sk Weight'·'FLAT PLATE' 를 덮어쓰지 않게).
    무게 0 초과 max_kg 이하 (M0609 가반 6 kg), cog 3개, inertia 6개, TCP pos 6개 (mm, deg), TCP z 0~600 mm."""
    for kind, d in (('툴', tool), ('TCP', tcp)):
        if d and not str(d.get('name', '')).startswith(prefix):
            return f'{kind} 이름은 {prefix} 로 시작해야 함: {d.get("name")!r}'
    if tool:
        if not 0.0 < float(tool.get('weight', 0)) <= max_kg:
            return f'툴 무게 {tool.get("weight")} kg 은 0 초과 {max_kg} 이하여야 함'
        if len(tool.get('cog', [])) != 3 or len(tool.get('inertia', [])) != 6:
            return '툴 cog 는 3개, inertia 는 6개'
    if tcp:
        pos = tcp.get('pos', [])
        if len(pos) != 6:
            return 'TCP pos 는 6개 (x, y, z mm, rx, ry, rz deg)'
        if not 0.0 <= float(pos[2]) <= 600.0:
            return f'TCP z {pos[2]} mm 는 0~600 이어야 함'
    return None


# ---------- 설정 ----------
def load_config(path=None):
    if path is None:
        try:
            from ament_index_python.packages import get_package_share_directory
            path = os.path.join(get_package_share_directory('paving_flatten'), 'config', 'flatten.yaml')
        except Exception:  # noqa: BLE001 - 소스 트리에서 실행할 때
            path = os.path.join(os.path.dirname(__file__), '..', 'config', 'flatten.yaml')
    with open(path, encoding='utf-8') as f:
        return yaml.safe_load(f)


def validate(cfg, real):
    """실행 전 검사. 문제 목록을 돌려준다(비어 있으면 통과)."""
    errs = []
    a = cfg['area']
    if not (a['x_min'] < a['x_max'] and a['y_min'] < a['y_max']):
        errs.append('area 범위가 잘못됨')
    for x in (a['x_min'], a['x_max']):
        for y in (a['y_min'], a['y_max']):
            if math.hypot(x, y) > 900:
                errs.append(f'영역 꼭짓점 ({x}, {y})가 반경 900 mm 밖')
    z = cfg['z']
    if z['approach'] < z['wall_height'] + 10:
        errs.append(f"z.approach {z['approach']} < 벽 높이 {z['wall_height']} + 10")
    if z['safe_offset'] < z['approach']:
        errs.append('z.safe_offset 이 z.approach 보다 낮음')
    if cfg['plate']['width'] >= a['y_max'] - a['y_min']:
        errs.append('스크래퍼 폭이 인도 폭보다 넓음')
    if real:
        if not a.get('measured'):
            errs.append('area.measured=false: 인도 좌표 실측 전')
        if not cfg['plate'].get('measured'):
            errs.append('plate.measured=false: 툴 자세·TCP 확인 전 (3단계)')
    return errs


def z_lower_limit(cfg):
    floor = cfg['z']['floor']
    return None if floor is None else floor + cfg['z']['floor_margin']


# ---------- 칸 ----------
def row_edges(cfg):
    a = cfg['area']
    n = a['rows']
    return [a['x_min'] + (a['x_max'] - a['x_min']) * i / n for i in range(n + 1)]


def plate_center_y(cfg):
    a = cfg['area']
    return (a['y_min'] + a['y_max']) / 2.0


def applied(cfg, ext):
    """읽은 ext_tcp_force(6) → 가해진 힘·모멘트(6)."""
    s = cfg['force']['sign']
    return [s * v for v in ext]


def resistance(cfg, ext, tare, direction=-1):
    """기준값을 뺀 저항 R(+)과 같은 방향으로 맞춘 모멘트 M.

    direction: 판 진행 방향 부호 (−1 당기기, +1 밀기). R = −dir·Fx, M = −dir·Mz → y_c = −M/R.
    Mz 는 TCP 좌우 오차를 보정한다: M_plate = M_tcp − r × F 의 z 성분, r = (0, Δy, 0) → Mz + Δy·Fx.
    """
    f = applied(cfg, [e - t for e, t in zip(ext, tare)])
    fx, mz = f[0], f[5]
    mz += cfg['plate'].get('tcp_offset_y', 0.0) / 1000.0 * fx
    return -direction * fx, -direction * mz


def y_centroid(fx, mz, min_fx):
    """저항 중심의 좌우 위치(mm, 판 중심 기준, +는 왼쪽). 저항이 작으면 None."""
    if fx < min_fx:
        return None
    return -mz / fx * 1000.0


def left_share(y_c, width):
    """두 구역(좌·우 절반 가운데에 하중)을 가정한 왼쪽 비율 0~1."""
    if y_c is None:
        return 0.5
    return min(1.0, max(0.0, 0.5 + y_c / (width / 2.0)))


def bin_stroke(samples, edges, min_fx):
    """samples: [{'x','fx','mz','gap'}] → 칸별 평균 저항·모멘트·y_c. gap 이 True 인 샘플(응답 끊김 직후)은 버린다."""
    out = []
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        s = [p for p in samples if lo <= p['x'] < hi and not p.get('gap')]
        if not s:
            out.append({'row': i, 'n': 0, 'fx': None, 'mz': None, 'y_c': None})
            continue
        fx = sum(p['fx'] for p in s) / len(s)
        mz = sum(p['mz'] for p in s) / len(s)
        out.append({'row': i, 'n': len(s), 'fx': fx, 'mz': mz, 'y_c': y_centroid(fx, mz, min_fx)})
    return out


# ---------- 높이 지도 ----------
def estimate_map(levels, cfg):
    """levels: [{'z': 판 높이(절대), 'bins': bin_stroke 결과}] — 높은 높이부터 차례로 당긴 결과.

    당기기는 자갈을 깎아 옮기므로 낮은 높이의 결과는 이미 바뀐 바닥이다. 그래서 칸(줄)마다
    저항이 처음 나타난 높이(가장 높은 유효 높이) 하나만 쓴다: R = a·(h − z) → h = z + R/a.
    좌우는 그 높이의 y_c 로 나눈다: h_L = z + 2·s·R/a, h_R = z + 2·(1−s)·R/a.
    어느 높이에서도 저항이 없으면 가장 낮은 높이 이하(below_lowest)로 둔다.
    돌려주는 값: {'rows': [{'row','h','h_left','h_right','z_onset','status'}], 'gain': a}
    """
    thr = cfg['force']['resist_threshold_n']
    width = cfg['plate']['width']
    a = cfg['force']['drag_gain_n_per_mm']
    levels = sorted(levels, key=lambda L: -L['z'])
    rows = []
    for r in range(cfg['area']['rows']):
        hit = next((L for L in levels if L['bins'][r]['fx'] is not None and L['bins'][r]['fx'] > thr), None)
        if hit is None:
            low = levels[-1]['z'] if levels else None
            rows.append({'row': r, 'h': low, 'h_left': low, 'h_right': low, 'z_onset': None, 'status': 'below_lowest'})
            continue
        b = hit['bins'][r]
        s = left_share(b['y_c'], width)
        h = hit['z'] + b['fx'] / a
        rows.append({'row': r, 'h': h, 'h_left': hit['z'] + 2 * s * b['fx'] / a,
                     'h_right': hit['z'] + 2 * (1 - s) * b['fx'] / a, 'z_onset': hit['z'], 'status': 'ok'})
    return {'rows': rows, 'gain': a}


def cells(m):
    """지도 → 칸 목록 [(row, side, h)], side 0=왼쪽(+Y) 1=오른쪽."""
    out = []
    for r in m['rows']:
        out.append((r['row'], 0, r['h_left']))
        out.append((r['row'], 1, r['h_right']))
    return out


def target_height(m, cfg):
    """D-09: 부피 보존으로 목표 높이 = 칸 높이 평균. 바닥 + min_thickness 보다 낮으면 모래 부족."""
    hs = [h for _, _, h in cells(m) if h is not None]
    t = sum(hs) / len(hs)
    floor = cfg['z']['floor']
    short = floor is not None and t < floor + cfg['z']['min_thickness']
    return t, short


def flatness(m, target):
    hs = [h for _, _, h in cells(m) if h is not None]
    return max(abs(h - target) for h in hs)


# ---------- 계획 ----------
def plan_moves(m, cfg):
    """칸별 과부족으로 동작 목록을 만든다.

    1) 좌우 차가 허용값보다 큰 줄: 스크래퍼를 yaw 만큼 비틀어 그 줄을 지나가며 높은 쪽 → 낮은 쪽으로 보낸다(lateral).
    2) 줄 평균이 목표보다 높은 줄에서 낮은 줄 쪽으로, 목표 높이에서 긁어 옮긴다(strike). 판이 폭 전체를 덮으므로 줄 단위다.
    """
    tol = cfg['plan']['tol_mm']
    t, short = target_height(m, cfg)
    edges = row_edges(cfg)
    moves = []
    if short:
        return {'target': t, 'short': True, 'moves': [], 'blocked_rows': []}
    for r in m['rows']:
        d = r['h_left'] - r['h_right']
        if abs(d) > tol:
            moves.append({'type': 'lateral', 'row': r['row'], 'to': 'right' if d > 0 else 'left',
                          'x_from': edges[r['row'] + 1], 'x_to': edges[r['row']], 'z': t,
                          'yaw': cfg['plan']['yaw_deg'] * (-1 if d > 0 else 1), 'amount_mm': abs(d) / 2})   # +yaw → +Y(왼쪽)로 보냄
    ex = [(r['row'], r['h'] - t) for r in m['rows']]
    src = sorted([e for e in ex if e[1] > tol / 2], key=lambda e: -e[1])   # 줄 평균이 tol/2 넘으면 칸 하나는 tol 을 넘을 수 있음
    snk = [e for e in ex if e[1] < 0]          # 원천은 허용값 초과 줄, 목표는 모자란 줄 전부
    push = cfg['plan'].get('allow_push', False)
    blocked = []
    for r, e in src:
        cand = [k for k in snk if k[0] < r or push]
        if not cand:
            blocked.append(r)
            continue
        tgt = min(cand, key=lambda k: (abs(k[0] - r), k[1]))
        if tgt[0] < r:      # 당기기(−X): 원천 줄 먼 끝 → 목표 줄 가까운 끝 + 10 mm (남는 자갈을 목표 줄 안에 내려놓음)
            x_from, x_to = edges[r + 1], edges[tgt[0]] + 10.0
        else:               # 밀기(+X)
            x_from, x_to = edges[r], edges[tgt[0] + 1] - 10.0
        moves.append({'type': 'strike', 'row': r, 'to_row': tgt[0], 'x_from': x_from, 'x_to': x_to, 'z': t,
                      'yaw': 0.0, 'amount_mm': min(e, -tgt[1])})
    return {'target': t, 'short': False, 'moves': moves[:cfg['plan']['max_moves']], 'blocked_rows': blocked}


def clip_x(cfg, x):
    a = cfg['area']
    return min(a['x_max'] - a['end_margin'], max(a['x_min'] + a['end_margin'], x))


def check_force(cfg, ext, tare):
    """힘 한계 검사. 넘으면 (False, 크기)."""
    f = [e - t for e, t in zip(ext[:3], tare[:3])]
    mag = math.sqrt(sum(v * v for v in f))
    return mag <= cfg['force']['limit_n'], mag


# ── 관절 외부 토크 → TCP 힘 (4단계 선택지 B, 시험 중) ─────────────────────────
# 컨트롤러 external_tcp_force 는 x≈565 를 경계로 계산 방식이 바뀌어 공중에서도 Fx 가 4 N 뛴다.
# external_joint_torque 에는 그 계단이 없으므로 자코비안으로 직접 바꾼다.
# 관절 원점·축: ws_dsr dsr_description2/urdf/m0609.urdf (읽기만). 기준은 URDF base_link,
# 로봇 베이스 좌표와 회전은 같고 원점만 다르다 (힘·TCP 기준 모멘트에는 영향 없음).
_M0609 = [((0, 0, 0.1345), (0, 0, 0)), ((0, 0.0062, 0), (0, -1.571, -1.571)), ((0.411, 0, 0), (0, 0, 1.571)),
          ((0, -0.368, 0), (1.571, 0, 0)), ((0, 0, 0), (-1.571, 0, 0)), ((0, -0.121, 0), (1.571, 0, 0))]


def _rpy(r, p, y):
    import numpy as np
    cr, sr, cp, sp, cy, sy = np.cos(r), np.sin(r), np.cos(p), np.sin(p), np.cos(y), np.sin(y)
    return (np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]]) @ np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
            @ np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]]))


def joint_wrench(q_deg, tau, tcp_mm):
    """관절 각도 [deg]·관절 외부 토크 [N·m] → [Fx,Fy,Fz,Mx,My,Mz] (베이스 축, 모멘트는 TCP 기준).
    W = (Jᵀ)⁻¹ τ. TCP 는 플랜지 z 축으로 tcp_mm."""
    import numpy as np
    T = np.eye(4)
    axes, origins = [], []
    for (xyz, rpy), qi in zip(_M0609, np.radians(q_deg)):
        A = np.eye(4)
        A[:3, :3], A[:3, 3] = _rpy(*rpy), xyz
        T = T @ A
        origins.append(T[:3, 3].copy())
        axes.append(T[:3, 2].copy())
        R = np.eye(4)
        R[:3, :3] = _rpy(0, 0, qi)
        T = T @ R
    p = T[:3, :3] @ np.array([0, 0, tcp_mm / 1000.0]) + T[:3, 3]
    J = np.zeros((6, 6))
    for i in range(6):
        J[:3, i] = np.cross(axes[i], p - origins[i])
        J[3:, i] = axes[i]
    return [float(v) for v in np.linalg.solve(J.T, np.asarray(tau, float))]
