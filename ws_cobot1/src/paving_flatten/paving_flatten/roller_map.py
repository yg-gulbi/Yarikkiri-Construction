"""롤러(V6 Ø64 × 24) 로 윗면 높이 재기 — 시험 ROLL-1·2·3 용 (2026-12-13, 실기 미검증).

롤러는 손으로 그리퍼에 쥐여 주고(거치대·자동 집기 아직 없음), 로봇을 시작 x·y 의 공중에 둔 뒤 실행한다.
x 는 위치제어, z 는 힘제어 (두산 task_compliance_ctrl → set_desired_force). 굴리는 동안 TCP z = 바퀴 맨 아래 높이.

mode
  air  (ROLL-1a) 공중에서 순응제어만 켜고(3 s) 끄고(2 s) z 가 튀는지. 힘제어 없음, 닿지 않음.
  hold (ROLL-1b) 지금 x·y 에서 내려가 닿은 뒤 힘제어를 hold_s 동안. 힘 방향 부호 확인 (들리면 lift 로 멈춤).
  roll (ROLL-2·3) 측정선(lanes: 시작 y 에 더하는 값)마다: 시작 x 에서 닿음 → 힘제어 → x_end 까지 굴림 → 해제 → 위로.
       repeat 2 면 같은 줄을 두 번 (밀린 양 비교, ROLL-3).
닿음 판정: surface_probe 와 같은 방식 (공중 기준 대비 Fz 가 stop_n 이상 n_stop 샘플 연속).
안전 (샘플마다, roller_profile.guard): 힘 크기 > force_max_n, z < floor_z + floor_margin, 닿은 z 아래 sink_mm, 위 lift_mm.
  값 끊김 > gap_s 이면 x 이동을 멈추고 기다림, gap_abort_s 넘으면 중단. 오류·Ctrl+C 에도 힘제어·순응제어를 반드시 해제.
로그: logs/flatten/<시각>_s05_roll/ (samples.csv, summary.json: 줄마다 닿은 z, 힘·z 흔들림, 1 mm 곡선)

ros2 run paving_flatten roller_map --ros-args -p mode:=air
ros2 run paving_flatten roller_map --ros-args -p mode:=hold -p force_n:=1.0
ros2 run paving_flatten roller_map --ros-args -p mode:=roll -p x_end:=420.0 -p force_n:=2.0 -p lanes:="[0.0]" -p repeat:=2
"""
import os
import statistics as st
import sys
import time

from paving_flatten import roller_profile as rp

FT = ['fx', 'fy', 'fz', 'mx', 'my', 'mz']
POSE = ['x', 'y', 'z', 'rx', 'ry', 'rz']
COLS = ['t', 'lane', 'pass', 'phase', *[f'tcp_{a}' for a in POSE], *[f'ext_{a}' for a in FT], 'dfz', 'force_on']


class Session:
    """로봇 순서와 안전 확인. r: RealRobot (또는 시험용 가짜), log: RunLog, c: 설정 dict."""

    def __init__(self, r, log, c, say=print):
        self.r, self.log, self.c, self.say = r, log, c, say
        self.t0 = time.monotonic()
        self.comp = self.force = False   # 켜져 있는지 (finally 에서 해제)
        self.lane = self.k = 0

    def rec(self, phase, fz0, timeout=None):
        pose, ext = self.r.read(timeout)
        if pose is None:
            return None
        self.log.add([round(time.monotonic() - self.t0, 4), self.lane, self.k, phase, *[round(v, 3) for v in pose],
                      *[round(v, 4) for v in ext], round(ext[2] - fz0, 4), int(self.force)])
        return pose, ext

    def still(self, phase, sec=1.0, n_min=5):
        vals, t_s = [], time.monotonic()
        while True:
            el = time.monotonic() - t_s
            if (el >= sec and len(vals) >= n_min) or el >= max(sec, self.c['gap_abort_s']):
                break
            s = self.rec(phase, 0.0)
            if s:
                vals.append(s)
        if not vals:
            raise RuntimeError('read_data_rt 응답 없음 (기준값 0개)')
        return [st.mean(p[i] for p, _ in vals) for i in range(6)], [st.mean(e[i] for _, e in vals) for i in range(6)]

    def engage(self):
        c = self.c
        if not self.r.compliance_on(c['stx'], 0, 0.2):
            raise RuntimeError('task_compliance_ctrl 실패')
        self.comp = True
        time.sleep(0.3)
        fd = [0.0, 0.0, c['fz_sign'] * c['force_n'], 0.0, 0.0, 0.0]
        if not self.r.force_on(fd, [0, 0, 1, 0, 0, 0], 0, 0.3, 0):
            raise RuntimeError(f'set_desired_force 실패 (fd {fd})')
        self.force = True
        self.log.event('INFO', f'[roll] 힘제어 켬 fd {fd}, stx {c["stx"]}')
        time.sleep(0.5)

    def release(self):
        """힘제어 → 순응제어 순서로 해제. 실패해도 둘 다 시도."""
        ok = True
        if self.force:
            ok &= bool(self.r.force_off(0.3))
            self.force = False
            time.sleep(0.4)
        if self.comp:
            ok &= bool(self.r.compliance_off())
            self.comp = False
            time.sleep(0.3)
        self.log.event('INFO' if ok else 'ERROR', f'[roll] 힘·순응제어 해제 {"ok" if ok else "실패"}')
        return ok

    def touchdown(self, x, y, z_top, rot, base):
        """z_top 에서 vel 로 내려가 닿은 z. 하한까지 안 닿으면 None."""
        c = self.c
        z_low = c['floor_z'] + c['floor_margin']
        down = [x, y, z_low, *rot]
        self.r.move_line(down, c['vel_down'], 10.0, wait=False)
        over, z_first, last_ok, paused, t_chk = 0, None, time.monotonic(), False, time.monotonic()
        while True:
            s = self.rec('down', base[2], c['gap_s'])
            now = time.monotonic()
            if s is None:
                if not paused and now - last_ok > c['gap_s'] and self.r.stop(1):
                    paused = True
                if now - last_ok > c['gap_abort_s']:
                    self.r.stop(1)
                    raise RuntimeError(f'힘 값 {now - last_ok:.1f} s 끊김 (내려가는 중)')
                continue
            pose, ext = s
            last_ok = now
            mag = sum((e - b) ** 2 for e, b in zip(ext[:3], base[:3])) ** 0.5
            if mag > c['force_max_n']:
                self.r.stop(1)
                raise RuntimeError(f'내려가는 중 힘 한계 {mag:.1f} N')
            over = over + 1 if ext[2] - base[2] >= c['stop_n'] else 0
            if over == 1:
                z_first = pose[2]   # 연속 구간의 첫 샘플 = 닿은 높이 (멈춘 샘플은 n_stop 만큼 더 내려간 값)
            if over >= c['n_stop']:
                self.r.stop(1)
                return z_first
            if paused:
                paused = False
                self.r.move_line(down, c['vel_down'], 10.0, wait=False)
                continue
            if pose[2] <= z_low + 0.3 or now - t_chk > 1.0:
                t_chk = now
                if not self.r.is_moving():
                    return None

    def follow(self, phase, z_c, base, target=None, hold_s=None):
        """힘제어 중 기록. target 이 있으면 그 자세까지 이동, 없으면 hold_s 동안. 반환 (샘플 [(x, z, dfz)], 멈춘 이유)."""
        c = self.c
        lim = dict(fmax=c['force_max_n'], sink=c['sink_mm'], lift=c['lift_mm'], z_low=c['floor_z'] + c['floor_margin'])
        t_max = None
        if target:
            self.r.move_line(target, c['vel'], 10.0, wait=False)
            # 힘제어 중 동작 상태가 끝나지 않는 경우 대비 (실기 미확인): 예상 시간 × 2 + 10 s 넘으면 정지
            t_max = abs(target[0] - self.r.get_pose()[0]) / c['vel'] * 2 + 10.0
        out, t_s, last_ok, paused, t_chk = [], time.monotonic(), time.monotonic(), False, time.monotonic()
        while True:
            s = self.rec(phase, base[2], c['gap_s'])
            now = time.monotonic()
            if s is None:
                if target and not paused and now - last_ok > c['gap_s'] and self.r.stop(1):
                    paused = True
                if now - last_ok > c['gap_abort_s']:
                    self.r.stop(1)
                    return out, f'gap {now - last_ok:.1f}s'
                continue
            pose, ext = s
            last_ok = now
            mag = sum((e - b) ** 2 for e, b in zip(ext[:3], base[:3])) ** 0.5
            out.append((pose[0], pose[2], ext[2] - base[2]))
            why = rp.guard(pose[2], mag, z_c, lim)
            if why:
                self.r.stop(1)
                return out, why
            if paused:
                paused = False
                self.r.move_line(target, c['vel'], 10.0, wait=False)
                continue
            if hold_s is not None and now - t_s >= hold_s:
                return out, 'done'
            if t_max is not None and now - t_s > t_max:
                self.r.stop(1)
                return out, f'timeout {t_max:.0f}s'
            if target and now - t_chk > 1.0:
                t_chk = now
                if not self.r.is_moving():
                    return out, 'done'


def lane_result(lane, k, y, z_c, out, why, x0, x1, t):
    xs, zs, dfz = [o[0] for o in out], [o[1] for o in out], [o[2] for o in out]
    return dict(lane=lane, **{'pass': k}, y=round(y, 2), x_from=x0, x_to=x1, z_contact=None if z_c is None else round(z_c, 3),
                stop=why, n=len(out), dur_s=round(t, 1), dfz=rp.stats(dfz), z=rp.stats(zs),
                x_reached=round(xs[-1], 1) if xs else None, profile=rp.bin_profile(xs, zs) if x1 is not None else [])


def run(r, log, c, mode, say=print):
    """mode 순서 실행. 반환 (결과 문자열, 줄 결과 목록). 예외가 나도 힘·순응제어는 해제한다."""
    s = Session(r, log, c, say)
    rows, result = [], 'error'
    start = None
    try:
        missing = r.wait() + r.wait_force()
        if missing:
            raise RuntimeError(f'서비스 없음: {missing}')
        bad = r.check_tool_tcp(c['tool_name'], c['tcp_name'])
        if bad:
            raise RuntimeError(bad)
        start = r.get_pose()
        log.set_info(start_pose=start)
        z_top, rot = start[2], start[3:]
        if mode == 'air':
            p0, _ = s.still('air_before', 1.0)
            s.lane, s.k = 0, 1
            if not r.compliance_on(c['stx'], 0, 0.2):
                raise RuntimeError('task_compliance_ctrl 실패')
            s.comp = True
            p1, _ = s.still('air_comp', 3.0)
            s.release()
            p2, _ = s.still('air_after', 2.0)
            dz = [round(p1[2] - p0[2], 3), round(p2[2] - p0[2], 3)]
            rows.append(dict(mode='air', z_before=round(p0[2], 3), dz_comp=dz[0], dz_after=dz[1],
                             dxy_comp=round(((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2) ** 0.5, 3)))
            say(f'[roll] 공중 순응제어: 켠 뒤 z {dz[0]:+.3f}, 끈 뒤 z {dz[1]:+.3f} mm (기준 ROLL-1a: |Δz| < 1)')
            result = 'ok'
            return result, rows
        if z_top - c['air_mm'] <= c['floor_z'] + c['floor_margin']:
            raise RuntimeError(f'시작 z {z_top:.1f} 이 너무 낮음')
        x0 = start[0]
        if not c['x_min'] <= x0 <= c['x_max'] or (mode == 'roll' and not c['x_min'] <= c['x_end'] <= c['x_max']):
            raise RuntimeError(f'x {x0:.1f} → {c["x_end"]:.1f} 는 {c["x_min"]}~{c["x_max"]} 안이어야 함 (Ø64 바퀴는 끝벽에 약 29 mm 앞까지)')
        lanes = c['lanes'] if mode == 'roll' else [0.0]
        for li, dy in enumerate(lanes, 1):
            for k in range(1, (c['repeat'] if mode == 'roll' else 1) + 1):
                s.lane, s.k = li, k
                y = start[1] + dy
                top = [x0, y, z_top, *rot]
                r.move_line(top, c['vel_move'], 40.0, wait=True)
                _, base = s.still('base', 1.0)
                t1 = time.monotonic()
                z_c = s.touchdown(x0, y, z_top, rot, base)
                if z_c is None:
                    rows.append(lane_result(li, k, y, None, [], 'no_contact', x0, None, 0))
                    say(f'[roll] 줄 {li} y {y:.1f}: 하한까지 닿지 않음 → 건너뜀')
                    r.move_line(top, 20.0, 40.0, wait=True)
                    continue
                s.engage()
                if mode == 'hold':
                    out, why = s.follow('hold', z_c, base, hold_s=c['hold_s'])
                    x1 = None
                else:
                    out, why = s.follow('roll', z_c, base, target=[c['x_end'], y, z_c, *rot])
                    x1 = c['x_end']
                s.release()
                r.move_line(top, 20.0, 40.0, wait=True)
                row = lane_result(li, k, y, z_c, out, why, x0, x1, time.monotonic() - t1)
                rows.append(row)
                d = row['dfz'] or {}
                say(f"[roll] 줄 {li} 회 {k} y {y:.1f}: 닿은 z {z_c:.2f}, 멈춘 이유 {why}, 샘플 {row['n']}, "
                    f"ΔFz 평균 {d.get('mean', 0):.2f} σ {d.get('sd', 0):.2f} N, z 범위 {(row['z'] or {}).get('min')}~{(row['z'] or {}).get('max')}")
                if why != 'done':
                    raise RuntimeError(f'줄 {li} 중단: {why}')
        r.move_line([x0, start[1], z_top, *rot], c['vel_move'], 40.0, wait=True)
        result = 'ok'
    except KeyboardInterrupt:
        result = 'user_stop'
        _stop(r)
    except Exception as e:  # noqa: BLE001
        result = f'error: {e}'
        say(f'[roll] 오류: {e}')
        _stop(r)
    finally:
        if s.force or s.comp:
            s.release()
        if result != 'ok' and start is not None:
            try:
                pose = r.get_pose()
                r.move_line([pose[0], pose[1], max(pose[2] + 5.0, start[2]), *pose[3:]], 5.0, 20.0, wait=True)
            except Exception:  # noqa: BLE001
                pass
    return result, rows


def _stop(r):
    try:
        r.stop(1)
    except Exception:  # noqa: BLE001
        pass


def main(args=None):
    import rclpy
    from rclpy.signals import SignalHandlerOptions
    from rclpy.node import Node
    from paving_flatten import core
    from paving_flatten.run_log import RunLog
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    pn = Node('flatten_roller_map')
    p = lambda n, v: pn.declare_parameter(n, v).value  # noqa: E731
    mode = p('mode', 'air')
    c = dict(
        tool_name=p('tool_name', 'Roller Weight'), tcp_name=p('tcp_name', 'ROLLER'),   # 펜던트에 이 이름으로 등록 (실측 질량, TCP = 바퀴 맨 아래)
        force_n=float(p('force_n', 1.0)), fz_sign=float(p('fz_sign', -1.0)),          # 두산 예제: 베이스 −Z 로 누름. hold 로 먼저 확인
        stx=[float(v) for v in p('stx', [3000.0, 3000.0, 500.0, 200.0, 200.0, 200.0])],
        vel=float(p('vel', 5.0)), vel_down=float(p('vel_down', 1.0)), vel_move=float(p('vel_move', 40.0)),
        x_end=float(p('x_end', 420.0)), lanes=[float(v) for v in p('lanes', [0.0])], repeat=int(p('repeat', 1)),
        hold_s=float(p('hold_s', 5.0)), x_min=float(p('x_min', 392.0)), x_max=float(p('x_max', 638.0)),
        stop_n=float(p('stop_n', 1.0)), n_stop=int(p('n_stop', 3)), air_mm=float(p('air_mm', 2.0)),
        force_max_n=float(p('force_max_n', 20.0)), sink_mm=float(p('sink_mm', 4.0)), lift_mm=float(p('lift_mm', 3.0)),
        floor_z=float(p('floor_z', 6.2)), floor_margin=float(p('floor_margin', 1.0)),
        gap_s=float(p('gap_s', 0.1)), gap_abort_s=float(p('gap_abort_s', 5.0)))
    log_root = os.path.expanduser(p('log_root', '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten'))
    cfg = core.load_config(p('config', '') or None)
    tid = {'air': 'EXP-F06-ROLL-1a', 'hold': 'EXP-F06-ROLL-1b', 'roll': 'EXP-F06-ROLL-2'}.get(mode, 'EXP-F06-ROLL')
    if mode not in ('air', 'hold', 'roll'):
        print(f'[roll] mode 는 air / hold / roll: {mode!r}')
        return 1
    log = RunLog(log_root, 's05', 'roll', tid, ' '.join(sys.argv), dict(c, mode=mode))
    log.open_samples(COLS)
    print(f'[roll] 로그 폴더: {log.dir}  mode {mode}')
    from paving_flatten.robot import RealRobot
    r = RealRobot(cfg['srv_prefix'])
    for i in range(3, 0, -1):
        print(f'[roll] {i}초 뒤 시작 (Ctrl+C 취소)')
        time.sleep(1.0)
    say = lambda m: (print(m), log.event('INFO', m))  # noqa: E731
    result, rows = run(r, log, c, mode, say)
    log.finish(result, {'mode': mode, 'rows': rows})
    print(f'[roll] 결과={result} 로그: {log.dir}')
    r.close()
    pn.destroy_node()
    rclpy.try_shutdown()
    return 0 if result == 'ok' else 1


if __name__ == '__main__':
    raise SystemExit(main())
