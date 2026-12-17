"""실시간 롤러: 힘을 읽으며 앞으로·위아래 속도를 함께 계속 보낸다 (2026-12-17 사용자 아이디어, 실기 미확인).

두산 힘제어를 켜지 않는다. speedl_stream 으로 [vx, vz] 를 DT 마다 보내고 힘제어는 여기서 계산한다.
roller_map 의 mode: rt (한 줄 재기) / rt_air (공중 시험: 방향, 반응 지연, 명령 사이의 가장 긴 간격).

한 줄: 닿음 → [들기 → 공중(가며 Fx·Fz 0점) → 내리기(닿은 뒤 앞으로 가며 힘이 맞을 때까지) → 굴리기 seg_mm] 되풀이
굴리기: 평소에는 지나온 높이의 경사(slope_z)를 따라 앞으로 가고, 누르는 힘이 기준보다 세면 물러나고 약하면 누른다.
        Fx 가 그 경사로 본 값보다 BUMP_N 넘게 크면 턱 → 받는 힘에 수직으로 앞으로 가고 힘 방향으로 물러난다 (사용자 방식).
        기준은 오르막이면 press_n × cos(경사) 로 약하게. 평지에서 앞으로 밀리는 비율은 재서 뺀다 (fx_flat).
        로봇이 주는 힘은 넓게 닿은 면 전체의 합이고 가짜 Fx 가 변해, 힘만으로 방향을 정하면 흔들린다 (logs/flatten/20261217_roller_rt_three).
다시 닿은 높이가 들기 전보다 FLOAT_MM 넘게 낮으면 그 앞 구간은 떠 있던 것 (checks 의 float).
앞 = −x (로봇 쪽). 오르막이면 모래가 롤러를 +x 로 민다 → Fx > 0.
"""
import math
import time

DT = 0.02            # 속도 명령 간격 s. 움직이는 중 0.1 s 안에 다음 명령이 없으면 로봇이 오류를 내고 멈춤 (두산 speedl 문서)
STALL_S = 1.0        # 0.3 mm/s 넘게 보냈는데 이 시간 동안 안 움직이면 로봇 오류로 보고 정지
TAU_F = 0.05         # 힘 평균 시간 s
ACC = 15.0           # 속도를 바꾸는 빠르기 mm/s² (부드럽게)
V_UP, V_DOWN = 3.0, 1.0   # 위·아래 속도 한계 mm/s
LIFT_MM = 2.0        # 들어 올리는 높이
AIR_S = 2.0          # 공중에서 가는 시간. 뒤쪽 절반의 평균이 0점
AIR_TOL_N = 0.4      # 공중 힘이 이만큼 넘게 변하면 닿은 것으로 보고 더 듦
TOUCH_N = 0.7        # 내리다가 이만큼 늘면 힘 맞추기 시작
SETTLE_N, SETTLE_MAX_S = 0.5, 1.0   # 닿은 뒤 힘이 목표 ±SETTLE_N 에 들면 (늦어도 SETTLE_MAX_S 뒤) 굴리기로
SLOPE_MM = 6.0
TAU_DIR = 0.2        # 힘 방향 평균 시간 s
DIR_FZ_MIN = 1.0     # 방향을 낼 때 Fz 는 최소 이 값 (살짝 닿았을 때 방향이 튀지 않게)
DIR_UP, DIR_DOWN = math.radians(80), math.radians(-30)
FLAT_TAN, FLAT_MM, FLAT_MAX = 0.1, 10.0, 0.6   # |slope_z| 가 이보다 작으면 평지, 이만큼 굴러가며 평균, 최대 비율
LOST_N, LOST_S, LOST_DOWN = 0.4, 0.3, 0.5   # 힘이 이보다 작은 채 이 시간이 지나면 떨어진 것 → 느리게 가며 적어도 이 속도로 내려감
BUMP_N = 1.5         # Fx 가 지나온 경사로 본 값보다 이만큼 크면 턱 → 힘에 수직으로. 절반 아래로 줄면 끝
V_BACK = 1.0         # 힘 방향으로 물러날 때 뒤로 가는 속도 한계 mm/s
FLOAT_MM = 0.5
SHAKE_N, SHAKE_MAX, B_MAX = 1.0, 4, 64.0   # 2 s 안에 힘이 목표 ±SHAKE_N 을 번갈아 이 횟수 지나면 떨림 → b_ns 2배(둔하게), B_MAX 를 넘으면 정지
EXTRA = ['vc_x', 'vc_z', 'fx_net', 'fz_net', 'slope_z', 'slope_f', 'fx_flat']


def fit_slope(pts):
    """[(간 거리, z)] 의 기울기 (최소제곱)."""
    n = len(pts)
    ms, mz = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    d = sum((p[0] - ms) ** 2 for p in pts)
    return sum((p[0] - ms) * (p[1] - mz) for p in pts) / d if d > 1e-9 else 0.0


def line_at(pts, x):
    """[(x, z)] 직선 맞춤을 x 에서 읽음."""
    n = len(pts)
    return sum(p[1] for p in pts) / n + fit_slope(pts) * (x - sum(p[0] for p in pts) / n)


def drops(segs):
    """굴린 구간마다 [(x, z)] → 구간 사이 높이 차 (뒤 − 앞). 빈 곳 가운데에서 양쪽 직선을 비교 (굽은 면의 오차가 서로 지워짐)."""
    out = [None]
    for a, b in zip(segs, segs[1:]):
        m = (a[-1][0] + b[0][0]) / 2
        out.append(round(line_at([p for p in b if b[0][0] - p[0] <= SLOPE_MM], m) - line_at([p for p in a if p[0] - a[-1][0] <= SLOPE_MM], m), 2))
    return out


def force_angle(fx, fz, flat):
    """받는 힘의 방향으로 본 모래 면의 각도 rad (앞이 오르막이면 +). flat = 평지에서의 Fx / Fz."""
    return max(DIR_DOWN, min(DIR_UP, math.atan2(fx - flat * max(fz, 0.0), max(fz, DIR_FZ_MIN))))


def roll_speed(fx, fz, th, flat, c, lost=False, bump=True):
    """굴리기 속도 → (앞, 위). 힘에 수직으로 앞으로 + 힘 방향으로 (힘 − 기준) / b_ns. fx·fz 는 공중 0점을 뺀 값."""
    co, si = math.cos(th), math.sin(th)
    force = (fx - flat * max(fz, 0.0)) * si + fz * co if bump else fz / co   # 턱이 아니면 Fx 를 쓰지 않음
    want = c['press_n'] * (co if th > 0 else 1.0)
    e = max(-V_DOWN, min(V_UP, (force - want) / c['b_ns']))
    v = c['vel'] * max(0.3, co)
    if lost:
        return c['vel'] * 0.3, min(e, -LOST_DOWN)
    return max(-V_BACK, v * co - e * si), max(-V_DOWN, min(V_UP, v * si + e * co))


class Stream:
    """읽기 + 속도 명령. tick() 한 번 = 값 하나 읽고, DT 가 지났으면 속도를 보낸다."""

    def __init__(self, s, base, flat=0.0):
        self.s, self.r, self.c, self.base = s, s.r, s.c, base
        self.v = [0.0, 0.0]      # 보낸 속도 [앞, 위]
        self.want = [0.0, 0.0]
        self.f = None            # 평균 낸 [fx, fz] (정지 기준값 base 대비)
        self.zero = [0.0, 0.0]
        self.slope = 0.0         # 높이로 본 경사 (공중에서 따라갈 때, 평지 찾을 때)
        self.fd = None           # 방향용으로 더 길게 평균 낸 [fx, fz]
        self.th, self.flat, self.n_flat = 0.0, flat, 0
        self.lost, self.t_touch = False, time.monotonic()
        self.bump = False        # 턱에 걸림 (Fx 가 예상보다 큼)
        self.t_send = self.t_ok = self.t_f = time.monotonic()
        self.pose = None
        self.gap_max = 0.0       # 움직이는 중 명령 사이의 가장 긴 간격 s
        self.moved = (time.monotonic(), None)

    def net(self):
        return self.f[0] - self.zero[0], self.f[1] - self.zero[1]

    def send(self, now):
        dv = ACC * min(now - self.t_send, 2 * DT)
        for i in (0, 1):
            self.v[i] += max(-dv, min(dv, self.want[i] - self.v[i]))
        self.r.speed_line(-self.v[0], 0.0, self.v[1], ACC * 2)
        if max(map(abs, self.v)) > 0.05:
            self.gap_max = max(self.gap_max, now - self.t_send)
        self.t_send = now

    def tick(self, phase, guard=None):
        """반환 True = 새 값. 값이 gap_s 넘게 끊기면 멈추고, gap_abort_s 넘으면 예외."""
        c, s = self.c, self.s
        pose, ext = self.r.read(DT)          # 값이 늦어도 속도 명령은 계속 나가게 짧게 기다림
        now = time.monotonic()
        if pose is None:
            if now - self.t_send >= DT:
                keep = self.want
                if now - self.t_ok > c['gap_s']:
                    self.want = [0.0, 0.0]   # 부드럽게 멈춤. 값이 다시 오면 이어서 감
                self.send(now)
                self.want = keep
            if now - self.t_ok > c['gap_abort_s']:
                raise RuntimeError(f'값 {now - self.t_ok:.1f} s 끊김')
            return False
        d = [ext[0] - self.base[0], ext[2] - self.base[2]]
        a = 1.0 - math.exp(-max(now - self.t_f, 1e-4) / TAU_F)
        self.f = d if self.f is None else [f + a * (v - f) for f, v in zip(self.f, d)]
        a = 1.0 - math.exp(-max(now - self.t_f, 1e-4) / TAU_DIR)
        self.fd = d if self.fd is None else [f + a * (v - f) for f, v in zip(self.fd, d)]
        self.t_f = self.t_ok = now
        self.pose = pose
        fx, fz = self.net()
        if fz > LOST_N:
            self.t_touch = now
        self.lost = now - self.t_touch > LOST_S
        self.th = force_angle(self.fd[0] - self.zero[0], self.fd[1] - self.zero[1], self.flat)
        extra = self.fd[0] - self.zero[0] - (self.flat + self.slope) * max(self.fd[1] - self.zero[1], 0.0)
        self.bump = extra > (BUMP_N / 2 if self.bump else BUMP_N)
        if not self.bump:
            self.th = max(DIR_DOWN, min(DIR_UP, math.atan(self.slope)))
        s.log.add([round(now - s.t0, 4), s.lane, s.k, phase, *[round(v, 3) for v in pose], *[round(v, 4) for v in ext], round(d[1], 4), 0,
                   *s.joint_cols(), *[round(v, 4) for v in (*self.v, fx, fz, self.slope, math.tan(self.th), self.flat)]])
        mag = sum((e - b) ** 2 for e, b in zip(ext[:3], self.base[:3])) ** 0.5
        if mag > c['force_max_n']:
            raise RuntimeError(f'힘 한계 {mag:.1f} N')
        if guard and not guard - c['sink_mm'] <= pose[2] <= guard + c['lift_mm']:
            raise RuntimeError(f'높이 한계: 처음 닿은 z 보다 {pose[2] - guard:+.1f} mm')
        if self.moved[1] is None or max(map(abs, self.v)) < 0.3 or math.dist(pose[:3], self.moved[1]) > 0.05:
            self.moved = (now, pose[:3])
        elif now - self.moved[0] > STALL_S:
            raise RuntimeError('속도 명령에 움직이지 않음 (로봇 오류 상태 확인)')
        if now - self.t_send >= DT:
            self.send(now)
        return True

    def run_for(self, phase, sec, guard=None):
        t = time.monotonic()
        out = []
        while time.monotonic() - t < sec:
            if self.tick(phase, guard):
                out.append((time.monotonic(), list(self.pose), list(self.f)))
        return out

    def halt(self):
        """어떤 경우에도 속도 0 을 여러 번 보내고 정지 명령까지."""
        self.want = self.v = [0.0, 0.0]
        for _ in range(5):
            try:
                self.r.speed_line(0.0, 0.0, 0.0, ACC * 4)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(DT)
        self.r.stop(1)


def check_direction(st):
    """공중에서 위로 2 mm/s 를 1 s: 정말 위로만 가는지 (좌표계가 다르면 중단). 반환 움직이기 시작한 때까지 s."""
    p0, t0 = list(st.r.get_pose()), time.monotonic()
    st.want = [0.0, 2.0]
    out = st.run_for('check', 1.0)
    st.want = [0.0, 0.0]
    st.run_for('check', 0.5)
    p1 = st.pose
    d = [p1[i] - p0[i] for i in range(3)]
    if not 0.5 <= d[2] <= 4.0 or max(abs(d[0]), abs(d[1])) > 0.5:
        raise RuntimeError(f'속도 명령 확인 실패: 위로 보냈는데 움직임 x {d[0]:+.2f}, y {d[1]:+.2f}, z {d[2]:+.2f} mm')
    return next((t - t0 for t, p, _ in out if p[2] - p0[2] > 0.05), None)


def air_test(s, st):
    """공중 시험. 반환 dict: 반응 지연, 물결 이동의 어긋남, 움직이는 중 명령 사이의 가장 긴 간격."""
    z0 = st.r.get_pose()[2]
    if z0 < s.c['floor_z'] + 24.0:
        raise RuntimeError(f"시작 z {z0:.1f} 이 낮음: 공중 시험은 z ≥ {s.c['floor_z'] + 24.0:.1f}")
    delay = check_direction(st)
    t0 = time.monotonic()
    err = []
    while time.monotonic() - t0 < 12.0:      # 앞으로 1.5 mm/s, 위아래 물결 (1 mm/s, 4 s)
        st.want = [s.c['vel'], math.sin((time.monotonic() - t0) * math.pi / 2)]
        x0, t1 = (st.pose, time.monotonic())
        z1 = x0[2]
        got = st.run_for('wave', 0.2)
        if got:
            err.append((got[-1][1][2] - z1) / max(got[-1][0] - t1, 1e-3) - st.v[1])
    return dict(mode='rt_air', delay_s=None if delay is None else round(delay, 3), wave_v_err=round(max(abs(e) for e in err), 2),
                send_gap_max_s=round(st.gap_max, 3))


def lane(s, st, z_c, x_end, seg_mm):
    """닿은 뒤부터 x_end 까지. 반환 ([(x, z, dfz)], checks)."""
    c, segs, checks = dict(s.c), [], []
    while True:
        # 들기: 앞으로 가지 않고 위로만
        z0 = st.pose[2] if st.pose else z_c
        for k in range(3):
            st.want, t0 = [0.0, V_UP], time.monotonic()
            while st.pose is None or st.pose[2] < z0 + LIFT_MM * (k + 1):
                st.tick('lift', z_c)
                if time.monotonic() - t0 > 5.0:
                    raise RuntimeError('들기 명령에 움직이지 않음')
            # 공중: 경사를 따라 가며 0점
            st.want = [c['vel'], st.slope * c['vel']]
            a = st.run_for('air', AIR_S, z_c)
            n = len(a) // 4
            q = [[sum(v[2][i] for v in b) / len(b) for i in (0, 1)] for b in (a[2 * n:3 * n], a[3 * n:])]
            if max(abs(u - v) for u, v in zip(*q)) <= AIR_TOL_N:
                break
            s.log.event('WARN', f'[rt] x {st.pose[0]:.0f} 공중 힘이 변함 {q} → 더 듦')
        else:
            raise RuntimeError('공중 힘이 안정되지 않음')
        st.zero = [(u + v) / 2 for u, v in zip(*q)]
        # 내리기: 닿을 때까지는 아래로만. 닿으면 앞으로 가면서 힘을 맞춤 (멈춰 서면 가짜 힘이 사라져 그만큼 더 세게 누름)
        t0, t_touch = time.monotonic(), None
        while st.pose[0] > x_end:
            if st.tick('down', z_c):
                fx, fz = st.net()
                if t_touch is None and fz > TOUCH_N:
                    t_touch = st.t_touch = time.monotonic()
                    st.lost = False
                st.want = [0.0, -V_DOWN] if t_touch is None else list(roll_speed(fx, fz, st.th, st.flat, c, st.lost, st.bump))
                if t_touch and (abs(fz - c['press_n']) <= SETTLE_N or time.monotonic() - t_touch > SETTLE_MAX_S):
                    break
            if t_touch is None and time.monotonic() - t0 > 15.0:
                raise RuntimeError('내려도 닿지 않음')
        x, z = st.pose[0], st.pose[2]
        ck = dict(x=round(x, 1), z=round(z, 3), fx0=round(st.zero[0], 2), fz0=round(st.zero[1], 2), b_ns=c['b_ns'], fx_flat=round(st.flat, 3))
        checks.append(ck)
        # 굴리기
        x0, side, flips, t0 = x, 0, [], time.monotonic()
        hist, out = [], []
        segs.append(out)
        while st.pose[0] > max(x0 - seg_mm, x_end):
            if time.monotonic() - t0 > 4.0 * seg_mm / c['vel'] + 10.0:
                raise RuntimeError(f'굴리기가 나아가지 않음 x {st.pose[0]:.1f}')
            if not st.tick('roll', z_c):
                continue
            x, z, now = st.pose[0], st.pose[2], time.monotonic()
            fx, fz = st.net()
            if not hist or hist[-1][0] - x >= 0.2:
                hist.append((x, z))
                hist = [h for h in hist if h[0] - x <= SLOPE_MM]
                if hist[0][0] - x >= SLOPE_MM / 2:
                    st.slope = max(-1.0, min(1.0, fit_slope([(-h[0], h[1]) for h in hist])))
                    gx, gz = (f - q0 for f, q0 in zip(st.fd, st.zero))
                    if abs(st.slope) < FLAT_TAN and gz > LOST_N:
                        st.n_flat += 1
                        st.flat += max(0.2 / FLAT_MM, 1.0 / (st.n_flat + 5)) * (gx / gz - st.slope - st.flat)
                        st.flat = max(0.0, min(FLAT_MAX, st.flat))
            st.want = list(roll_speed(fx, fz, st.th, st.flat, c, st.lost, st.bump))
            out.append((x, z, fz))
            e = fz - c['press_n']
            sd = 1 if e > SHAKE_N else -1 if e < -SHAKE_N else side
            if side and sd != side:
                flips = [t for t in flips if now - t < 2.0] + [now]
                if len(flips) >= SHAKE_MAX:
                    c['b_ns'], c['vel'], flips = c['b_ns'] * 2.0, max(0.5, c['vel'] / 2.0), []   # 속도도 줄여야 방향 오차가 힘으로 커지지 않음
                    s.log.event('WARN', f"[rt] x {x:.0f} 떨림 → b_ns {c['b_ns']:g}, 속도 {c['vel']:g}")
                    if c['b_ns'] > B_MAX:
                        raise RuntimeError('떨림이 멈추지 않음')
            side = sd
        if st.pose[0] <= x_end:
            segs = [g for g in segs if g]
            for ck, d in zip(checks, drops(segs)):
                ck.update(drop=d, float=d is not None and d < -FLOAT_MM)
            return [p for g in segs for p in g], checks


def run_lanes(s, say, lane_result):
    """roller_map.run 에서 부름 (로봇·툴 확인은 끝난 상태). rows 를 채워 돌려준다. 예외는 그대로 올린다."""
    c, r = s.c, s.r
    start, rows = r.get_pose(), []
    z_top, rot = start[2], start[3:]
    if not c['x_min'] <= c['x_end'] < start[0] <= c['x_max']:
        raise RuntimeError(f"x {start[0]:.1f} → {c['x_end']:.1f} 는 {c['x_min']}~{c['x_max']} 안이고 로봇 쪽으로 가야 함")
    missing = r.wait_speed()
    if missing:
        raise RuntimeError(f'속도 명령 받는 쪽 없음: {missing}')
    _, base = s.still('base', 1.0)
    st = Stream(s, base)
    st.pose = r.get_pose()
    try:
        if c['rt_air']:
            rows.append(air_test(s, st))
            say(f'[rt] 공중 시험 {rows[-1]}')
            return rows
        check_direction(st)
    finally:
        st.halt()
    flat = 0.0
    for li, dy in enumerate(c['lanes'], 1):
        for k in range(1, c['repeat'] + 1):
            s.lane, s.k = li, k
            y = start[1] + dy
            top = [start[0], y, z_top, *rot]
            r.move_line(top, c['vel_move'], 200.0, wait=True)
            _, base = s.still('base', 1.0)
            t1 = time.monotonic()
            z_c = s.touchdown(start[0], y, z_top, rot, base)
            if z_c is None:
                raise RuntimeError(f'줄 {li}: 닿지 않음')
            st = Stream(s, base, flat)
            try:
                out, checks = lane(s, st, z_c, c['x_end'], c['seg_mm'])
            finally:
                st.halt()
            r.move_line([r.get_pose()[0], y, z_top, *rot], c['vel_up'], 100.0, wait=True)
            r.move_line(top, c['vel_move'], 200.0, wait=True)
            row = lane_result(li, k, y, z_c, out, 'done', start[0], c['x_end'], time.monotonic() - t1)
            row['checks'] = checks
            flat = st.flat           # 다음 줄은 이 값에서 시작
            rows.append(row)
            say(f"[rt] 줄 {li} 회 {k}: {row['dur_s']} s, 누른 힘 {row['dfz']['mean']:.2f} σ {row['dfz']['sd']:.2f} N, "
                f"다시 닿기 {len(checks)}번 중 떠 있던 구간 {sum(bool(q.get('float')) for q in checks)}")
    return rows
