"""평탄화 동작 순서 (모의·실기 공통). robot 은 SimRobot 또는 RealRobot.

동작: floor(바닥 찾기) · baseline(공중 당기기) · scan(높이별 당기기 → 지도) · plan · execute · auto(반복)
안전: Z 하한(floor + margin) 아래로는 명령하지 않음 · 힘 한계 넘으면 정지 → 위로 후퇴 · 정지 요청 즉시 정지
      툴·TCP 는 시작 때 읽어 두고 끝나면 되돌린다.
"""
from paving_flatten import core


class SafetyStop(RuntimeError):
    pass


class Runner:
    def __init__(self, robot, cfg, log, pub=lambda topic, msg: None, real=False):
        self.r = robot
        self.cfg = cfg
        self.log = log
        self.pub = pub
        self.real = real
        self.stop_req = False
        self.map = None
        self.plan = None
        self.levels = []
        self.history = []
        self.stroke_no = 0

    # ---------- 공통 ----------
    def _ev(self, level, msg):
        self.log.event(level, msg)
        self.pub('event', {'level': level, 'msg': msg})

    def _check_stop(self):
        if self.stop_req:
            self.r.stop(1)
            raise SafetyStop('사용자 정지')

    def _move(self, pos, vel, guard=True):
        lim = core.z_lower_limit(self.cfg)
        if guard and lim is not None and pos[2] < lim - 1e-6:
            raise SafetyStop(f'Z 하한 위반: 명령 z={pos[2]:.1f} < 하한 {lim:.1f}')
        self.r.move_line(pos, vel, self.cfg['motion']['acc'], wait=False)
        tare = None
        while self.r.is_moving():
            self._check_stop()
            p, ext = self.r.read()
            if p is None:
                continue
            if tare is None:
                tare = ext
            ok, mag = core.check_force(self.cfg, ext, tare)
            if not ok:
                self.r.stop(1)
                self._retreat()
                raise SafetyStop(f'이동 중 힘 한계: {mag:.1f} N')

    def _transit(self, target, vel_down, z_safe=None):
        """충돌 방지 이동: 지금 자리에서 수직으로 안전 높이까지 → 안전 높이에서 옆으로(자세 바꾸기 포함) → 수직으로 내려감.

        안전 높이 = floor + safe_offset. 바닥을 재기 전에는 z_safe 를 받아 쓴다(지금 높이보다 낮으면 지금 높이).
        """
        m = self.cfg['motion']
        if z_safe is None:
            if self.cfg['z']['floor'] is None:
                raise SafetyStop('안전 높이를 모름 (바닥 미측정)')
            z_safe = self.cfg['z']['floor'] + self.cfg['z']['safe_offset']
        p = self.r.get_pose()
        z_safe = max(z_safe, target[2])
        if p[2] < z_safe - 0.5:
            up = list(p)
            up[2] = z_safe
            self._move(up, m['vel_move'], guard=False)
        over = list(target)
        over[2] = max(z_safe, p[2])
        self._move(over, m['vel_move'], guard=False)
        if over[2] > target[2] + 0.5:
            self._move(list(target), vel_down)

    def _retreat(self):
        p = self.r.get_pose()
        up = list(p)
        up[2] = p[2] + self.cfg['z']['approach']
        self.r.move_line(up, self.cfg['motion']['vel_descend'] * 2, self.cfg['motion']['acc'], wait=True)

    def _pose(self, x, y, z, yaw=0.0):
        o = self.cfg['plate']['orientation']
        return [x, y, z, o[0] + yaw, o[1], o[2]]

    def _tare(self):
        n, acc = 0, [0.0] * 6
        t0 = self.r.now()
        while self.r.now() - t0 < self.cfg['motion']['tare_s']:
            self._check_stop()
            _, ext = self.r.read()
            if ext is None:
                continue
            acc = [a + e for a, e in zip(acc, ext)]
            n += 1
        if n == 0:
            raise SafetyStop('기준값 측정 실패 (응답 없음)')
        return [a / n for a in acc]

    # ---------- 바닥 찾기 ----------
    def floor_touch(self, x, y, z_start, z_min):
        """(x, y) 에서 z_start 부터 천천히 내려 바닥 접촉 높이를 잰다. 자갈이 없는 곳에서 한다."""
        m = self.cfg['motion']
        self._transit(self._pose(x, y, z_start), m['vel_move'], z_safe=z_start)
        tare = self._tare()
        self.r.move_line(self._pose(x, y, z_min), m['vel_touch'], m['acc'], wait=False)
        z_hit = None
        while self.r.is_moving():
            self._check_stop()
            p, ext = self.r.read()
            if p is None:
                continue
            f = core.applied(self.cfg, [e - t for e, t in zip(ext, tare)])
            if f[2] > self.cfg['force']['floor_contact_n']:
                self.r.stop(1)
                z_hit = p[2]
                break
            if not core.check_force(self.cfg, ext, tare)[0]:
                self.r.stop(1)
                break
        self._retreat()
        if z_hit is None:
            raise SafetyStop(f'z_min={z_min} 까지 바닥을 못 찾음')
        self.cfg['z']['floor'] = z_hit
        self._ev('INFO', f'floor z={z_hit:.2f} at ({x:.1f}, {y:.1f})')
        self.pub('floor', {'z': z_hit, 'x': x, 'y': y})
        return z_hit

    # ---------- 당기기 한 번 ----------
    def stroke(self, x_from, x_to, z, yaw=0.0, tag='stroke'):
        """x_from 위에서 z 로 내려가 정지 기준값을 잡고 x_to 까지 당긴 뒤(또는 민 뒤) 올라온다."""
        if self.cfg['z']['floor'] is None:
            raise SafetyStop('바닥 높이 미측정 (floor 먼저)')
        m = self.cfg['motion']
        y = core.plate_center_y(self.cfg)
        x_from, x_to = core.clip_x(self.cfg, x_from), core.clip_x(self.cfg, x_to)
        direction = -1 if x_to < x_from else 1
        z_up = self.cfg['z']['floor'] + self.cfg['z']['approach']
        self.stroke_no += 1
        sid = self.stroke_no
        self._ev('INFO', f'stroke {sid} {tag} x {x_from:.1f}→{x_to:.1f} z={z:.2f} yaw={yaw:.1f}')
        self._transit(self._pose(x_from, y, z_up, yaw), m['vel_move'])   # 비틀기(yaw)는 안전 높이에서만
        self._move(self._pose(x_from, y, z, yaw), m['vel_descend'])
        tare = self._tare()
        self.r.move_line(self._pose(x_to, y, z, yaw), m['vel_drag'], m['acc'], wait=False)
        samples, t_prev, dts = [], None, []
        min_fx = self.cfg['force']['resist_threshold_n']
        while self.r.is_moving():
            self._check_stop()
            p, ext = self.r.read()
            t = self.r.now()
            if p is None:
                if samples:
                    samples[-1]['gap'] = True
                continue
            gap = False
            if t_prev is not None:
                dt = t - t_prev
                dts.append(dt)
                med = sorted(dts)[len(dts) // 2]
                gap = dt > 2.5 * med
            t_prev = t
            ok, mag = core.check_force(self.cfg, ext, tare)
            if not ok:
                self.r.stop(1)
                self._retreat()
                raise SafetyStop(f'stroke {sid} 힘 한계 {mag:.1f} N at x={p[0]:.1f}')
            R, M = core.resistance(self.cfg, ext, tare, direction)
            s = {'x': p[0], 'fx': R, 'mz': M, 'gap': gap}
            samples.append(s)
            yc = core.y_centroid(R, M, min_fx)
            self.log.add([sid, tag, round(t, 4), *[round(v, 3) for v in p], *[round(v, 4) for v in ext],
                          round(R, 4), round(M, 5), '' if yc is None else round(yc, 2), int(gap)])
            self.pub('sample', {'stroke': sid, 't': t, 'x': p[0], 'z': p[2], 'fx': R, 'mz': M, 'y_c': yc})
        self._move(self._pose(x_to, y, z_up, yaw), m['vel_descend'] * 2)
        bins = core.bin_stroke(samples, core.row_edges(self.cfg), min_fx)
        rec = {'stroke': sid, 'tag': tag, 'z': z, 'yaw': yaw, 'x_from': x_from, 'x_to': x_to, 'bins': bins,
               'n': len(samples), 'gaps': sum(1 for s in samples if s.get('gap'))}
        self.pub('stroke', rec)
        return rec

    # ---------- 동작 ----------
    def baseline(self):
        a, z = self.cfg['area'], self.cfg['z']
        rec = self.stroke(a['x_max'], a['x_min'], z['floor'] + z['air_offset'], tag='air')
        fx = [b['fx'] for b in rec['bins'] if b['fx'] is not None]
        res = {'fx_max': max(map(abs, fx)) if fx else None, 'threshold': self.cfg['force']['resist_threshold_n']}
        self._ev('INFO' if res['fx_max'] is not None and res['fx_max'] < res['threshold'] else 'WARN',
                 f"air baseline |fx| max {res['fx_max']}")
        return res

    def scan(self, truth=None):
        """줄마다 가운데에서 짧게(probe_len) 당겨, 저항이 처음 나타나는 높이를 높은 곳부터 찾는다.

        전체 길이로 당기면 자갈을 끝까지 몰아가 지도가 바뀌고 끝에 더미가 생긴다(모의 확인).
        짧게 당기면 옮기는 양이 그 줄 안에서 작게 끝난다. 이미 닿은 줄은 더 낮게 찔러 보지 않는다.
        """
        z = self.cfg['z']
        edges = core.row_edges(self.cfg)
        half = z['probe_len'] / 2
        self.levels = []
        hit = set()
        for lv in sorted(z['scan_levels'], reverse=True):
            zz = z['floor'] + lv
            if zz < core.z_lower_limit(self.cfg):
                break
            bins = [{'row': r, 'n': 0, 'fx': None, 'mz': None, 'y_c': None} for r in range(len(edges) - 1)]
            for r in range(len(edges) - 1):
                if r in hit:
                    continue
                c = (edges[r] + edges[r + 1]) / 2
                rec = self.stroke(c + half, c - half, zz, tag=f'probe{lv:g}r{r}')
                bins[r] = rec['bins'][r]
                if bins[r]['fx'] is not None and bins[r]['fx'] > self.cfg['force']['resist_threshold_n']:
                    hit.add(r)
            self.levels.append({'z': zz, 'bins': bins})
            if len(hit) == len(edges) - 1:
                break
        self.map = core.estimate_map(self.levels, self.cfg)
        t, short = core.target_height(self.map, self.cfg)
        self.map.update(target=t, short=short, flatness=core.flatness(self.map, t), truth=truth)
        self.pub('map', self.map)
        self._ev('INFO', f"map target={t:.2f} flatness={self.map['flatness']:.2f} short={short}")
        return self.map

    def make_plan(self):
        if self.map is None:
            raise SafetyStop('지도 없음 (scan 먼저)')
        self.plan = core.plan_moves(self.map, self.cfg)
        self.pub('plan', self.plan)
        self._ev('INFO', f"plan {len(self.plan['moves'])} moves, blocked rows {self.plan['blocked_rows']}")
        return self.plan

    def execute(self):
        if not self.plan:
            raise SafetyStop('계획 없음')
        lim = core.z_lower_limit(self.cfg)
        for i, mv in enumerate(self.plan['moves']):
            z = max(mv['z'], lim)
            self.pub('exec', {'index': i, 'move': mv})
            self.stroke(mv['x_from'], mv['x_to'], z, yaw=mv['yaw'], tag=f"{mv['type']}{i}")
        self.plan = None

    def auto(self, truth_fn=None):
        """scan → 평탄도 확인 → plan → execute 를 max_iter 번까지 반복."""
        tol = self.cfg['plan']['tol_mm']
        for it in range(1, self.cfg['plan']['max_iter'] + 1):
            m = self.scan(truth=truth_fn() if truth_fn else None)
            self.history.append({'iter': it, 'flatness': m['flatness'], 'target': m['target']})
            self.pub('iter', self.history[-1])
            if m['short']:
                self._ev('WARN', '모래 부족 — 중단')
                return 'short'
            if m['flatness'] <= tol:
                self._ev('INFO', f'iter {it}: flatness {m["flatness"]:.2f} <= {tol} 완료')
                return 'done'
            p = self.make_plan()
            if not p['moves']:
                self._ev('WARN', f'iter {it}: 할 동작 없음 (blocked {p["blocked_rows"]})')
                return 'stuck'
            self.execute()
        return 'max_iter'


SAMPLE_COLUMNS = ['stroke', 'tag', 't', 'x', 'y', 'z', 'rx', 'ry', 'rz',
                  'ext_fx', 'ext_fy', 'ext_fz', 'ext_mx', 'ext_my', 'ext_mz', 'R', 'M', 'y_c', 'gap']


def touch_point(cfg):
    """기본 바닥 찾기 위치: 영역 가까운 끝 가운데 (자갈을 치워 둘 것)."""
    a = cfg['area']
    return a['x_min'] + a['end_margin'] + 5.0, core.plate_center_y(cfg)

