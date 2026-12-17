"""롤러(V6 Ø64 × 24) 로 윗면 높이 재기 — 시험 ROLL-1·2·3 용 (2026-12-13, 실기 미검증).

롤러는 scraper_pick tool:=roller (run_drag:=false return_scraper:=false) 로 집어 시작점 공중에 둔 뒤 실행하고,
끝나면 scraper_pick tool:=roller mode:=return 으로 반납한다 (2026-12-14).
툴·TCP (2026-12-15): 컨트롤러 선택을 바꾸지 않는다. 팀 고정 Tool Weight · GripperDA_v1 인지 확인만 하고(tool_frame.TipRobot.check_fixed),
자세는 tool_frame 이 바퀴 맨 아래 기준으로 바꿔 주고받는다 (GripperDA_v1 + 35.3 mm). 로그 tcp_* = 바퀴 맨 아래.
x 는 위치제어, z 는 힘제어 (두산 task_compliance_ctrl → set_desired_force). 롤러 무게(0.05 kg)는 툴 무게에 없으므로 힘은 공중 기준 대비로 본다.

mode
  air  (ROLL-1a) 공중에서 순응제어만 켜고(3 s) 끄고(2 s) z 가 튀는지. 힘제어 없음, 닿지 않음.
  hold (ROLL-1b) 지금 x·y 에서 내려가 닿은 뒤 힘제어를 hold_s 동안. 힘 방향 부호 확인 (들리면 lift 로 멈춤).
  roll (ROLL-2·3) 측정선(lanes: 시작 y 에 더하는 값)마다: 시작 x 에서 닿음 → 힘제어 → x_end 까지 굴림 → 해제 → 위로.
       repeat 2 면 같은 줄을 두 번 (밀린 양 비교, ROLL-3).
  rt_air / rt (2026-12-17) 두산 힘제어 대신 앞·위아래 속도를 실시간으로 보냄 (roller_rt.py). rt 는 rt_air 공중 시험에 합격한 뒤에만.
닿음 판정 (2026-12-15): 움직이기 시작하면 닿지 않아도 Fz 가 0~1.5 N 올라간다 → 내려가는 중 힘이 일정해지면(1~3 s) 그때를 0점으로 다시 잡고,
  거기서 stop_n 이상 n_stop 샘플 연속이면 닿음. 다시 잡기 전에는 정지 0점 대비 stop_n + PRE_ZERO_EXTRA_N 이상이면 닿음. 로그 dfz 는 정지 0점 대비 그대로.
출발 대기 (roll): 힘제어를 켠 뒤 z 가 0.5 s 사이 settle_mm 안으로 멈추면 출발 (phase settle). settle_max_s 안에 안 멈추면 중단.
안전 (샘플마다, roller_profile.guard): 힘 크기 > force_max_n, 닿은 z 아래 sink_mm, 위 lift_mm.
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

from paving_flatten import core
from paving_flatten import roller_profile as rp
from paving_flatten import roller_rt as rt

WIN_S = 0.5              # 0점·출발 대기 판정 창
ZERO_TOL_N = 0.1         # 내려가는 중 힘이 일정하다고 보는 차이
ZERO_MAX_S = 3.0         # 이때까지 안 일정해지면 마지막 창 평균을 0점으로
FORCE_STEP_MM = 30.0     # 위치별 힘(press_n): 줄을 이 길이로 나눠, 구간 앞에서 멈춘 채 지시 힘을 바꾸고 출발 (명령 중 감시가 약 0.5 s 멈추므로, 사용자 2026-12-16)
ARRIVE_MM = 5.0          # 구간 끝에 왔다고 보는 x 차이 (힘제어 중 실측 1.2 mm 못 미침)
PRE_ZERO_EXTRA_N = 2.0   # 0점을 다시 잡기 전 닿음 여유 (움직일 때 뜨는 양 실측 최대 1.5 N)

FT = ['fx', 'fy', 'fz', 'mx', 'my', 'mz']
POSE = ['x', 'y', 'z', 'rx', 'ry', 'rz']
# q1~q6·jw_*: 관절 각도와 관절 외력 토크로 직접 계산한 힘 B (2026-12-14). 컨트롤러 힘 A(ext_*)의 관절3 약 57.6° 계단 비교용.
COLS = ['t', 'lane', 'pass', 'phase', *[f'tcp_{a}' for a in POSE], *[f'ext_{a}' for a in FT], 'dfz', 'force_on',
        *[f'q{i}' for i in range(1, 7)], 'jw_fx', 'jw_fy', 'jw_fz']


class Session:
    """로봇 순서와 안전 확인. r: RealRobot (또는 시험용 가짜), log: RunLog, c: 설정 dict."""

    def __init__(self, r, log, c, say=print):
        self.r, self.log, self.c, self.say = r, log, c, say
        self.t0 = time.monotonic()
        self.f_cmd = []
        self.comp = self.force = False   # 켜져 있는지 (finally 에서 해제)
        self.lane = self.k = 0

    def rec(self, phase, fz0, timeout=None):
        pose, ext = self.r.read(timeout)
        if pose is None:
            return None
        self.log.add([round(time.monotonic() - self.t0, 4), self.lane, self.k, phase, *[round(v, 3) for v in pose],
                      *[round(v, 4) for v in ext], round(ext[2] - fz0, 4), int(self.force), *self.joint_cols()])
        return pose, ext

    def joint_cols(self):
        """[q1~q6, jw_fx, jw_fy, jw_fz]. 관절 값이 없거나 계산이 안 되면 빈칸 (측정은 계속)."""
        j = getattr(self.r, 'last_joint', None)
        if not j or len(j) < 18:
            return [''] * 9
        try:
            w = core.joint_wrench(j[:6], j[12:18], self.c.get('tcp_mm', 307.4))   # 힘 3축은 TCP 길이와 무관
        except Exception:  # noqa: BLE001
            return [round(v, 3) for v in j[:6]] + [''] * 3
        return [round(v, 3) for v in j[:6]] + [round(v, 4) for v in w[:3]]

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
        # 2026-12-15: force_bias_n = 목표에 더하는 보정(툴 무게에 없는 롤러 0.49 N + 실측 부족분), force_mode rel = 두산 DR_FC_MOD_REL(1)
        n = c['force_n'] + c.get('force_bias_n', 0.0)
        mod = 1 if c.get('force_mode', 'abs') == 'rel' else 0
        if c.get('press_n', 0.0) > 0:   # 위치별 힘: 굴리는 중 다시 보내므로 절대값만 (상대값은 다시 보낼 때 그 순간 힘이 기준이 됨)
            n, mod = self.force_at(self.r.get_pose()[0]), 0
        self.f_cmd = []
        fd = [0.0, 0.0, c['fz_sign'] * n, 0.0, 0.0, 0.0]
        if not self.r.force_on(fd, [0, 0, 1, 0, 0, 0], 0, 0.3, mod):
            raise RuntimeError(f'set_desired_force 실패 (fd {fd}, mod {mod})')
        self.force = True
        self.log.event('INFO', f'[roll] 힘제어 켬 fd {fd}, mod {mod}, stx {c["stx"]}')
        time.sleep(0.5)

    def force_at(self, x):
        """x 에서 지시할 힘 = 실제로 누를 힘 press_n + 그 자리의 가짜 힘 (공중에서 움직일 때 읽히는 힘, params.ROLL_FAKE_FZ)."""
        return self.c['press_n'] + rp.interp(self.c['fake_fz'], x)

    def stops(self, x1):
        """굴릴 구간 끝 x 목록. 위치별 힘이면 FORCE_STEP_MM 마다 나누고, 아니면 [x1] 하나."""
        x0 = self.r.get_pose()[0]
        n = int((abs(x1 - x0) - 1.0) // FORCE_STEP_MM) if self.c.get('press_n', 0.0) > 0 else 0   # 1 mm: 시작 x 의 작은 차이로 횟수가 바뀌지 않게
        d = FORCE_STEP_MM if x1 > x0 else -FORCE_STEP_MM
        return [x0 + d * i for i in range(1, n + 1)] + [x1]

    def update_force(self, x):
        """멈춘 상태에서 다음 구간의 지시 힘을 보냄. 실패하면 바로 전 힘을 유지."""
        if self.c.get('press_n', 0.0) <= 0:
            return
        n = self.force_at(x)
        ok = self.r.force_on([0.0, 0.0, self.c['fz_sign'] * n, 0.0, 0.0, 0.0], [0, 0, 1, 0, 0, 0], 0, 0.3, 0)
        self.f_cmd.append([round(x, 1), round(n, 2), bool(ok)])
        if not ok:
            self.log.event('WARN', f'[roll] x {x:.0f} 힘 변경 실패 → 바로 전 힘 유지')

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
        zero, ts, fs, t_z = None, [], [], time.monotonic()   # zero: 움직이는 중의 0점 (정지 0점 base 대비)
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
            dfz = ext[2] - base[2]
            if zero is None and not paused:
                ts.append(now)
                fs.append(dfz)
                if now - t_z >= 0.05:
                    t_z = now
                    zero = rp.steady(ts, fs, WIN_S, ZERO_TOL_N)
                    if zero is None and now - ts[0] >= ZERO_MAX_S:
                        zero = st.mean(f for t, f in zip(ts, fs) if t > now - WIN_S)
                    if zero is not None:
                        over = 0
                        self.log.event('INFO', f'[roll] 내려가는 중 0점 {zero:+.2f} N (정지 0점 대비, {now - ts[0]:.1f} s, z {pose[2]:.1f})')
            over = over + 1 if dfz >= (c['stop_n'] + PRE_ZERO_EXTRA_N if zero is None else zero + c['stop_n']) else 0
            if over == 1:
                z_first = pose[2]   # 연속 구간의 첫 샘플 = 닿은 높이 (멈춘 샘플은 n_stop 만큼 더 내려간 값)
            if over >= c['n_stop']:
                self.r.stop(1)
                return z_first
            if paused:
                paused = False
                zero, ts, fs = None, [], []   # 멈췄다 다시 움직이면 힘이 또 떠서 0점을 새로
                self.r.move_line(down, c['vel_down'], 10.0, wait=False)
                continue
            if pose[2] <= z_low + 0.3 or now - t_chk > 1.0:
                t_chk = now
                if not self.r.is_moving():
                    return None

    def follow(self, phase, z_c, base, target=None, hold_s=None, settle=False):
        """힘제어 중 기록. target 이 있으면 그 자세까지 이동, settle 이면 z 가 멈출 때까지, 없으면 hold_s 동안. 반환 (샘플 [(x, z, dfz)], 멈춘 이유)."""
        c = self.c
        lim = dict(fmax=c['force_max_n'], sink=c['sink_mm'], lift=c['lift_mm'])   # 바닥 한계(z_low) 없음 (사용자 2026-12-16): 힘제어라 지시 힘만큼만 누름. 힘·sink·lift 한계는 유지
        t_max = None
        if target:
            xs = self.stops(target[0])
            t_max = abs(target[0] - self.r.get_pose()[0]) / c['vel'] * 2 + 10.0 + 3.0 * len(xs)
            target = [xs.pop(0), *target[1:]]
            self.update_force(self.r.get_pose()[0])
            self.r.move_line(target, c['vel'], 10.0, wait=False)
            # 힘제어 중 동작 상태가 끝나지 않는 경우 대비 (실기 미확인): 예상 시간 × 2 + 10 s 넘으면 정지
        out, t_s, last_ok, paused, t_chk = [], time.monotonic(), time.monotonic(), False, time.monotonic()
        ts = []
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
            if settle:
                ts.append(now)
                if now - t_chk >= 0.05:
                    t_chk = now
                    i = max(0, len(ts) - sum(1 for t in reversed(ts) if t > now - 2.2 * WIN_S))
                    if rp.steady(ts[i:], [o[1] for o in out[i:]], WIN_S, c['settle_mm']) is not None:
                        return out, 'done'
                if now - t_s >= c['settle_max_s']:
                    return out, f'not_settled {now - t_s:.0f}s'
            if hold_s is not None and now - t_s >= hold_s:
                return out, 'done'
            if t_max is not None and now - t_s > t_max:
                self.r.stop(1)
                return out, f'timeout {t_max:.0f}s'
            near = bool(target) and abs(pose[0] - target[0]) < ARRIVE_MM
            if target and now - t_chk > (0.2 if near else 1.0):
                t_chk = now
                if not self.r.is_moving():
                    if not xs:
                        return out, 'done'
                    if not near:
                        return out, f'stopped x {pose[0]:.0f}'
                    self.update_force(pose[0])   # 멈춘 채 힘을 바꾸고 다음 구간으로
                    target = [xs.pop(0), *target[1:]]
                    self.r.move_line(target, c['vel'], 10.0, wait=False)
                    last_ok = t_chk = time.monotonic()

    def air_pass(self, phase, target, base):
        """ROLL-1c: 힘제어 없이 공중에서 target 까지 이동하며 기록. 반환 ([(x, A fz, B fz)], 멈춘 이유).
        공중이라 힘 크기(기준 대비)가 force_max_n 을 넘으면 무언가에 닿은 것 → 정지."""
        c = self.c
        self.r.move_line(target, c['vel'], 10.0, wait=False)
        t_max = abs(target[0] - self.r.get_pose()[0]) / c['vel'] * 2 + 10.0
        out, t_s, last_ok, paused, t_chk = [], time.monotonic(), time.monotonic(), False, time.monotonic()
        while True:
            s = self.rec(phase, base[2], c['gap_s'])
            now = time.monotonic()
            if s is None:
                if not paused and now - last_ok > c['gap_s'] and self.r.stop(1):
                    paused = True
                if now - last_ok > c['gap_abort_s']:
                    self.r.stop(1)
                    return out, f'gap {now - last_ok:.1f}s'
                continue
            pose, ext = s
            last_ok = now
            jb = self.joint_cols()[8]
            out.append((pose[0], ext[2], None if jb == '' else jb))
            mag = sum((e - b) ** 2 for e, b in zip(ext[:3], base[:3])) ** 0.5
            if mag > c['force_max_n']:
                self.r.stop(1)
                return out, f'force {mag:.1f}'
            if paused:
                paused = False
                self.r.move_line(target, c['vel'], 10.0, wait=False)
                continue
            if now - t_s > t_max:
                self.r.stop(1)
                return out, f'timeout {t_max:.0f}s'
            if now - t_chk > 0.5:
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
        # 툴·TCP 는 선택·등록하지 않고 확인만 (2026-12-15). 실기 TipRobot 은 이름 + TCP 거리 280 까지 본다
        if hasattr(r, 'check_fixed'):
            bad, info = r.check_fixed()
            log.set_info(fixed_frame=info)
            say(f'[roll] 고정 툴·TCP 확인: {info}')
        else:
            bad = r.check_tool_tcp(c['tool_name'], c['tcp_name'])
        if bad:
            raise RuntimeError(bad)
        start = r.get_pose()
        log.set_info(start_pose=start)
        z_top, rot = start[2], start[3:]
        if mode in ('rt', 'rt_air'):
            rows = rt.run_lanes(s, say, lane_result)
            result = 'ok'
            return result, rows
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
        if mode == 'air_roll':   # ROLL-1c: 공중 굴리기 (힘제어 없음), 관절3 계단 크기 A·B 비교
            clear = c['floor_z'] + c['air_clear_mm']
            if z_top < clear:
                raise RuntimeError(f'시작 z {z_top:.1f} 이 낮음: 공중 굴리기는 z ≥ {clear:.1f} (스터드 + {c["air_clear_mm"]} mm)')
            xa, xb = c['air_x_from'], c['air_x_to']
            if not (c['x_min'] <= min(xa, xb) and max(xa, xb) <= c['x_max']):
                raise RuntimeError(f'x {xa}→{xb} 는 {c["x_min"]}~{c["x_max"]} 안이어야 함')
            y = start[1]
            r.move_line([xa, y, z_top, *rot], c['vel_move'], 40.0, wait=True)
            _, base = s.still('base', 1.0)
            for k in range(1, c['air_repeat'] + 1):
                for dirn, tx in (('fwd', xb), ('back', xa)):
                    s.lane, s.k = 1, k
                    out, why = s.air_pass(f'air_roll_{dirn}', [tx, y, z_top, *rot], base)
                    xs = [o[0] for o in out]
                    st_a = rp.step_size(xs, [o[1] for o in out])
                    st_b = rp.step_size([o[0] for o in out if o[2] is not None], [o[2] for o in out if o[2] is not None])
                    rows.append(dict(mode='air_roll', **{'pass': k}, dir=dirn, n=len(out), stop=why,
                                     step_a=st_a, step_b=st_b))
                    say(f'[roll] 공중 굴리기 {k} {dirn}: 샘플 {len(out)}, 멈춘 이유 {why}, '
                        f'계단 A {st_a} N, B {st_b} N (x 530~550 중앙 − 580~600 중앙)')
                    if why != 'done':
                        raise RuntimeError(f'공중 굴리기 중단: {why}')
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
                r.move_line(top, c['vel_move'], 200.0, wait=True)
                _, base = s.still('base', 1.0)
                t1 = time.monotonic()
                z_c = s.touchdown(x0, y, z_top, rot, base)
                if z_c is None:
                    rows.append(lane_result(li, k, y, None, [], 'no_contact', x0, None, 0))
                    say(f'[roll] 줄 {li} y {y:.1f}: 하한까지 닿지 않음 → 건너뜀')
                    r.move_line(top, c['vel_up'], 100.0, wait=True)
                    continue
                if c.get('force_mode', 'abs') == 'rel' or c.get('press_n', 0.0) > 0:
                    # 상대값 힘제어는 켜는 순간의 힘이 기준 → 닿은 채 켜면 닿음 힘이 더해진다.
                    # 닿은 z 위 air_mm 로 올려 공중에서 켜고, 힘제어로 다시 내려가 닿게 한다 (2026-12-15, 실기 미확인)
                    r.move_line([x0, y, z_c + c['air_mm'], *rot], c['vel_down'], 10.0, wait=True)
                    s.still('pre_rel', 0.5)
                s.engage()
                if mode == 'hold':
                    out, why = s.follow('hold', z_c, base, hold_s=c['hold_s'])
                    x1 = None
                else:
                    t_w = time.monotonic()
                    out, why = s.follow('settle', z_c, base, settle=True)
                    if why == 'done':
                        log.event('INFO', f'[roll] 출발 대기 {time.monotonic() - t_w:.1f} s, z {out[-1][1]:.2f}')
                        out, why = s.follow('roll', z_c, base, target=[c['x_end'], y, z_c, *rot])
                    x1 = c['x_end']
                s.release()
                up = [r.get_pose()[0], y, z_top, *rot]   # 그 자리에서 수직으로 뺀 뒤 수평 복귀 (이전: 비스듬히 20 mm/s, 모래를 스침)
                r.move_line(up, c['vel_up'], 100.0, wait=True)
                r.move_line(top, c['vel_move'], 200.0, wait=True)
                row = lane_result(li, k, y, z_c, out, why, x0, x1, time.monotonic() - t1)
                row['force_cmd'] = s.f_cmd   # [x, 지시 힘 N, 성공]
                if s.f_cmd:
                    log.event('INFO', f'[roll] 위치별 지시 힘 {s.f_cmd}')
                rows.append(row)
                d = row['dfz'] or {}
                say(f"[roll] 줄 {li} 회 {k} y {y:.1f}: 닿은 z {z_c:.2f}, 멈춘 이유 {why}, 샘플 {row['n']}, "
                    f"ΔFz 평균 {d.get('mean', 0):.2f} σ {d.get('sd', 0):.2f} N, z 범위 {(row['z'] or {}).get('min')}~{(row['z'] or {}).get('max')}")
                if why != 'done':
                    raise RuntimeError(f'줄 {li} 중단: {why}')
        r.move_line([x0, start[1], z_top, *rot], c['vel_move'], 200.0, wait=True)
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
    from paving_flatten.params import PARAMS as P, ROLL_FAKE_FZ   # 롤러 플랜지 → 바퀴 바닥 315.3 (실기 2026-12-14)
    from paving_flatten import tool_frame as tf
    mode = p('mode', 'air')
    c = dict(
        tool_name=tf.FIXED_TOOL, tcp_name=tf.FIXED_TCP,   # 확인만 하는 팀 고정 이름 (2026-12-15)
        force_n=float(p('force_n', 1.0)), fz_sign=float(p('fz_sign', -1.0)),          # 두산 예제: 베이스 −Z 로 누름. hold 로 먼저 확인
        press_n=float(p('press_n', 0.0)), fake_fz=ROLL_FAKE_FZ,   # press_n > 0: 지시 힘 = press_n + x 별 가짜 힘 (force_n·force_mode 무시)
        force_bias_n=float(p('force_bias_n', 0.0)),   # 지시 힘 = force_n + force_bias_n (보정값, ROLL-1b 재측정으로 정함)
        force_mode=p('force_mode', 'abs'),             # abs = 절대값(mod 0, 지금까지) | rel = 켜는 순간 기준(mod 1), 닿은 z + air_mm 공중에서 켬
        stx=[float(v) for v in p('stx', [3000.0, 3000.0, 500.0, 200.0, 200.0, 200.0])],
        vel=float(p('vel', 5.0)), vel_down=float(p('vel_down', 1.0)), vel_move=float(p('vel_move', 150.0)), vel_up=float(p('vel_up', 60.0)),   # 모래에 안 닿는 이동 (40·20 → 150·60, 사용자 2026-12-16)
        x_end=float(p('x_end', 420.0)), lanes=[float(v) for v in p('lanes', [0.0])], repeat=int(p('repeat', 1)),
        hold_s=float(p('hold_s', 5.0)), x_min=float(p('x_min', 385.0)), x_max=float(p('x_max', 630.0)),   # X480 실측 벽 354.6·659.4 − 바퀴 반지름 32 − 여유 (2026-12-14)
        stop_n=float(p('stop_n', 1.5)), n_stop=int(p('n_stop', 30)), air_mm=float(p('air_mm', 2.0)),   # 2026-12-15: 공중 흔들림 실측 최대 0.75 N 의 2배, 30 샘플 ≈ 25 ms (logs/flatten/20261215_touch_fix)
        settle_mm=float(p('settle_mm', 0.05)), settle_max_s=float(p('settle_max_s', 10.0)),   # 출발 대기
        force_max_n=float(p('force_max_n', 20.0)), sink_mm=float(p('sink_mm', 4.0)), lift_mm=float(p('lift_mm', 3.0)),
        floor_z=float(p('floor_z', 6.2)), floor_margin=float(p('floor_margin', -5.0)),   # 한계가 아니라 내려가기의 끝점 (스터드 5 mm 아래 → 그 전에 힘으로 닿아 멈춤)
        gap_s=float(p('gap_s', 0.1)), gap_abort_s=float(p('gap_abort_s', 5.0)),
        tcp_mm=float(p('tcp_mm', P['roller_tcp_pos'][2])),
        # ROLL-1c 공중 굴리기 (2026-12-14): x air_x_from → air_x_to 왕복 air_repeat 번, 시작 z ≥ 스터드 + air_clear_mm
        air_x_from=float(p('air_x_from', 600.0)), air_x_to=float(p('air_x_to', 530.0)),
        air_repeat=int(p('air_repeat', 3)), air_clear_mm=float(p('air_clear_mm', 10.0)))   # tcp_mm: B 계산용 플랜지→바퀴 바닥 길이. 힘 3축에는 영향 없음
    log_root = os.path.expanduser(p('log_root', '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten'))
    cfg = core.load_config(p('config', '') or None)
    tid = {'air': 'EXP-F06-ROLL-1a', 'hold': 'EXP-F06-ROLL-1b', 'air_roll': 'EXP-F06-ROLL-1c',
           'roll': 'EXP-F06-ROLL-2'}.get(mode, 'EXP-F06-ROLL')
    if c['force_mode'] not in ('abs', 'rel'):
        print(f"[roll] force_mode 는 abs / rel: {c['force_mode']!r}")
        return 1
    if mode not in ('air', 'hold', 'air_roll', 'roll', 'rt', 'rt_air'):
        print(f'[roll] mode 는 air / hold / air_roll / roll / rt / rt_air: {mode!r}')
        return 1
    if mode in ('rt', 'rt_air'):
        c.update(rt_air=mode == 'rt_air', vel=float(p('rt_vel', 1.5)), press_n=c['press_n'] or 2.0,
                 b_ns=float(p('b_ns', 12.0)), seg_mm=float(p('seg_mm', 30.0)))   # b_ns: 힘이 1 N 어긋날 때 위아래 1/b_ns mm/s
    log = RunLog(log_root, 's05', 'roll', tid, ' '.join(sys.argv), dict(c, mode=mode))
    log.open_samples(COLS + (rt.EXTRA if mode in ('rt', 'rt_air') else []))
    print(f'[roll] 로그 폴더: {log.dir}  mode {mode}')
    from paving_flatten.robot import RealRobot
    r = tf.TipRobot(RealRobot(cfg['srv_prefix']), 'roller')   # 자세 = 바퀴 맨 아래 (GripperDA_v1 + 35.3)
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
