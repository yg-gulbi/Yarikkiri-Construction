"""쓸기 시뮬레이션 모델 (계획 방법과 따로, 2026-12-13 정리: plan_sweep.py 에서 옮김).

grid: 잰 점 → 1 mm 칸 지도. simulate: 쓸기 목록을 지도에 적용(실어 감, 채움, 끝 더미, 벽 밖 잃음). load_cap: 한 번에 실을 양 상한.
plan_sweep(계획), scraper_pick(예상), live_view(화면), offset_report(δ 판단) 가 같이 쓴다. 실측으로 검증되지 않은 모델 (E17·E19·E20).
"""


PILE_H, PILE_SLOPE = 4.0, 0.4   # 날 앞 더미: 높이 4 mm, 비탈 약 22° (안식각 가정, 실측 아님)
WALL_X = (355, 659)   # 실제 벽 354.6·659.4 (surface_report.WALLS) 를 1 mm 칸으로


def load_cap(cut, c):
    """한 번에 날 앞에 실을 수 있는 양 (mm², 날 폭 1 mm 당). 사용자 2026-12-13: "인도 레고 블럭 높이 이상으로 안 올라가도록".

    날 앞 더미를 안식각 비탈의 쐐기로 본다: 깎는 높이 cut 위로 H 까지 쌓이면 넓이 = H² / (2·tanθ).
    H = 벽 윗면(flat_wall_top_z) − 여유(flat_wall_margin) − cut. 날 폭 75 mm, 인도 안쪽 80 mm 라 벽보다 높게 쌓이면 옆 벽 너머로 넘친다.
    flat_max_load > 0 이면 그 값을 그대로 쓴다.
    """
    if c.get("flat_max_load", 0.0) > 0:
        return float(c["flat_max_load"])
    H = max(0.0, c.get("flat_wall_top_z", 31.2) - c.get("flat_wall_margin", 3.0) - cut)
    return max(1.0, H * H / (2.0 * c.get("flat_repose_tan", 0.7)))   # 0 이면 simulate 가 상한 없음으로 봄 → 날이 벽 윗면 근처일 때도 1 이상


def grid(xs, zs, walls=WALL_X):
    """잰 점 사이를 직선으로 이어 1 mm 칸 높이로 (양 끝 바깥은 끝 값)."""
    pts = sorted(zip(xs, zs))
    out = []
    for x in range(walls[0], walls[1] + 1):
        if x <= pts[0][0]:
            out.append(pts[0][1])
        elif x >= pts[-1][0]:
            out.append(pts[-1][1])
        else:
            for (xa, za), (xb, zb) in zip(pts, pts[1:]):
                if xa <= x <= xb:
                    out.append(za + (zb - za) * (x - xa) / (xb - xa))
                    break
    return out


def simulate(g, sweeps, T, walls=WALL_X, upto=None, fill_eff=1.0, wall_top=None):
    """쓸기 예상 (시뮬레이션 페이지와 같은 모델). g: grid() 결과 (바뀜).

    날이 지나가면 cut 위는 실어 가고, T(또는 cut 중 낮은 쪽) 아래는 실은 것으로 채움. 끝에서 남은 양은 날 앞에 비탈 더미로 쏟고 (PILE_H, PILE_SLOPE),
    벽 밖으로 나가는 양은 잃음. upto=(k, x): k 번째 쓸기(0부터)는 x 까지만 진행하고 멈춤 (실시간 표시).
    반환 잃은 양 (mm², 날 폭 1 mm 당). wall_top 을 주면 쓸기 끝에 벽 윗면보다 높게 쏟은 양도 더한다 (옆 벽을 넘을 수 있는 양, 지도에서 빼지는 않음. 2026-12-16).
    """
    lost = 0.0
    for k, s in enumerate(sweeps):
        if upto and k > upto[0]:
            break
        x0, x1 = int(round(s["x0"])), int(round(s["x1"]))
        part = upto and k == upto[0]
        if part:
            x1 = int(round(min(max(upto[1], min(x0, x1)), max(x0, x1))))
        d = -1 if x1 < x0 else 1
        fill_to, carry = min(T, s["cut"]), 0.0
        for x in range(x0, x1 + d, d):
            i = x - walls[0]
            if not 0 <= i < len(g):
                continue
            if g[i] > s["cut"]:
                g_i0 = g[i]
                carry += g[i] - s["cut"]
                g[i] = s["cut"]
                cap = s.get("cap")
                if cap and carry > cap:
                    if s.get("lift_at_cap"):   # 계획: 이 칸에서 상한을 넘으면 이 칸은 깎지 않고 바로 앞 칸에서 든다
                        carry -= g_i0 - s["cut"]
                        g[i] = g_i0
                        x1 = x - d
                        s["x1"] = float(x1)
                        break
                    lost += carry - cap      # 실행: 상한 넘는 몫은 옆 벽 너머로 넘친다고 봄
                    s["overflow"] = round(s.get("overflow", 0.0) + carry - cap, 1)
                    carry = cap
            elif g[i] < fill_to and carry > 0:   # fill_eff < 1: 지나가며 구멍에 떨어뜨리는 몫이 일부만 (나머지는 계속 실려 감, 2026-12-13 E17 비교용)
                f = min(fill_to - g[i], carry) * fill_eff
                g[i] += f
                carry -= f
        h = PILE_H   # 진행 중인 쓸기(part)는 지금 실은 양을 날 앞 더미로 보여 줌
        while carry > 0.01:   # 끝에서 날 앞으로 쏟음: 날 높이 cut + h 에서 1 mm 마다 PILE_SLOPE 씩 낮아지는 비탈. 더 높은 땅에 막히면 h 를 올려 다시
            n = 0
            while carry > 0.01:
                i = x1 + d * (n + 1) - walls[0]
                if not 0 <= i < len(g):   # 벽 넘음
                    lost += carry
                    carry = 0.0
                    break
                lim = s["cut"] + h - PILE_SLOPE * n
                if g[i] >= lim:
                    break
                f = min(carry, lim - g[i])
                if wall_top is not None:
                    lost += max(0.0, g[i] + f - max(g[i], wall_top))
                g[i] += f
                carry -= f
                n += 1
            h += 0.5
        if part:
            break
    return lost
