"""y 축(인도 폭 방향) 정리 계획 — 날 90° 회전 쓸기 (v3 R3, 2026-12-15). 로봇 없이 시험 가능, 실측 미검증.

상태 G[가정, y, x]: 12가지 가정(plan_sweep.ROBUST_ENS)마다 따로 예상한 2D 지도. 앞 쓸기의 예상을 그대로 이어받는다 (중간 재측정 없음).
sim_lines 는 sweep_model.simulate 와 같은 모델을 여러 줄 한꺼번에 계산한다 (시험: test_plan_y 에서 값이 같음).
plan_y: 후보 격자(쓸기 하나, 또는 x 전 구간을 덮는 4곳 묶음)에서 점수가 가장 좋아지는 것을 차례로 붙인 뒤, 무작위로 고쳐 좋아질 때만 남긴다 (plan_robust 와 같은 방식).
쓸기 = dict(axis='y', xc, y0, y1, z, cut). y 는 인도 가운데 기준, 날 끝선 75 mm 가 x 방향 (xc ± 37).
"""
import random

import numpy as np

from paving_flatten.plan_sweep import ROBUST_ENS
from paving_flatten.sweep_model import PILE_H, PILE_SLOPE, WALL_X, grid, load_cap
from paving_flatten.sweep_model2d import NX, NY, WALL_Y, band, ix, iy

Y_REACH = 35            # 날 가운데가 갈 수 있는 |y|: 옆벽 40 − 날 반두께 약 5 (V5 4.5~4.8)
XC_RANGE = (396, 618)   # 돌린 날(길이 75)이 양 끝벽 사이에 들어가는 xc: 벽 + 37 + 여유 약 4
D = np.array([d for d, _ in ROBUST_ENS])
ETA = np.array([e for _, e in ROBUST_ENS])


def sim_lines(g, p0, p1, cut, cap, T, eta, wall_top=None):
    """줄마다 쓸기 하나. g[줄, 칸] (바뀜), p0→p1 은 칸 번호, cut·cap·eta 는 줄마다. 반환 줄마다 잃은 양.
    wall_top: 벽 윗면 z. 주면 날을 들 때 실은 모래가 날 앞에서 양쪽 비탈(PILE_SLOPE)로 무너져 쌓이고, 벽은 윗면까지 막는다 (heap).
    None 이면 simulate 와 같음 (날 앞쪽으로만 쏟고 벽에 닿으면 모두 잃음)."""
    n, L = g.shape
    d = -1 if p1 < p0 else 1
    carry, lost = np.zeros(n), np.zeros(n)
    fill_to = np.minimum(T, cut)
    for i in range(p0, p1 + d, d):
        if not 0 <= i < L:
            continue
        c = g[:, i]
        hi = c > cut
        carry = carry + np.where(hi, c - cut, 0.0)
        over = np.where(hi, np.maximum(carry - cap, 0.0), 0.0)
        lost += over
        carry -= over
        f = np.where(~hi & (c < fill_to), np.minimum(fill_to - c, carry) * eta, 0.0)
        g[:, i] = np.where(hi, cut, c + f)
        carry -= f
    if wall_top is not None:
        return lost + heap(g, p1 + 2 * d, carry, wall_top)
    h = PILE_H
    while True:
        on = carry > 0.01
        if not on.any():
            return lost
        k = 0
        while on.any():
            i = p1 + d * (k + 1)
            if not 0 <= i < L:
                lost += np.where(on, carry, 0.0)
                carry = np.where(on, 0.0, carry)
                break
            lim = cut + h - PILE_SLOPE * k
            on = on & (g[:, i] < lim)
            f = np.where(on, np.minimum(carry, lim - g[:, i]), 0.0)
            g[:, i] += f
            carry = carry - f
            on = on & (carry > 0.01)
            k += 1
        h += 0.5


def heap(g, ic, V, wall_top):
    """줄마다 부피 V 를 칸 ic 를 꼭대기로 양쪽 비탈 더미로 쌓음 (g 바뀜). 꼭대기 높이는 이분법. 반환 벽 윗면 위로 나간 양."""
    L = g.shape[1]
    ic = min(max(ic, 0), L - 1)
    fall = PILE_SLOPE * np.abs(np.arange(L) - ic)
    lo = g.min(1)
    hi = (g + fall).max(1) + V
    for _ in range(16):
        mid = (lo + hi) / 2
        more = np.maximum(mid[:, None] - fall - g, 0.0).sum(1) < V
        lo, hi = np.where(more, mid, lo), np.where(more, hi, mid)
    n = np.maximum(g, hi[:, None] - fall)
    over = np.where(V[:, None] > 0, np.maximum(n - np.maximum(g, wall_top), 0.0), 0.0)
    g[:] = np.where(V[:, None] > 0, n - over, g)
    return over.sum(1)


def apply(G, s, T, c, y_wall=False):
    """쓸기 하나를 모든 가정에 적용 (G 바뀜). 반환 가정마다 잃은 양 mm³. y_wall: y 쓸기에서 옆벽이 모래를 막음 (sim_lines wall_top)."""
    E = len(D)
    cut = s["z"] - D
    cap = np.array([load_cap(v, c) for v in cut])
    if s.get("axis") == "y":
        b = band(s["xc"], lo=WALL_X[0], hi=WALL_X[1])
        a0, a1 = ix(b[0]), ix(b[-1]) + 1
        sub = G[:, :, a0:a1].transpose(0, 2, 1).reshape(-1, NY).copy()
        p0, p1 = iy(s["y0"]), iy(s["y1"])
    else:
        b = band(0.0)
        a0, a1 = iy(b[0]), iy(b[-1]) + 1
        sub = G[:, a0:a1, :].reshape(-1, NX).copy()
        p0, p1 = ix(s["x0"]), ix(s["x1"])
    w = a1 - a0
    lost = sim_lines(sub, p0, p1, np.repeat(cut, w), np.repeat(cap, w), T, np.repeat(ETA, w),
                     c["flat_wall_top_z"] if y_wall and s.get("axis") == "y" else None)
    if s.get("axis") == "y":
        G[:, :, a0:a1] = sub.reshape(E, w, NY).transpose(0, 2, 1)
    else:
        G[:, a0:a1, :] = sub.reshape(E, w, NX)
    return lost.reshape(E, w).sum(1)


def ensemble(H):
    return np.repeat(np.asarray(H, float)[None], len(D), 0)


def map_from_lanes(lanes, ends):
    """롤러 줄 윗면 {y: [(x, z)]} + 끝점 [(x, z)] (롤러 기준으로 맞춘 값) → 2D 추정 지도 [y, x]. 줄 사이 직선, 바깥 줄 밖은 그 줄 값."""
    ys = sorted(lanes)
    P = np.array([grid(*zip(*sorted(list(lanes[y]) + list(ends)))) for y in ys])
    yy = np.arange(WALL_Y[0], WALL_Y[1] + 1)
    return np.array([np.interp(yy, ys, P[:, j]) for j in range(NX)]).T


def cross(G):
    """x 정리를 뒤에 할 때의 목표: x 쓸기는 모래를 x 로만 옮기므로, y 줄마다의 x 평균 높이가 같아야 한다 → 그 σ."""
    b = band(0.0)
    return G[:, iy(b[0]):iy(b[-1]) + 1, ix(361):ix(654) + 1].mean(2).std(1)


def flat2d(G):
    """y 정리가 마지막일 때의 목표: 면 전체 σ (x 365~650 × 인도 폭)."""
    return G[:, :, ix(365):ix(650) + 1].reshape(len(G), -1).std(1)


def plan_y(G0, T, c, goal, max_n=10, iters=300, seed=0, min_gain=0.01):
    """반환 (쓸기 목록, 예상 G, info). 점수 = 가정 평균(goal + 0.005·잃음/75) + 0.0005·시간. 쓸기가 이득이 없으면 빈 목록."""
    z_lo, z_hi = c["floor_z"] + c["floor_margin"], c["start_z"] - 1.0

    def fix(s):
        s["xc"] = min(max(s["xc"], XC_RANGE[0]), XC_RANGE[1])
        s["y0"], s["y1"] = (min(max(s[k], -Y_REACH), Y_REACH) for k in ("y0", "y1"))
        s["z"] = s["cut"] = round(min(max(s["z"], z_lo), z_hi), 3)
        return s

    def cost(G, lost, sw):
        t = sum(abs(s["y1"] - s["y0"]) / 10.0 + 20.0 for s in sw)
        return float(np.mean(goal(G) + 0.005 * lost / 75.0)) + 0.0005 * t

    def run(sw):
        G, lost = G0.copy(), np.zeros(len(D))
        for s in sw:
            lost += apply(G, s, T, c)
        return G, lost, cost(G, lost, sw)

    cur, (G, lost, cj) = [], run([])
    j0 = cj
    one = [dict(axis="y", xc=xc, y0=a, y1=b, z=T + dz) for xc in (396, 433, 470, 507, 544, 581, 618)
           for a, b in ((-35, 10), (-35, 25), (35, -10), (35, -25)) for dz in (0.0, 0.5, 1.0, 2.0, 3.0, 4.5)]
    ways = [((-35, 25),), ((35, -25),), ((-35, 0), (35, 0)), ((0, -35), (0, 35))]   # 한쪽으로 / 양쪽→가운데 / 가운데→양쪽
    cand = [[s] for s in one] + [[dict(axis="y", xc=xc, y0=a, y1=b, z=T + dz) for a, b in w for xc in (396, 470, 544, 618)]
                                 for w in ways for dz in (0.0, 0.5, 1.0, 2.0, 3.0, 4.5)]
    while len(cur) < max_n:
        best = None
        for group in cand:
            if len(cur) + len(group) > max_n:
                continue
            G1, s1, l1 = G.copy(), [fix(dict(s)) for s in group], lost
            for s in s1:
                l1 = l1 + apply(G1, s, T, c)
            j = cost(G1, l1, cur + s1)
            if best is None or j < best[0]:
                best = (j, s1, G1, l1)
        if best[0] > cj - min_gain:
            break
        cj, cur, G, lost = best[0], cur + best[1], best[2], best[3]
    rnd, n_ok = random.Random(seed), 0
    for _ in range(iters if cur else 0):
        sw = [dict(s) for s in cur]
        op, s = rnd.random(), rnd.choice(sw)
        if op < 0.3:
            s["xc"] += rnd.choice((-20, -10, -5, 5, 10, 20))
        elif op < 0.65:
            s[rnd.choice(("y0", "y1"))] += rnd.choice((-10, -5, 5, 10))
        elif op < 0.85:
            s["z"] += rnd.choice((-1.0, -0.5, 0.5, 1.0))
        elif op < 0.92:
            sw.pop(rnd.randrange(len(sw)))
        elif len(sw) < max_n:
            sw.insert(rnd.randrange(len(sw) + 1), dict(rnd.choice(one)))
        sw = [fix(s) for s in sw]
        if any(abs(s["y1"] - s["y0"]) < 10 for s in sw):
            continue
        G1, l1, j = run(sw)
        if j < cj:
            cur, G, lost, cj, n_ok = sw, G1, l1, j, n_ok + 1
    return cur, G, dict(J0=round(j0, 3), J=round(cj, 3), n=len(cur), accepted=n_ok)


TILES = (396, 470, 544, 618)   # 돌린 날(75 mm) 네 번으로 x 359~655


def level(sub):
    """sub[가정, x, y] 의 좌우 고르기: x 마다 폭 방향 σ 의 평균 (가정마다). 높이는 보지 않는다."""
    return sub.std(2).mean(1)


def plan_y_level(G0, c, max_n=4, min_gain=0.05, w_lost=0.001, beam=3, dx=10):
    """좌우를 평평하게만 하는 y 계획 (사용자 2026-12-15: 낮아지더라도 평평하게). 높이는 뒤의 x 정리가 맞춘다.
    TILES 구간마다 따로: 쓸기를 하나씩 붙이는 빔 탐색, 쓸기 하나가 점수(level + w_lost·잃음 mm²)를 min_gain 넘게 줄일 때만. 시간 벌점 없음.
    계획은 x 를 dx mm 마다 본다. 반환 (쓸기 목록, info)."""
    z_lo, z_hi = c["floor_z"] + c["floor_margin"], c["start_z"] - 1.0
    E, out, info = len(D), [], []
    for xc in TILES:
        b = band(xc, lo=WALL_X[0], hi=WALL_X[1])
        S0 = G0[:, :, ix(b[0]):ix(b[-1]) + 1:dx].transpose(0, 2, 1)
        w, m = S0.shape[1], float(S0.mean())
        zs = sorted({round(min(max(m + v / 2, z_lo), z_hi), 2) for v in range(-6, 5)})
        ways = [(sg * 35, -sg * e) for sg in (-1, 1) for e in (35, 30, 20, 10, 0, -10)]
        best = (float(level(S0).mean()), [], S0.copy(), np.zeros(E))
        j0, front = best[0], [best]
        for _ in range(max_n):
            new = []
            # 같은 길(y0→y1)의 후보(빔 × 높이)를 한꺼번에 계산. 줄 순서: 빔, 높이, 가정, x
            nb, nz = len(front), len(zs)
            base = np.stack([f[2] for f in front])[:, None].repeat(nz, 1)
            cut = np.repeat(np.tile((np.array(zs)[:, None] - D).ravel(), nb), w)
            cap = np.repeat(np.tile(np.array([load_cap(z - d, c) for z in zs for d in D]), nb), w)
            eta = np.repeat(np.tile(ETA, nb * nz), w)
            for y0, y1 in ways:
                g = base.reshape(-1, NY).copy()
                l1 = sim_lines(g, iy(y0), iy(y1), cut, cap, 99.0, eta, c["flat_wall_top_z"]).reshape(nb, nz, E, w).mean(3)
                g = g.reshape(nb, nz, E, w, NY)
                q = g.std(4).mean(3)
                for i, (_, sw, _, lost) in enumerate(front):
                    for k, z in enumerate(zs):
                        new.append((float((q[i, k] + w_lost * (lost + l1[i, k])).mean()), sw + [(y0, y1, z)], g[i, k], lost + l1[i, k]))
            new.sort(key=lambda t: t[0])
            front = new[:beam]
            if front[0][0] < best[0] - min_gain * (len(front[0][1]) - len(best[1])):
                best = front[0]
        out += [dict(axis="y", xc=xc, y0=a, y1=b_, z=z, cut=z) for a, b_, z in best[1]]
        info.append(dict(xc=xc, level0=round(j0, 3), level=round(float(level(best[2]).mean()), 3), lost=round(float(best[3].mean()), 1), n=len(best[1])))
    return out, info
