"""자갈 윗면 높이 재기 (2026-12-12): 날을 쥔 상태에서, 지금 위치의 y·z(자갈 위)에서 시작해 x 점마다
수직으로 천천히 내려가며 Fz 가 늘어나는 높이를 자갈 윗면으로 기록한다.

점마다:
  1. 시작 높이(z_top)에서 1초 정지 값(기준)을 잡는다.
  2. vel(1 mm/s)로 내려가며 계속 읽는다. 출발 0.5 mm 뒤 air_mm(2 mm)은 공중이라 이 구간 평균을 움직이는 중 기준으로 쓴다.
  3. 그 기준 대비 ΔFz 가 thr_n 이상으로 n_hit 샘플 연속이면 그 첫 샘플 z 를 '닿은 높이'로 본다.
  4. ΔFz ≥ stop_n 이거나 z 가 floor_z + floor_margin 에 닿으면 멈추고 z_top 으로 올라간다.
  5. z_top 높이로 다음 x 로 수평 이동.
둘째 점부터는 앞 점에서 잰 높이 + near_mm 까지 빠르게(vel_near) 내려간 뒤 2 번을 시작한다 (2026-12-16, 사용자: 하강 시간 줄이기. near_mm 0 = 매번 z_top 부터).
  시작부터 모래에 닿은 것 같으면(공중 구간에서 힘이 near_n 이상 늘면) z_top 으로 올라가 그 점을 처음부터 천천히 다시 잰다.
모든 점을 잰 뒤 옆 점보다 recheck_mm(5 mm) 넘게 높은 점만 한 번 더 천천히 재고 낮은 값을 쓴다 (2026-12-16, 0 = 안 함).
  (205115 x 400: 순간 진동 1.5 N 을 닿음으로 보고 21.09 에서 멈춤, 옆 점 13.6·13.8)
신호: 컨트롤러 Fz(ext_fz)로 판정하고, 관절 토크로 계산한 Fz(jw_fz)도 같이 기록한다.
끊김 정지 (2026-12-13, 사용자 a안): 내려가는 중 힘 값이 gap_s(0.1 s) 넘게 안 들어오면 즉시 정지하고, 값이 다시 들어오면
  멈춤 판정을 먼저 한 뒤 이어서 내려간다. 끊김이 gap_abort_s(5 s) 넘게 이어지면 그 점을 포기하고 오류로 끝낸다.
  (이전: 하강은 move_line 한 번이라 최대 약 3 s 끊김 동안 1 mm/s 로 약 3 mm 를 못 보고 내려감, 143720 x 650 10.4 N)
안전: 힘 크기가 force_max_n(20 N)을 넘으면 즉시 정지·위로. 시작 전에 툴 'Tool Weight', TCP 'GripperDA_v1' 확인.

ros2 run paving_flatten surface_probe --ros-args -p xs:="[610.0, 590.0, 545.0, 525.0]"
로그: logs/flatten/<시각>_s04_surf/ (samples.csv, summary.json, events.log)
"""
import os
import statistics as st
import sys
import time

import rclpy
from rclpy.signals import SignalHandlerOptions
from rclpy.node import Node

from paving_flatten import core
from paving_flatten.run_log import RunLog

FT = ['fx', 'fy', 'fz', 'mx', 'my', 'mz']
POSE = ['x', 'y', 'z', 'rx', 'ry', 'rz']


def find_contact_back(zs, dfz, why, rise=0.3, win_mm=3.0, n_avg=5):
    """멈춘 곳에서 위로 거슬러 올라가며 닿은 높이를 찾는다 (2026-12-13, 125802·135018 거짓 닿음 대응).
    - 1 N 멈춤(why == 'stop_n')으로 끝난 점만 닿은 것으로 본다. 하한(floor)까지 내려갔으면 None (빈 곳).
    - 멈춘 샘플부터 위로 가며, 5샘플 평균 ΔFz 가 그 위 win_mm 구간의 중앙값보다 rise 이상 높은 동안 계속 올라간다.
      그 조건이 처음 깨지는 곳 바로 아래 샘플의 z 가 닿은 높이. 공중에서 천천히 흐르는 값(드리프트)은 위 구간 중앙값이 따라가서 빠진다."""
    if why != 'stop_n' or not zs:
        return None
    n = len(zs)
    sm = [sum(dfz[max(0, i - n_avg + 1):i + 1]) / len(dfz[max(0, i - n_avg + 1):i + 1]) for i in range(n)]
    i = n - 1
    while i > 0:
        above = sorted(dfz[j] for j in range(i) if zs[i] < zs[j] <= zs[i] + win_mm)
        if not above:
            break
        if sm[i] - above[len(above) // 2] < rise:
            return zs[min(i + 1, n - 1)]
        i -= 1
    return zs[0]


def spikes(pts, jump, z_empty):
    """옆 점(양쪽 중 높은 쪽)보다 jump 넘게 높은 점의 번호. 잘못 닿음은 항상 실제보다 높게 나온다. 빈 곳은 z_empty 로 본다."""
    z = [p['z_contact'] if p['z_contact'] is not None else z_empty for p in pts]
    return [p['point'] for i, p in enumerate(pts)
            if p['z_contact'] is not None and len(z) > 1 and z[i] - max(z[max(0, i - 1):i] + z[i + 1:i + 2]) > jump]


def rising(zs, fzs, ref, stop_n, rise):
    """마지막 샘플이 닿음인가: 공중 기준보다 stop_n 이상 크고, 바로 위 1~4 mm 중앙값보다도 rise 이상 커야 함 (2026-12-16).
    184257 x 570: 다시 재려고 올라온 직후 공중에서 힘이 천천히 2 N 변해, 기준만 보면 모래 위에서 멈췄다. 기준보다 2·stop_n 크면 천천히 늘었어도 닿음."""
    d = fzs[-1] - ref
    if d < stop_n or d >= 2 * stop_n:
        return d >= stop_n
    above = [f for z, f in zip(zs, fzs) if zs[-1] + 1.0 <= z <= zs[-1] + 4.0]
    return len(above) < 3 or fzs[-1] - st.median(above) >= rise


def find_contact(zs, dfz, thr, n_hit):
    """|ΔFz| 가 thr 이상으로 n_hit 개 연속인 첫 샘플의 z. 없으면 None (부호는 실기에서 +로 나왔지만 절댓값으로 본다)."""
    run = 0
    for i, v in enumerate(dfz):
        run = run + 1 if abs(v) >= thr else 0
        if run >= n_hit:
            return zs[i - n_hit + 1]
    return None


def main(args=None):
    # Ctrl+C 뒤에도 서비스를 부를 수 있게 rclpy 신호 처리를 끈다 (기본은 Ctrl+C 때 context 를 닫아 정지·반납 명령이 안 감)
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    pn = Node('flatten_surface_probe')
    p = pn.declare_parameter
    xs = [float(v) for v in p('xs', [610.0, 590.0, 545.0, 525.0]).value]
    vel = float(p('vel', 1.0).value)
    air_mm = float(p('air_mm', 2.0).value)
    air_skip = float(p('air_skip_mm', 0.5).value)   # 출발 직후 가속 구간은 기준에서 뺀다 (실기 172924: x 590 공중 σ 0.48)
    n_stop = int(p('n_stop', 3).value)              # stop_n 도 연속 샘플로 판단 (실기 172924: x 545 한 샘플 −2.3 N 으로 멈춤)
    thr = float(p('thr_n', 0.5).value)
    n_hit = int(p('n_hit', 5).value)
    stop_n = float(p('stop_n', 1.0).value)   # 2.0 → 1.0 (사용자 2026-12-13: 민감도 높여 모래를 덜 누름)
    rise_n = float(p('rise_n', 0.4).value)   # 바로 위 1~4 mm 보다 이만큼 커야 닿음 (실측 힘 기록 재생: 닿은 165점 늦어짐 0)
    fmax = float(p('force_max_n', 20.0).value)
    floor_z = float(p('floor_z', 6.2).value)
    floor_margin = float(p('floor_margin', 1.0).value)
    gap_s = float(p('gap_s', 0.1).value)            # 하강 중 이 시간 넘게 값이 없으면 정지 (읽기 대기 시간도 이 값)
    gap_abort_s = float(p('gap_abort_s', 5.0).value)
    v_move = float(p('vel_move', 100.0).value)   # 40 → 100 (2026-12-16), 20 → 40 (점 사이 공중 이동, 사용자 2026-12-13)
    near_mm = float(p('near_mm', 10.0).value)
    near_n = float(p('near_n', 0.5).value)
    v_near = float(p('vel_near', 20.0).value)
    recheck_mm = float(p('recheck_mm', 5.0).value)
    log_root = os.path.expanduser(p('log_root', '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten').value)
    cfg = core.load_config(p('config', '').value or None)
    conf = dict(xs=xs, vel=vel, air_mm=air_mm, thr_n=thr, n_hit=n_hit, stop_n=stop_n, rise_n=rise_n, force_max_n=fmax,
                floor_z=floor_z, floor_margin=floor_margin, vel_move=v_move, gap_s=gap_s, gap_abort_s=gap_abort_s,
                near_mm=near_mm, near_n=near_n, vel_near=v_near, recheck_mm=recheck_mm)
    log = RunLog(log_root, 's04', 'surf', 'EXP-F06-SURF', ' '.join(sys.argv), conf)
    log.open_samples(['t', 'point', 'x_cmd', 'phase', *[f'tcp_{a}' for a in POSE], *[f'ext_{a}' for a in FT],
                      'jw_fz', 'dfz'])
    print(f'[surf] 로그 폴더: {log.dir}')
    from paving_flatten import tool_frame as tf
    from paving_flatten.robot import RealRobot
    r = tf.TipRobot(RealRobot(cfg['srv_prefix']), 'scraper')   # 자세 = V5 날 끝 (GripperDA_v1 − 4.7). 툴·TCP 는 확인만
    t0 = time.monotonic()
    points, result = [], 'error'

    def jw_fz():
        j = getattr(r, 'last_joint', None)
        return core.joint_wrench(j[:6], j[12:18], cfg['plate']['tcp_length_mm'])[2] if j else None

    def rec(k, xc, phase, fz0, timeout=None):
        pose, ext = r.read(timeout)
        if pose is None:
            return None
        b = jw_fz()
        dfz = ext[2] - fz0
        log.add([round(time.monotonic() - t0, 4), k, xc, phase, *[round(v, 3) for v in pose],
                 *[round(v, 4) for v in ext], '' if b is None else round(b, 4), round(dfz, 4)])
        return pose, ext, b

    def still(k, xc, sec=1.0, n_min=5):
        """정지 기준값: sec 동안 모으되, 응답 지연(최대 약 3 s, E18)으로 n_min 개가 안 모이면 gap_abort_s 까지 더 기다린다.
        (161536: 점 23 기준 1 s 동안 응답 0 → 측정 전체 실패, 2026-12-13 수정)"""
        vals, misses = [], 0
        t_s = time.monotonic()
        while True:
            now = time.monotonic()
            if now - t_s >= sec and len(vals) >= n_min:
                break
            if now - t_s >= max(sec, gap_abort_s):
                break
            s = rec(k, xc, 'base', 0.0)
            if s is None:
                misses += 1
                continue
            vals.append(s[1])
        if misses:
            log.event('WARN', f'[surf] 점 {k} x {xc:.0f}: 기준값 모으는 중 응답 없음 {misses}번, {time.monotonic() - t_s:.1f} s 동안 {len(vals)}개')
        if not vals:
            raise RuntimeError(f'read_data_rt 응답 없음 ({gap_abort_s:.0f} s 동안 기준값 0개)')
        return [st.mean(v[i] for v in vals) for i in range(6)]

    try:
        missing = r.wait()
        if missing:
            raise RuntimeError(f'서비스 없음: {missing}')
        bad, info = r.check_fixed()
        if bad:
            raise RuntimeError(bad)
        log.set_info(fixed_frame=info)
        start = r.get_pose()
        log.set_info(start_pose=start)
        z_top, z_low = start[2], floor_z + floor_margin
        if z_top - air_mm <= z_low:
            raise RuntimeError(f'시작 z {z_top:.1f} 이 너무 낮음 (바닥 한계 {z_low:.1f} + 공중 {air_mm} mm 보다 높아야 함)')
        if any(x < 360 or x > 660 for x in xs):
            raise RuntimeError(f'x 점 {xs} 은 360~660 안이어야 함 (V5 IK 20261214_v5_ik: 355~665 해 있음)')
        print(f'[surf] 시작 {[round(v, 1) for v in start]}, 점 x {xs}, {vel} mm/s 로 z {z_low:.1f} 까지')
        for i in range(3, 0, -1):
            print(f'[surf] {i}초 뒤 시작 (Ctrl+C 취소)')
            time.sleep(1.0)
        todo, prev = [(k, xc, False) for k, xc in enumerate(xs, 1)], None   # (번호, x, 다시 재기인가), prev = 앞 점 높이
        checked = recheck_mm <= 0
        while todo or not checked:
            if not todo:   # 다 잰 뒤 한 번만: 옆 점보다 크게 높은 점 다시 재기
                checked = True
                ks = spikes(points, recheck_mm, z_low)
                if ks:
                    log.event('INFO', f'[surf] 옆 점보다 {recheck_mm:g} mm 넘게 높은 점 다시 잼: x {[xs[k - 1] for k in ks]}')
                todo = [(k, xs[k - 1], True) for k in ks]
                continue
            k, xc, again = todo.pop(0)
            z0 = z_top if again or prev is None or near_mm <= 0 else min(z_top, prev + near_mm)   # 천천히 내려가기 시작하는 높이
            top = [xc, start[1], z_top, *start[3:]]
            r.move_line(top, v_move, 150.0, wait=True)
            base = still(k, xc)
            fz0 = base[2]
            near_hit = None   # 시작부터 닿음 → 다시 재기
            if z0 < z_top:
                r.move_line([xc, start[1], z0, *start[3:]], v_near, 100.0, wait=False)
                while r.is_moving():
                    s = rec(k, xc, 'near', fz0, gap_s)
                    if s is None or sum((e - t) ** 2 for e, t in zip(s[1][:3], base[:3])) ** 0.5 > fmax / 2:
                        r.stop(1)
                        near_hit = '빠른 하강 중 ' + ('값 끊김' if s is None else '힘 증가')
                        break
            down = [xc, start[1], z_low, *start[3:]]
            if near_hit is None:
                r.move_line(down, vel, 10.0, wait=False)
            zs, fzs, bfz, why, over = [], [], [], 'floor', 0
            in_air = lambda z: z0 - air_mm - air_skip < z <= z0 - air_skip  # noqa: E731
            last_ok, paused, gaps, t_chk = time.monotonic(), None, [], time.monotonic()
            while near_hit is None:
                s = rec(k, xc, 'down', fz0, gap_s)
                now = time.monotonic()
                if s is None:   # 값 끊김 → 정지 (정지 명령이 실패하면 다음 바퀴에 다시)
                    if paused is None and now - last_ok > gap_s and r.stop(1):
                        paused = {'t': last_ok, 'z': zs[-1] if zs else None}
                    if now - last_ok > gap_abort_s:
                        r.stop(1)
                        raise RuntimeError(f'힘 값 {now - last_ok:.1f} s 끊김 — 점 {k} x {xc:.0f} 포기')
                    continue
                pose, ext, b = s
                last_ok = now
                mag = (sum((e - t) ** 2 for e, t in zip(ext[:3], base[:3]))) ** 0.5
                zs.append(pose[2])
                fzs.append(ext[2])
                bfz.append(b)
                if z0 < z_top and pose[2] > z0 - air_mm - air_skip:   # 공중이어야 할 구간: 처음 0.5 mm 평균보다 최근 0.3 mm 평균이 커지면 이미 닿은 것
                    head = [f for z, f in zip(zs, fzs) if z0 - air_skip - 0.5 < z <= z0 - air_skip]
                    tail = [f for z, f in zip(zs, fzs) if z <= z0 - air_skip - 0.5 and z < pose[2] + 0.3]
                    if mag > fmax / 2 or (len(head) >= 3 and len(tail) >= 3 and st.mean(tail) - st.mean(head) >= near_n):
                        r.stop(1)
                        near_hit = '공중 구간에서 힘 증가'
                        break
                if mag > fmax:
                    r.stop(1)
                    why = f'force {mag:.1f}'
                    break
                air = [f for z, f in zip(zs, fzs) if in_air(z)]
                if len(air) >= 3 and pose[2] <= z0 - air_mm - air_skip:   # 공중 기준 구간을 지난 뒤에만 멈춤 판정
                    ref = st.mean(air)
                    over = over + 1 if rising(zs, fzs, ref, stop_n, rise_n) else 0   # + 방향(위로 미는 힘)만. 133400 x 630: 통신 공백 뒤 ±2.8 N 흔들림에 멈춤
                    if over >= n_stop:
                        r.stop(1)
                        why = 'stop_n'
                        break
                if paused is not None:   # 값이 돌아옴: 멈춤 판정을 지났으니 이어서 내려감
                    g = {'dur_s': round(now - paused['t'], 3), 'z_before': paused['z'], 'z_after': round(pose[2], 3)}
                    gaps.append(g)
                    log.event('WARN', f'[surf] 점 {k} x {xc:.0f}: 값 끊김 {g["dur_s"]} s → 정지 후 이어감 (z {g["z_before"]} → {g["z_after"]})')
                    paused = None
                    if pose[2] > z_low + 0.05:
                        r.move_line(down, vel, 10.0, wait=False)
                        t_chk = time.monotonic()
                    continue
                if pose[2] <= z_low + 0.3 or now - t_chk > 1.0:   # 동작 확인은 1 s 마다·하한 근처에서만 (호출이 길게 막히는 것 줄임)
                    t_chk = now
                    if not r.is_moving():
                        break
            time.sleep(0.3)
            if near_hit:
                log.event('INFO', f'[surf] 점 {k} x {xc:.0f}: z {z0:.1f} 에서 시작했으나 {near_hit} → z {z_top:.1f} 부터 다시 잼')
                r.move_line(top, 60.0, 100.0, wait=True)
                todo.insert(0, (k, xc, True))
                continue
            air = [f for z, f in zip(zs, fzs) if in_air(z)] or [fz0]
            ref = st.mean(air)
            dfz = [f - ref for f in fzs]
            below = [i for i, z in enumerate(zs) if z <= z0 - air_mm - air_skip]   # 기준 구간 아래에서만 닿음 판정
            zc_old = find_contact([zs[i] for i in below], [dfz[i] for i in below], thr, n_hit)   # 예전 판정 (비교 기록용)
            zc = find_contact_back([zs[i] for i in below], [dfz[i] for i in below], why)
            bz = [b for b in bfz if b is not None]
            air_b = [b for z, b in zip(zs, bfz) if b is not None and in_air(z)]
            pt = {'point': k, 'x': xc, 'z_start': round(z0, 2), 'again': again, 'z_contact': zc, 'z_contact_old': zc_old, 'above_floor_mm': None if zc is None else zc - floor_z,
                  'stop_reason': why, 'z_min': min(zs) if zs else None, 'dfz_max': max(dfz, key=abs) if dfz else None,
                  'air_fz_sd': st.pstdev(air) if len(air) > 1 else None,
                  'jw_dfz_max': (max(bz) - st.mean(air_b)) if bz and air_b else None,
                  'gaps': len(gaps), 'gap_max_s': max((g['dur_s'] for g in gaps), default=None),
                  'gap_dz_max': max((g['z_before'] - g['z_after'] for g in gaps if g['z_before'] is not None), default=None)}
            old = next((i for i, q in enumerate(points) if q['point'] == k), None)
            if old is None:
                points.append(pt)
            else:   # 튀는 점을 다시 잰 값: 낮은 쪽을 쓰고 두 값을 모두 남김
                z1, z2 = points[old]['z_contact'], zc
                low = pt if why == 'floor' or (z2 is not None and z2 < z1) else points[old]
                points[old] = dict(low, recheck=[z1, z2])
                log.event('INFO', f"[surf] 점 {k} x {xc:.0f} 다시 잰 값: {z1:.2f} → {'없음(빈 곳)' if z2 is None else f'{z2:.2f}'}, 쓰는 값 {low['z_contact']}")
            prev = zc if zc is not None else (z_low if why == 'floor' else None)
            gap_txt = '' if not gaps else f" (최대 {pt['gap_max_s']} s, 끊김 중 내려감 최대 {pt['gap_dz_max'] or 0:.2f} mm)"
            msg = (f"[surf] {k}/{len(xs)} x {xc:.0f}: 닿은 z {'없음' if zc is None else f'{zc:.2f}'}"
                   f"{'' if zc is None else f' (스터드 위 {zc - floor_z:.1f} mm)'} · 멈춘 이유 {why}, 최저 z {pt['z_min']:.2f}, "
                   f"ΔFz 최대 {pt['dfz_max']:.2f} N, 공중 Fz σ {pt['air_fz_sd'] or 0:.3f}, 끊김 정지 {len(gaps)}회{gap_txt}")
            print(msg)
            log.event('INFO', msg)
            r.move_line(top, 60.0, 100.0, wait=True)   # 점 끝나고 공중으로 올라감 5 → 20 → 60 mm/s
            if why.startswith('force'):
                raise RuntimeError(f'힘 한계 정지 ({why} N) — 남은 점 생략')
        r.move_line([start[0], start[1], z_top, *start[3:]], v_move, 150.0, wait=True)
        result = 'ok'
    except KeyboardInterrupt:
        result = 'user_stop'
        try:
            r.stop(1)
        except Exception:  # noqa: BLE001
            pass
    except Exception as e:  # noqa: BLE001
        result = f'error: {e}'
        print(f'[surf] 오류: {e}')
        try:
            r.stop(1)
            pose = r.get_pose()
            time.sleep(0.5)
            r.move_line([pose[0], pose[1], max(pose[2], start[2]), *pose[3:]], 5.0, 20.0, wait=True)
        except Exception:  # noqa: BLE001
            pass
    finally:
        zc = [pt['z_contact'] for pt in points if pt['z_contact'] is not None]
        summary = {'points': points, 'z_contact_mean': st.mean(zc) if zc else None,
                   'z_contact_range': (min(zc), max(zc)) if zc else None}
        log.finish(result, summary)
        if zc:
            print(f"[surf] 닿은 높이 평균 z {summary['z_contact_mean']:.2f} (스터드 위 {summary['z_contact_mean'] - floor_z:.1f} mm), "
                  f"범위 {min(zc):.2f}~{max(zc):.2f}")
        print(f'[surf] 결과={result} 로그: {log.dir}')
        if zc:
            try:
                from paving_flatten.surface_report import report
                print(report(log.dir))
            except Exception as ex:  # noqa: BLE001  보고 실패는 측정 결과에 영향 없음
                print(f'[surf] x 방향 보고 실패: {ex}')
        r.close()
        pn.destroy_node()
        rclpy.try_shutdown()
    if result != 'ok':
        sys.exit(1)


if __name__ == '__main__':
    main()
