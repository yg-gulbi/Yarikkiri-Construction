"""모의 로봇 + 자갈 바닥 (로봇 없이 전체 흐름 시험용). RealRobot 과 같은 함수를 가진다.

모델 (모두 가정, 4단계 실측으로 바꿔야 함):
  - 바닥 높이 floor, 자갈 높이 h(x, y) 격자 (2 mm × 2.5 mm)
  - 스크래퍼 날 아래 h > z 인 부분을 깎아 그 줄(y)의 운반량 pool 에 담고, h < z 인 곳은 pool 로 z 까지 채운다
  - 저항 Fx = a·평균(max(0, h − z)) + c·평균(pool),  Mz = −Σ(y_i − y_c)·f_i  (판 중심 기준)
  - 판을 비틀면(yaw) pool 이 뒤쪽 끝(+yaw → +Y) 으로 조금씩 흘러간다
  - 판을 들어 올리면 pool 을 날 앞 10 mm 에 내려놓는다
  - 읽은 값 = force.sign × (가해진 힘) + 기준 오프셋 + 잡음 + 알갱이 튐
시간: read() 한 번에 1/rate_hz 초 진행 (결정적). speed>0 이면 실제 시간도 그만큼 기다린다.
"""
import math
import random

import numpy as np

OFFSET = np.array([-1.8, 0.0, 0.0, 0.0, 1.3, 0.0])   # 1단계 그리퍼만 단 상태의 기준값


class SimRobot:
    def __init__(self, cfg, seed=0, floor=50.0, layer=10.0, bumps=None, rate_hz=30.0, speed=0.0,
                 carry_gain=0.005, noise=True, amp_max=6.0):
        import time
        self._time = time
        self.cfg = cfg
        a = cfg['area']
        self.rng = random.Random(seed)
        self.nrng = np.random.default_rng(seed)
        self.dx, self.dy = 2.0, 2.5
        self.xs = np.arange(a['x_min'], a['x_max'] + 1e-9, self.dx)
        self.ys = np.arange(a['y_min'], a['y_max'] + 1e-9, self.dy)
        self.floor = floor
        X, Y = np.meshgrid(self.xs, self.ys, indexing='ij')
        h = np.full(X.shape, floor + layer)
        if bumps is None:   # 무작위 둔덕·구덩이 4개
            bumps = [(self.rng.uniform(a['x_min'], a['x_max']), self.rng.uniform(a['y_min'], a['y_max']),
                      self.rng.uniform(-amp_max, amp_max), self.rng.uniform(25, 60)) for _ in range(4)]
        for bx, by, amp, sig in bumps:
            h += amp * np.exp(-((X - bx) ** 2 + (Y - by) ** 2) / (2 * sig ** 2))
        self.h = np.maximum(h, floor)
        self.pool = np.zeros(len(self.ys))
        self.a = cfg['force']['drag_gain_n_per_mm']
        self.c = carry_gain
        self.noise = noise
        self.dt = 1.0 / rate_hz
        self.speed = speed
        self.t = 0.0
        self.pose = np.array([a['x_max'] + 30.0, (a['y_min'] + a['y_max']) / 2, floor + 60.0, *cfg['plate']['orientation']])
        self.target = None
        self.vel = 0.0
        self.applied = np.zeros(6)
        self.tool, self.tcp = 'Tool Weight', 'GripperDA_v1'
        self.stopped = False
        self.last_dir = -1.0

    def now(self):
        return self.t

    # ---------- RealRobot 과 같은 함수 ----------
    def get_tool(self):
        return self.tool

    def get_tcp(self):
        return self.tcp

    def set_tool(self, name):
        self.tool = name
        return True

    def set_tcp(self, name):
        self.tcp = name
        return True

    def get_pose(self):
        return self.pose.tolist()

    def move_line(self, pos, vel, acc, wait=True):
        self.target = np.array(pos, dtype=float)
        self.vel = float(vel)
        self.stopped = False
        if wait:
            while self.is_moving():
                self.read()
        return True

    def is_moving(self):
        return self.target is not None

    def stop(self, mode=2):
        self.target = None
        self.stopped = True
        return True

    def read(self):
        """한 주기 진행 후 (자세, ext_tcp_force) 를 돌려준다."""
        if self.speed > 0:
            self._time.sleep(self.dt / self.speed)
        self.t += self.dt
        self.applied = np.zeros(6)
        if self.target is not None:
            d = self.target - self.pose
            dist = float(np.linalg.norm(d[:3]))
            step = self.vel * self.dt
            nxt = self.target.copy() if dist <= step else self.pose + d * (step / dist)
            if dist <= step:
                nxt[3:] = self.target[3:]
            self._advance(self.pose, nxt)
            self.pose = nxt
            if dist <= step:
                self.target = None
        else:
            self._advance(self.pose, self.pose)
        sg = self.cfg['force']['sign']          # 읽은 값 = sign × 가해진 힘
        ext = sg * self.applied + OFFSET + 0.3 * math.sin(self.t / 40.0) * np.array([1, 0.5, 0.5, 0, 0, 0])
        if self.noise:
            ext += self.nrng.normal(0, [0.04, 0.04, 0.07, 0.01, 0.01, 0.016])
            if self.applied[0] > 0.5 and self.rng.random() < 0.08:   # 알갱이가 걸렸다 풀리는 튐
                k = self.rng.expovariate(2.0)
                ext[0] += sg * k * self.applied[0]
                ext[5] += sg * k * self.applied[5]
        return self.pose.tolist(), ext.tolist()

    # ---------- 자갈 ----------
    def _blade(self, pose):
        """날 위치: 각 y 줄에서 날이 지나는 x (None 이면 판이 그 줄에 없음)."""
        w = self.cfg['plate']['width']
        yaw = math.radians(pose[3] - self.cfg['plate']['orientation'][0])
        half = w / 2 * math.cos(yaw)
        dy = self.ys - pose[1]
        on = np.abs(dy) <= half
        return pose[0] + dy * math.tan(yaw), on, yaw

    def _advance(self, p0, p1):
        z = p1[2]
        if z < self.floor:   # 바닥 접촉: 받치는 힘 (+Z)
            self.applied[2] += 20.0 * (self.floor - z)
        x0, on, _ = self._blade(p0)
        x1, _, yaw = self._blade(p1)
        if p1[2] > p0[2] + 0.5 and self.pool.sum() > 0:
            self._drop(p1)
        n_on = max(1, int(on.sum()))
        f = np.zeros(len(self.ys))
        for j in np.nonzero(on)[0]:
            lo, hi = sorted((x1[j], x0[j]))
            ix = np.nonzero((self.xs >= lo - self.dx / 2) & (self.xs <= hi + self.dx / 2))[0]
            if len(ix) == 0:
                continue
            col = self.h[ix, j]
            moving = abs(x1[j] - x0[j]) > 1e-9
            if moving:   # 날 바로 앞(아직 안 깎인 칸)의 깊이 — 칸 단위로 끊기지 않게
                ahead = x1[j] + (self.dx if x1[j] > x0[j] else -self.dx)
                k = int(np.clip(np.rint((ahead - self.xs[0]) / self.dx), 0, len(self.xs) - 1))
                depth = max(0.0, float(self.h[k, j]) - z, float(np.max(col)) - z)
            else:
                depth = float(np.max(np.maximum(0.0, col - z)))
            if moving:
                cut = np.maximum(0.0, col - z)
                self.pool[j] += cut.sum() * self.dx
                col = col - cut
                need = np.maximum(0.0, z - col)
                need = np.minimum(need, np.maximum(0.0, z - self.floor))
                for k in range(len(col)):    # 지나가며 낮은 곳을 채움
                    put = min(need[k], self.pool[j] / self.dx)
                    col[k] += put
                    self.pool[j] -= put * self.dx
                self.h[ix, j] = col
                f[j] = self.a * depth / n_on + self.c * self.pool[j] / n_on
            elif depth > 0:   # 멈춘 채 박혀 있으면 위로 받치는 힘만
                self.applied[2] += 0.2 * depth / n_on
        if abs(yaw) > 1e-3 and p1[0] < p0[0]:   # 비튼 날: 운반량이 +yaw 쪽(+Y)으로 흐름
            frac = min(1.0, abs(math.tan(yaw)) * (p0[0] - p1[0]) / self.dy)
            idx = np.nonzero(on)[0]
            order = idx if yaw < 0 else idx[::-1]
            for j in order:
                nb = j + (1 if yaw > 0 else -1)
                if nb in idx:
                    m = self.pool[j] * frac
                    self.pool[j] -= m
                    self.pool[nb] += m
        dirn = 1.0 if p1[0] > p0[0] else -1.0
        if abs(p1[0] - p0[0]) > 1e-9:
            self.last_dir = dirn
        self.applied[0] += -dirn * f.sum()
        self.applied[5] += dirn * float(np.sum((self.ys - p1[1]) / 1000.0 * f))
        self.applied[1] += -f.sum() * math.tan(yaw)

    def _drop(self, pose):
        x_blade, _, _ = self._blade(pose)
        for j in range(len(self.ys)):
            if self.pool[j] <= 0:
                continue
            L = max(10.0, math.sqrt(self.pool[j] / 0.35))   # 안식각 ~35° 로 퍼지는 길이
            if self.last_dir < 0:
                ix = np.nonzero((self.xs < x_blade[j]) & (self.xs >= x_blade[j] - L))[0]
            else:
                ix = np.nonzero((self.xs > x_blade[j]) & (self.xs <= x_blade[j] + L))[0]
            if len(ix) == 0:
                ix = np.array([int(np.argmin(np.abs(self.xs - x_blade[j])))])
            self.h[ix, j] += self.pool[j] / (len(ix) * self.dx)
            self.pool[j] = 0.0

    # ---------- 화면·시험용 정답 ----------
    def truth(self):
        """칸(줄 × 좌우) 별 실제 평균 높이."""
        a = self.cfg['area']
        edges = np.linspace(a['x_min'], a['x_max'], a['rows'] + 1)
        yc = (a['y_min'] + a['y_max']) / 2
        out = []
        for r in range(a['rows']):
            ix = (self.xs >= edges[r]) & (self.xs < edges[r + 1] + (1e-9 if r == a['rows'] - 1 else 0))
            for side, mask in ((0, self.ys >= yc), (1, self.ys < yc)):
                out.append({'row': r, 'side': side, 'h': float(self.h[np.ix_(ix, mask)].mean())})
        return out

    def grid(self, step=4):
        return {'x0': float(self.xs[0]), 'y0': float(self.ys[0]), 'dx': self.dx * step, 'dy': self.dy,
                'floor': self.floor, 'h': np.round(self.h[::step, :], 2).tolist()}
