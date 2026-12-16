"""강화학습 정책으로 쓸기 계획 (2026-12-16, flat_robust_search:=rl). plan_sweep.plan_robust 가 부름. PyTorch 없이 numpy 로만 계산.

정책(rl_policy.npz)은 시뮬레이션에서 담금질 계획을 따라 배운 뒤 PPO 로 배운 것. 예상 지도를 보고 쓸기(시작 x → 끝 x → 깎는 높이)를 하나씩 고르고 '끝내기'를 고르면 계획 하나가 끝난다.
계획을 여러 개 뽑아 J 가 가장 낮은 것을 쓴다. 벽·끝 x·점수 계수·모래 가정이 배울 때와 다르면 쓰지 않는다 (다시 배워야 함).
"""
import ctypes as ct
import os
import time

import numpy as np

from paving_flatten import anneal

BATCH, MAX_N, STOP = 256, 30, 59   # 한 번에 뽑는 계획 수, 쓸기 최대 수, 시작 x 자리 59번 = 끝내기
TOP_RANGE, SD_MAX = (5.2, 7.7), 5.5   # 배운 지도 범위: 벽 윗면 − 평균 높이, 처음 σ


def condition(c):
    """정책이 배운 조건과 맞춰 볼 값들."""
    from paving_flatten import plan_sweep as ps
    return np.array([c["flat_end_x"], c["flat_far_x"], c["flat_wall_top_z"], c["flat_wall_margin"], c["flat_robust_lost"], c["flat_drag_mm"],
                     c.get("flat_max_load", 0.0), ps.PILE_H, ps.PILE_SLOPE, *ps.WALL_X, *ps.ROBUST_EVAL, *ps.ROBUST_CUTS,
                     *[v for e in ps.ROBUST_ENS for v in e]], float)


def load_policy(c):
    with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rl_policy.npz")) as f:
        w = {k: f[k] for k in f.files}
    now, was = condition(c), w.pop("condition")
    if now.shape != was.shape or not np.allclose(now, was, atol=1e-6):
        raise ValueError("벽·끝 x·점수 계수·모래 가정이 정책이 배운 조건과 다름 → 다시 배워야 함")
    return w


def _gelu(x):   # 0.5·x·(1 + erf(x/√2)), erf 는 Abramowitz–Stegun 7.1.26 (오차 1.5e-7)
    z = np.abs(x) * np.float32(0.70710678)
    t = 1 / (1 + np.float32(0.3275911) * z)
    e = 1 - t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * np.exp(-z * z)
    return (0.5 * x * (1 + np.sign(x) * e)).astype(np.float32)


class Policy:
    def __init__(self, w):
        self.w = w
        i = np.arange(59)
        self.near = np.abs(i[:, None] - i[None]) < 4        # 20 mm 보다 짧은 쓸기는 없음
        self.rel = w["rel"][i[None] - i[:, None] + 58]      # [시작][끝]

    def lin(self, k, x):
        return x @ self.w[k + ".weight"].T + self.w[k + ".bias"]

    def mlp(self, k, x):
        return self.lin(k + ".2", _gelu(self.lin(k + ".0", x)))

    def norm(self, k, x):
        x = x - x.mean(-1, keepdims=True)
        return x / np.sqrt((x * x).mean(-1, keepdims=True) + 1e-5) * self.w[k + ".weight"] + self.w[k + ".bias"]

    def features(self, x):
        """x [B][4][305] → 5 mm 자리마다의 특징 [B][59][64], 전체 특징 [B][64]"""
        t = np.stack([x[:, :, 10 * k:10 * k + 15].reshape(len(x), 60) for k in range(30)], 1)
        t = self.lin("emb", t) + self.w["pos"]
        for b in range(3):
            t = t + self.mlp(f"tm.{b}", self.norm(f"n1.{b}", t).transpose(0, 2, 1)).transpose(0, 2, 1)
            t = t + self.mlp(f"cm.{b}", self.norm(f"n2.{b}", t))
        g = self.lin("g", np.concatenate([t.mean(1), t.max(1)], 1))
        return self.lin("up", t).reshape(len(x), 60, 64)[:, :59] + g[:, None], g

    def logits(self, x):
        """자리별 점수 3단계를 앞 선택에 따라 차례로 내는 함수들"""
        P, g = self.features(x)
        r = np.arange(len(x))
        first = lambda: np.concatenate([self.mlp("q0", P)[:, :, 0], self.lin("st", g)], 1)  # noqa: E731
        second = lambda i: np.where(self.near[i], -1e9, (self.lin("k1", P) @ self.mlp("q1", np.concatenate([P[r, i], g], 1))[:, :, None])[:, :, 0] / 8 + self.rel[i])  # noqa: E731
        third = lambda i, j: self.mlp("q2", np.concatenate([P[r, i], P[r, j], g], 1))  # noqa: E731
        return first, second, third


def observe(G, T, wall_top):
    """지도 [B][가정][305] → 평균 높이, 퍼진 정도, 왼쪽부터 쌓은 양, 벽까지 높이"""
    m = G.mean(1) - T
    x = np.empty((len(G), 4, G.shape[2]), np.float32)
    x[:, 0], x[:, 1], x[:, 2], x[:, 3] = m / 5, G.std(1) / 2, np.cumsum(m, 1) / 200, (wall_top - T) / 6
    return x


def search(g0, conf, cuts, caps, effs, c, plans, seed, max_s):
    """반환 (계획 [(x0, x1, 높이 번호)], J, 뽑은 계획 수). max_s 초가 지나면 그때까지 뽑은 것 중 가장 좋은 계획."""
    pol, lib = Policy(load_policy(c)), anneal.load_lib()
    g0 = np.asarray(g0, float)
    T, top, ev = conf["T"], conf["wall_top"], slice(conf["ev0"], conf["ev1"] + 1)
    sd0 = float(g0[ev].std())
    if not TOP_RANGE[0] <= top - T <= TOP_RANGE[1] or sd0 > SD_MAX:
        raise ValueError(f"지도가 배운 범위 밖: 벽까지 {top - T:.1f} mm (배운 범위 {TOP_RANGE}), σ {sd0:.1f} (최대 {SD_MAX})")
    cf = anneal.make_conf(len(g0), conf, cuts, caps, effs)
    rng, t0, best, done = np.random.default_rng(seed), time.monotonic(), (np.inf, []), 0

    def pick(lg):   # 점수대로 무작위로 고름 (Gumbel). 첫 계획만 가장 높은 것
        z = lg + rng.gumbel(size=lg.shape)
        if idx[0] == 0:
            z[0] = lg[0]
        return z.argmax(1)

    while done < plans:
        G = np.ascontiguousarray(np.broadcast_to(g0, (BATCH, len(effs), len(g0)))).copy()
        lost, sig, tm, act = np.zeros(BATCH), np.full(BATCH, sd0), np.zeros(BATCH), np.ones(BATCH, np.int32)
        hist = [[] for _ in range(BATCH)]
        for _ in range(MAX_N):
            idx = np.flatnonzero(act)
            if not len(idx):
                break
            first, second, third = pol.logits(observe(G[idx], T, top))
            i = pick(first())
            go = i != STOP
            i = np.minimum(i, 58)
            j = pick(second(i))
            h = pick(third(i, j))
            act[idx[~go]] = 0
            sw = (anneal.Sweep * BATCH)()
            for b, a, e, k in zip(idx[go], i[go], j[go], h[go]):
                s = (conf["xn"] + 5 * int(a), conf["xn"] + 5 * int(e), int(k))
                sw[b] = anneal.Sweep(*s)
                hist[b].append(s)
                tm[b] += abs(s[1] - s[0]) / 10 + 20
            lib.apply_batch(G.ctypes.data_as(anneal.PD), ct.byref(cf), BATCH, sw, act.ctypes.data_as(ct.POINTER(ct.c_int)),
                            lost.ctypes.data_as(anneal.PD), sig.ctypes.data_as(anneal.PD))
        J = sig + conf["lost_w"] * lost + conf["time_w"] * tm
        done += BATCH
        for b in np.argsort(J):   # 빈 계획(바로 끝내기)은 쓰지 않음
            if hist[b]:
                if J[b] < best[0]:
                    best = (float(J[b]), hist[b])
                break
        if time.monotonic() - t0 > max_s:
            break
    if not best[1]:
        raise RuntimeError("정책이 쓸기를 고르지 않음")
    return best[1], best[0], done
