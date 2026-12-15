"""4단계 EXP-F06-08: 한 줄 당기기 — 깊이별 저항 R, 신호/잡음, 반복성, 튐, 날 밀림. 로봇을 움직인다.

준비: 날 끝선을 Y(인도 폭)로, 인도 폭 가운데·먼 쪽 끝(x ≈ 640), 자갈 윗면 1 mm 위에 두고 실행한다.
깊이마다 (자세는 시작 자세 그대로):
  1초 기준값 → 수직으로 depth 만큼 내려감 → −X 로 length 당김 → 수직으로 시작 + lift 까지 올라감
  → 공중에서 시작점 위로 → 시작 높이로 내려감 → 1초 기준값 다시 (날 밀림) → "자갈을 편 뒤 Enter"
멈춤: 힘 > force_max_n 이면 QSTOP 후 위로 뺌. 시작보다 max_depth_mm 넘게 내려가지 않음.

ros2 run paving_flatten drag_probe
ros2 run paving_flatten drag_probe --ros-args -p depths:="[0.0, 2.0, 4.0, 6.0, 4.0]" -p length_mm:=150.0
7단계 칸별 당기기: starts_x·lengths 를 depths 와 같은 개수로 주면 줄마다 그 x 에서 그 길이만 당긴다.
  lengths 가 음수이면 +X 로 민다 (9a 양쪽 쓸기, 2026-12-13). 저항 R 은 진행 방향 기준으로 바꿔 계산한다.
  줄이 끝나면 다음 줄의 출발 x 위로 바로 가서 내려온다 (다음 줄이 없으면 자기 출발 x).
  출발 x 가 바뀌면 시작 높이 + lift 로 올라가 옮긴 뒤 시작 높이로 내려와 기준값을 잡는다.
90° 쓸기 (2026-12-15): y_xc·y_from·y_to·y_z 를 주면 x 줄보다 먼저 날을 90° 돌려 인도 폭 방향으로 쓴다 (plan_y 계획).
  y 는 시작 y 기준(+ 왼쪽), y_z 는 절대 z. 올림·옮김·돌림은 z y_safe_z(80) 에서만. 돌린 뒤 자세를 확인하고 내려간다.
  y_dry:=true 면 시작 높이(자갈 위 공중)로만 같은 길을 지나가고 x 줄은 하지 않는다 (옆벽 틈 눈 확인용).
"""
import os
import statistics as st
import sys
import time

import rclpy
from rclpy.signals import SignalHandlerOptions

from paving_flatten import core, drag_analysis
from paving_flatten.blade import Y_GAP, y_gap
from paving_flatten.run_log import RunLog

Y_NEAR_Z = 40.0   # 90° 쓸기: 이 높이 위(벽 윗면 31.2 + 약 9)에서는 빠르게

FT = ['fx', 'fy', 'fz', 'mx', 'my', 'mz']
POSE = ['x', 'y', 'z', 'rx', 'ry', 'rz']


def stroke_stats(samples, skip_mm, min_fx):
    """samples: [{'x','R','M','gap'}] (당기는 동안). 시작 skip_mm 은 들어가는 구간이라 뺀다."""
    if not samples:
        return {'n': 0}
    x0 = samples[0]['x']
    s = [p for p in samples if abs(p['x'] - x0) >= skip_mm and not p.get('gap')]
    if len(s) < 5:
        return {'n': len(s)}
    R = [p['R'] for p in s]
    mean = st.mean(R)
    out = {'n': len(s), 'R_mean': mean, 'R_std': st.pstdev(R), 'R_max': max(R),
           'R_p95': sorted(R)[int(0.95 * (len(R) - 1))], 'peak_ratio': max(R) / mean if mean > 0.05 else None}
    M = st.mean(p['M'] for p in s)
    out['y_c'] = core.y_centroid(mean, M, min_fx)
    return out


def analyze(strokes):
    """strokes: [{'depth', 'stats'}] → 신호/잡음, 기울기 a, r², 반복성."""
    res = {}
    air = [s for s in strokes if s['depth'] == 0 and s['stats'].get('R_std') is not None]
    noise = air[0]['stats']['R_std'] if air else None
    res['air_std'] = noise
    by = {}
    for s in strokes:
        if s['depth'] > 0 and s['stats'].get('R_mean') is not None:
            by.setdefault(s['depth'], []).append(s['stats']['R_mean'])
    d2 = by.get(2.0)
    res['snr_2mm'] = (d2[0] / noise) if d2 and noise else None
    pts = [(d, v[0]) for d, v in sorted(by.items())]
    if len(pts) >= 2:
        xs, ys = zip(*pts)
        mx, my = st.mean(xs), st.mean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
        b = my - a * mx
        ss_res = sum((y - (a * x + b)) ** 2 for x, y in zip(xs, ys))
        ss_tot = sum((y - my) ** 2 for y in ys)
        res.update(gain_n_per_mm=a, intercept_n=b, r2=1 - ss_res / ss_tot if ss_tot > 0 else None)
    rep = [(d, v) for d, v in by.items() if len(v) >= 2]
    if rep:
        d, v = rep[0]
        res['repeat'] = {'depth': d, 'values': v, 'diff_ratio': abs(v[1] - v[0]) / max(abs(v[0]), 1e-9)}
    res['pass'] = {
        'snr_ge_5': res.get('snr_2mm') is not None and res['snr_2mm'] >= 5,
        'r2_ge_0.8': res.get('r2') is not None and res['r2'] >= 0.8,
        'repeat_le_20pct': 'repeat' in res and res['repeat']['diff_ratio'] <= 0.2,
    }
    return res


Y_XC = (396.0, 618.0)     # 돌린 날(폭 75)이 양 끝벽(354.6·659.4) 사이에 들어가는 x (plan_y.XC_RANGE 와 같음)


def y_problem(sweeps, z_start, z_min, y_start):
    """sweeps: [(xc, y0, y1, z)] (y 는 시작 y 기준). 문제 없으면 None, 있으면 사유."""
    for xc, y0, y1, z in sweeps:
        if not Y_XC[0] <= xc <= Y_XC[1]:
            return f'y_xc {xc} 는 {Y_XC[0]:.0f}~{Y_XC[1]:.0f}'
        if not z_min <= z <= z_start:
            return f'y_z {z} 는 {z_min:.1f}~{z_start:.1f}'
        gap = min(y_gap(y_start + v, z) for v in (y0, y1))
        if gap < Y_GAP or abs(y1 - y0) < 5.0:
            return f'y {y0}→{y1} z {z}: 옆벽 틈 {gap:.1f} ≥ {Y_GAP}, 길이 ≥ 5'
    return None


def main(args=None):
    # Ctrl+C 뒤에도 서비스를 부를 수 있게 rclpy 신호 처리를 끈다 (기본은 Ctrl+C 때 context 를 닫아 정지·반납 명령이 안 감)
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    from rclpy.node import Node
    pn = Node('flatten_drag_probe')
    p = pn.declare_parameter
    depths = [float(v) for v in p('depths', [0.0, 2.0, 4.0, 6.0, 4.0]).value]
    # 줄마다 자갈 배치 이름표 (5단계: 'air', 'left', 'right' 등). 주면 depths 와 개수가 같아야 한다
    labels = [str(v) for v in p('labels', ['']).value if str(v)]
    pause_between = bool(p('pause_between', True).value)   # False: 줄 사이 Enter 없이 바로 다음 줄 (sweep)
    length = float(p('length_mm', 150.0).value)
    starts_x = [float(v) for v in p('starts_x', [0.0]).value if float(v) > 0]   # 줄마다 출발 x (7단계). 비우면 현재 x
    lengths = [float(v) for v in p('lengths', [0.0]).value if float(v) != 0]    # 줄마다 당기는 길이 (음수 = +X 로 밀기). 비우면 length_mm
    end_skip = float(p('end_skip_mm', 10.0).value)
    v_drag = float(p('vel_drag', 10.0).value)
    v_z = float(p('vel_z', 2.0).value)
    v_move = float(p('vel_move', 120.0).value)   # 50 → 120 (2026-12-16), 30 → 50 (사용자 2026-12-13: 필요할 때 빼고 빠르게)
    v_air = float(p('vel_air_z', 15.0).value)   # 공중 위아래(들기·옮겨 내리기) mm/s. 예전 vel_z×2 = 4
    lift = float(p('lift_mm', 10.0).value)
    fmax = float(p('force_max_n', 20.0).value)
    max_depth = float(p('max_depth_mm', 8.0).value)
    x_end_min = float(p('x_end_min', 490.0).value)
    floor_z = float(p('floor_z', -1000.0).value)       # 스터드 윗면 z (절대). 주면 그 위 floor_margin 까지만 내려감
    floor_margin = float(p('floor_margin', 1.0).value)
    skip = float(p('skip_mm', 20.0).value)
    ys = [[float(v) for v in p(k, [-999.0]).value if float(v) > -998] for k in ('y_xc', 'y_from', 'y_to', 'y_z')]   # 90° 쓸기
    y_dry = bool(p('y_dry', False).value)
    y_yaw = float(p('y_yaw', -90.0).value)         # −90: 관절6 −102° → 약 −13° (IK). +90 은 −192° 로 감김
    y_safe_z = float(p('y_safe_z', 80.0).value)
    tare_s = float(p('tare_s', 1.0).value)
    tare_wait_s = float(p('tare_wait_s', 5.0).value)   # 응답이 끊겨도 기준값을 위해 더 기다리는 시간
    test_id = p('test_id', 'EXP-F06-08').value
    log_root = os.path.expanduser(p('log_root', '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten').value)
    cfg = core.load_config(p('config', '').value or None)
    if any(d < 0 or d > max_depth for d in depths) or length <= 0 or length > 320 or fmax > 30:   # 320: 인도 전체 658→372 (12-13)
        print(f'[drag] 잘못된 설정: 깊이 0~{max_depth}, 길이 0~320, 힘 한계 ≤ 30')
        return
    if labels and len(labels) != len(depths):
        print(f'[drag] 잘못된 설정: labels {len(labels)}개 ≠ depths {len(depths)}개')
        return
    for nm, v in (('starts_x', starts_x), ('lengths', lengths)):
        if v and len(v) != len(depths):
            print(f'[drag] 잘못된 설정: {nm} {len(v)}개 ≠ depths {len(depths)}개')
            return
    if any(abs(L) > 320 for L in lengths) or any(not (x_end_min < x <= 660.0) for x in starts_x):
        print(f'[drag] 잘못된 설정: lengths ≤ 320, starts_x {x_end_min}~660')
        return
    if len({len(v) for v in ys}) > 1 or abs(abs(y_yaw) - 90.0) > 1e-6 or not 60.0 <= y_safe_z <= 130.0 or (y_dry and not ys[0]):
        print(f'[drag] 잘못된 설정: y_xc·y_from·y_to·y_z 개수 {[len(v) for v in ys]} 같아야 함, y_yaw ±90, y_safe_z 60~130')
        return
    y_sweeps = list(zip(*ys))
    if y_dry:
        fmax = min(fmax, 10.0)   # 공중 확인: 벽에 닿으면 일찍 멈춤
    conf = dict(y_sweeps=y_sweeps, y_dry=y_dry, y_yaw=y_yaw, y_safe_z=y_safe_z, depths=depths, labels=labels, starts_x=starts_x, lengths=lengths, end_skip_mm=end_skip,
                drag_gain_n_per_mm=cfg['force']['drag_gain_n_per_mm'], pause_between=pause_between, length_mm=length, vel_drag=v_drag, vel_z=v_z, vel_air_z=v_air, vel_move=v_move, lift_mm=lift,
                force_max_n=fmax, max_depth_mm=max_depth, x_end_min=x_end_min, floor_z=floor_z, floor_margin=floor_margin, skip_mm=skip, tare_s=tare_s,
                force_sign=cfg['force']['sign'], tcp_offset_y=cfg['plate']['tcp_offset_y'],
                scraper='현재 스크래퍼 (테이프 고정, k≈0.6 N/mm)', environment='real (로봇이 움직임)')
    log = RunLog(log_root, 's04', 'drag', test_id, ' '.join(sys.argv), conf)
    log.open_samples(['t', 'stroke', 'depth', 'phase', *[f'tcp_{a}' for a in POSE], *[f'ext_{a}' for a in FT],
                      'R', 'M', 'y_c', 'gap', *[f'{k}{i}' for k in ('q', 'qd', 'tq') for i in range(1, 7)],
                      *[f'jw_{a}' for a in FT]])   # jw_*: 관절 토크로 계산한 힘 (선택지 B, 시험 중)
    print(f'[drag] 로그 폴더: {log.dir}')
    from paving_flatten.robot import RealRobot
    from paving_flatten import tool_frame as tf
    r = tf.TipRobot(RealRobot(cfg['srv_prefix']), 'scraper')   # 자세 = V5 날 끝 (GripperDA_v1 − 4.7, 툴·TCP 는 바꾸지 않음 2026-12-15)
    t0 = time.monotonic()
    strokes, result, start = [], 'error', None
    min_fx = cfg['force']['resist_threshold_n']

    def jw(rb):
        j = getattr(rb, 'last_joint', None)
        if not j:
            return []
        return [round(v, 4) for v in core.joint_wrench(j[:6], j[12:18], cfg['plate']['tcp_length_mm'])]

    cur_dir = [-1]   # 지금 줄의 진행 방향 (−1 당기기, +1 밀기)

    def rec(k, depth, phase, base):
        pose, ext = r.read()
        if pose is None:
            return None
        R, M = core.resistance(cfg, ext, base, cur_dir[0])
        yc = core.y_centroid(R, M, min_fx)
        log.add([round(time.monotonic() - t0, 4), k, depth, phase, *[round(v, 3) for v in pose],
                 *[round(v, 4) for v in ext], round(R, 4), round(M, 5), '' if yc is None else round(yc, 2), 0,
                 *[round(v, 4) for v in getattr(r, 'last_joint', [])], *jw(r)])
        return pose, ext, R, M

    def tare(k, depth, phase):
        # read_data_rt 가 1~3 s 응답하지 않을 때가 있다 (실기 172140·173701: 줄 끝 기준값 잡기에서 1 s 동안 0개 → 중단).
        # tare_s 동안 샘플을 모으되, 하나도 없으면 최대 tare_wait_s 까지 더 기다린다.
        acc, n = [0.0] * 6, 0
        t_start = time.monotonic()
        while True:
            el = time.monotonic() - t_start
            if (el >= tare_s and n >= 5) or el >= tare_s + tare_wait_s:
                break
            s = rec(k, depth, phase, [0.0] * 6)
            if s:
                acc = [a + e for a, e in zip(acc, s[1])]
                n += 1
        if n == 0:
            raise RuntimeError(f'read_data_rt 응답 없음 ({tare_s + tare_wait_s:.0f} s)')
        if el > tare_s + 0.5:
            log.event('WARN', f'stroke {k} {phase}: 기준값 {n}개 모으는 데 {el:.1f} s (응답 지연)')
        return [a / n for a in acc]

    def move(target, vel, k, depth, phase, base, collect=None):
        r.move_line(target, vel, 200.0 if vel > 20.0 else 50.0, wait=False)   # 공중 이동만 빨리 가속 (쓸기·꽂기는 그대로)
        t_prev, dts = None, []
        while r.is_moving():
            s = rec(k, depth, phase, base)
            now = time.monotonic()
            if s is None:
                if collect:
                    collect[-1]['gap'] = True
                continue
            ok, mag = core.check_force(cfg, s[1], base)
            if not ok or mag > fmax:
                r.stop(1)
                raise RuntimeError(f'힘 {mag:.1f} N > {fmax} N — 정지 ({phase})')
            if collect is not None:
                gap = False
                if t_prev is not None:
                    dts.append(now - t_prev)
                    gap = dts[-1] > 2.5 * sorted(dts)[len(dts) // 2]
                collect.append({'x': s[0][0], 'R': s[2], 'M': s[3], 'gap': gap, 'fy': s[1][1] - base[1]})
            t_prev = now

    def y_stage(start):
        """날을 90° 돌려 폭 방향으로 쓸고 시작 자세로 돌아온다. 로그는 stroke 0, phase y_*."""
        def go(pos, vel, phase, ref, collect=None):
            """옮긴 뒤 실제 자세 확인 (돌지 않은 채 내려가면 날이 벽에 걸림)."""
            move(pos, vel, 0, 0.0, phase, ref, collect)
            now = r.get_pose()
            _, ang = tf.tcp_offset(now, pos)
            off = max(abs(a - b) for a, b in zip(now[:3], pos[:3]))
            if off > 1.5 or ang > 1.0:
                raise RuntimeError(f'{phase}: 목표와 다름 (위치 {off:.1f} mm, 각도 {ang:.1f}°)')

        turn = [start[3] + y_yaw, start[4], start[5]]   # 베이스 z 축으로 돌림 → 날 끝선 수평은 그대로
        ref = tare(0, 0.0, 'y_ref')
        go([start[0], start[1], y_safe_z, *start[3:]], v_move, 'y_up', ref)
        here_x, here_y = y_sweeps[0][0], start[1]
        go([here_x, here_y, y_safe_z, *start[3:]], v_move, 'y_shift', ref)
        go([here_x, here_y, y_safe_z, *turn], v_move, 'y_turn', ref)
        for k, (xc, y0, y1, z) in enumerate(y_sweeps, 1):
            zc = start[2] if y_dry else z
            ya, yb = start[1] + y0, start[1] + y1
            print(f"[drag] 90° {k}/{len(y_sweeps)}{' 공중' if y_dry else ''}: x {xc:.0f}, y {ya:.1f} → {yb:.1f}, 날 z {zc:.2f}, 옆벽 틈 {min(y_gap(ya, zc), y_gap(yb, zc)):.1f} mm (계산)")
            if pause_between:
                input('[drag] 모래는 건드리지 말고, 날 방향·옆벽 틈 확인 후 Enter (Ctrl+C 중단) ')
            ref = tare(0, 0.0, 'y_ref')
            go([xc, ya, y_safe_z, *turn], v_move, 'y_shift', ref)
            go([xc, ya, max(start[2], Y_NEAR_Z), *turn], v_move, 'y_down', ref)   # 벽 윗면(31.2) 위까지 빠르게, 벽 사이는 천천히
            go([xc, ya, start[2], *turn], v_air, 'y_down', ref)
            base = tare(0, 0.0, 'y_base')
            if zc < start[2]:
                go([xc, ya, zc, *turn], v_z, 'y_descend', base)
            got = []
            go([xc, yb, zc, *turn], v_drag, 'y_drag', base, got)
            go([xc, yb, max(start[2], Y_NEAR_Z), *turn], v_air, 'y_lift', base)
            go([xc, yb, y_safe_z, *turn], v_move, 'y_lift', base)
            f = [abs(g['fy']) for g in got]
            log.event('INFO', f'90° {k}: x {xc} y {y0}→{y1} z {zc:.2f}, |Fy| 최대 {max(f, default=0.0):.2f} N, 샘플 {len(f)}')
            here_x, here_y = xc, yb
        ref = tare(0, 0.0, 'y_ref')
        go([here_x, here_y, y_safe_z, *start[3:]], v_move, 'y_turn_back', ref)
        go([start[0], start[1], y_safe_z, *start[3:]], v_move, 'y_shift', ref)
        go([start[0], start[1], max(start[2], Y_NEAR_Z), *start[3:]], v_move, 'y_down', ref)
        go(list(start), v_air, 'y_down', ref)

    try:
        cfg['force']['limit_n'] = fmax
        missing = r.wait()
        if missing:
            raise RuntimeError(f'서비스 없음: {missing}')
        from paving_flatten import tool_frame as tf
        bad, info = tf.check_robot(r, cfg['plate']['tool_name'], cfg['plate']['tcp_name'])
        if bad:
            raise RuntimeError(bad)
        log.set_info(fixed_frame=info)
        log.event('INFO', f"tool/tcp ok: {cfg['plate']['tool_name']!r}, {cfg['plate']['tcp_name']!r}, {info}")
        start = r.get_pose()
        log.set_info(start_pose=start)
        xs0 = starts_x or [start[0]] * len(depths)
        lens = lengths or [length] * len(depths)
        x_end = min(x - L for x, L in zip(xs0, lens))
        if x_end < x_end_min:
            raise RuntimeError(f'당기는 끝 x={x_end:.1f} < {x_end_min} (인도 밖). 시작 x 를 확인')
        if max(x - L for x, L in zip(xs0, lens)) > 660.0:
            raise RuntimeError('미는 끝 x > 660 (먼 쪽 벽·자세 한계)')
        if floor_z > -999 and start[2] - max(depths) < floor_z + floor_margin:
            raise RuntimeError(f'가장 깊은 높이 z={start[2] - max(depths):.2f} < 스터드 {floor_z} + {floor_margin}. '
                               f'깊이를 {start[2] - floor_z - floor_margin:.1f} mm 이하로')
        bad = y_problem(y_sweeps, start[2], max(floor_z, 0.0) + floor_margin, start[1])
        if bad:
            raise RuntimeError(f'90° 쓸기 설정: {bad}')
        print(f'[drag] 시작 {[round(v, 1) for v in start]} → 끝 x {x_end:.1f}, 깊이 {depths} mm, 속도 {v_drag} mm/s')
        for i in range(5, 0, -1):
            print(f'[drag] {i}초 뒤 시작 (Ctrl+C 취소)')
            time.sleep(1.0)
        if y_sweeps:
            y_stage(start)
            if y_dry:
                depths = []   # 공중 확인만: x 줄은 하지 않음
            elif pause_between:
                input('[drag] 90° 쓸기 끝. 모래는 펴지 말고 Enter → 길이 방향 쓸기 (Ctrl+C 중단) ')
        here, ref = list(start), None
        for k, d in enumerate(depths, 1):
            s0 = list(start)
            s0[0] = xs0[k - 1]
            if abs(here[0] - s0[0]) > 0.5:   # 다른 칸: 위로 → 옮김 → 시작 높이로 (인도 안에서 x 만 바뀜)
                ref = ref or tare(k, d, 'shift_ref')   # 힘 한계 검사 기준 (바로 전 줄 끝 기준값)
                up_ = list(here)
                up_[2] = start[2] + lift
                move(up_, v_air, k, d, 'shift_up', ref)
                ov = list(s0)
                ov[2] = start[2] + lift
                move(ov, v_move, k, d, 'shift', ref)
                move(list(s0), v_air, k, d, 'shift_down', ref)
            base = tare(k, d, 'base')
            low = list(s0)
            low[2] = start[2] - d
            if d > 0:
                move(low, v_z, k, d, 'descend', base)
            end = list(low)
            end[0] = s0[0] - lens[k - 1]
            cur_dir[0] = -1 if lens[k - 1] > 0 else 1
            samples = []
            move(end, v_drag, k, d, 'drag', base, samples)
            up = list(end)
            up[2] = start[2] + lift
            move(up, v_air, k, d, 'lift', base)
            nxt = list(start)
            nxt[0] = xs0[k] if k < len(depths) else s0[0]   # 다음 줄 출발 x 위로 바로
            over = list(nxt)
            over[2] = start[2] + lift
            move(over, v_move, k, d, 'return', base)
            move(list(nxt), v_air, k, d, 'settle', base)
            here = list(nxt)
            cur_dir[0] = -1
            after = tare(k, d, 'after')
            ref = after
            drift = [a - b for a, b in zip(after, base)]
            stt = stroke_stats(samples, skip, min_fx)
            strokes.append({'stroke': k, 'depth': d, 'label': labels[k - 1] if labels else '', 'stats': stt, 'drift_after': drift,
                            'gaps': sum(1 for s_ in samples if s_.get('gap'))})
            msg = (f"[drag] {k}/{len(depths)} 깊이 {d:.1f} mm: R 평균 {stt.get('R_mean', float('nan')):.2f} N "
                   f"σ {stt.get('R_std', float('nan')):.2f} 최대 {stt.get('R_max', float('nan')):.2f} "
                   f"y_c {stt.get('y_c')} · 당긴 뒤 기준값 변화 Fx {drift[0]:+.2f} Fz {drift[2]:+.2f}")
            print(msg)
            log.event('INFO', msg)
            if k < len(depths) and not pause_between:
                log.event('INFO', f'no pause, stroke {k + 1} next')
            elif k < len(depths):
                nxt = f', 자갈 배치 {labels[k]}' if labels else ''
                input(f'[drag] {"모래는 펴지 말고" if y_sweeps else "자갈을 평평하게 편 뒤"} Enter (다음 깊이 {depths[k]:.1f} mm{nxt}) ')
                log.event('INFO', f'user ready for stroke {k + 1}')
        result = 'ok'
    except KeyboardInterrupt:
        result = 'user_stop'
        r.stop(1)
    except Exception as e:  # noqa: BLE001
        result = f'error: {e}'
        log.event('ERROR', str(e))
        print(f'[drag] 오류: {e}')
        try:
            r.stop(1)
            if start is not None and '힘' in str(e):
                pose = r.get_pose()
                up = list(pose)
                up[2] = start[2] + lift
                time.sleep(0.5)
                r.move_line(up, v_z * 2, 50.0, wait=True)
                print('[drag] 위로 뺐습니다.')
        except Exception:  # noqa: BLE001
            pass
    finally:
        summary = {'strokes': strokes, 'analysis': analyze(strokes) if strokes else {}}
        log.finish(result, summary)
        a = summary['analysis']
        if a:
            print(f"[drag] 공중 σ {a.get('air_std')} · 2 mm 신호/잡음 {a.get('snr_2mm')} · 기울기 a {a.get('gain_n_per_mm')} N/mm "
                  f"· r² {a.get('r2')} · 반복 {a.get('repeat')}")
            print(f"[drag] 판정 {a.get('pass')}")
            try:   # 공중 기준선 칸별 빼기 + A/B 비교 → analysis.json
                for ln in drag_analysis.summary_lines(drag_analysis.analyze_dir(log.dir, tcp_mm=cfg['plate']['tcp_length_mm'])):
                    print(f'[drag] {ln}')
            except Exception as e:  # noqa: BLE001
                print(f'[drag] 기준선 분석 실패: {e}')
        print(f'[drag] 결과={result} 로그: {log.dir}')
        r.close()
        pn.destroy_node()
        rclpy.try_shutdown()
    if result != 'ok':
        sys.exit(1)   # 호출한 쪽(scraper_pick)이 실패를 알 수 있게


if __name__ == '__main__':
    main()
