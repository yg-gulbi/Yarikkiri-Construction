"""높이 지도(남는 양·모자란 양)로 쓸기 경로를 짠다 (2026-12-13, 사용자: "남는 양 모자란 양을 기준으로 계획해서 스윕").

입력: 점별 x, 윗면 z (빈 곳은 floor_z + 1), 목표 높이 T.
방법 (욕심쟁이, 한 번에 하나):
  1. e = z − T. e > tol 인 연속 구간 = 남는 곳, e < −tol = 모자란 곳.
  2. 남는 양(Σ e·점 몫 길이)이 가장 큰 남는 곳을 고른다.
  3. 가운데끼리 가장 가까운 모자란 곳으로 보낸다 (같으면 더 많이 모자란 곳).
  4. 쓸기 = 남는 곳의 반대쪽 끝(점 몫 길이 절반 바깥)에 꽂아, 모자란 곳 안으로 들어가 실어 온 양만큼 메워질 때까지 간 x 에서 든다.
     높이는 T. 목적지가 작은 x 쪽이면 −X 당기기, 큰 x 쪽이면 +X 밀기.
  5. 남는 곳은 T 로 깎였고 모자란 곳은 그만큼 채워졌다고 보고 e 를 고친 뒤 되풀이 (최대 max_strokes).
남는 곳이 남았는데 모자란 곳이 없으면 멈춘다.
"""


def weights(xs):
    """점마다 맡는 x 길이 (이웃 점과의 가운데까지)."""
    n = len(xs)
    if n == 1:
        return [1.0]
    w = []
    for i in range(n):
        lo = xs[i] - (xs[i] - xs[i - 1]) / 2 if i > 0 else xs[i] - (xs[1] - xs[0]) / 2
        hi = xs[i] + (xs[i + 1] - xs[i]) / 2 if i < n - 1 else xs[i] + (xs[-1] - xs[-2]) / 2
        w.append(hi - lo)
    return w


def regions(es, tol, sign):
    """sign=+1: e > tol 인 연속 구간, −1: e < −tol. (i0, i1) 목록 (포함)."""
    out, i0 = [], None
    for i, e in enumerate(es + [0.0]):
        on = i < len(es) and (e > tol if sign > 0 else e < -tol)
        if on and i0 is None:
            i0 = i
        if not on and i0 is not None:
            out.append((i0, i - 1))
            i0 = None
    return out


def plan(xs, zs, T, tol=0.5, x_min=360.0, x_max=658.0, max_strokes=6, min_len=20.0, cut_dz=0.0):
    """cut_dz: 쓸기 높이가 T + cut_dz 라서 남는 곳이 그만큼 덜 깎인다고 보고 e 를 남긴다 (실어 가는 양도 그만큼 적음)."""
    pts = sorted(zip(xs, zs))
    xs = [p[0] for p in pts]
    es = [p[1] - T for p in pts]
    w = weights(xs)
    strokes = []
    for _ in range(max_strokes):
        sur = regions(es, tol, +1)
        dfc = regions(es, tol, -1)
        if not sur or not dfc:
            break
        vol = lambda a, b, s: sum(max(0.0, s * es[i]) * w[i] for i in range(a, b + 1))  # noqa: E731
        s0, s1 = max(sur, key=lambda r: vol(r[0], r[1], +1))
        V = sum(max(0.0, es[i] - cut_dz) * w[i] for i in range(s0, s1 + 1))
        cs = (xs[s0] + xs[s1]) / 2
        d0, d1 = min(dfc, key=lambda r: (abs((xs[r[0]] + xs[r[1]]) / 2 - cs), -vol(r[0], r[1], -1)))
        cd = (xs[d0] + xs[d1]) / 2
        if cd < cs:   # −X 당기기: 남는 곳의 큰 x 끝 바깥에서 출발, 모자란 곳의 큰 x 쪽부터 채움
            x0 = min(x_max, xs[s1] + w[s1] / 2)
            order = range(d1, d0 - 1, -1)
        else:         # +X 밀기: 남는 곳의 작은 x 끝 바깥에서 출발
            x0 = max(x_min, xs[s0] - w[s0] / 2)
            order = range(d0, d1 + 1)
        left, x1 = V, None
        for i in order:   # 실어 온 양으로 모자란 점을 T 까지 채워 나감
            need = -es[i] * w[i]
            fill = min(need, left)
            es[i] += fill / w[i]
            left -= fill
            x1 = xs[i]
            if left <= 1e-9:
                break
        for i in range(s0, s1 + 1):
            es[i] = min(es[i], cut_dz)
        x1 = max(x_min, min(x_max, x1))
        if abs(x1 - x0) < min_len:
            x1 = x0 - min_len if cd < cs else x0 + min_len
        strokes.append({'x0': round(x0, 1), 'x1': round(x1, 1), 'dir': '-X' if cd < cs else '+X', 'vol': round(V, 1),
                        'from': (xs[s0], xs[s1]), 'to': (xs[d0], xs[d1]), 'left_over': round(left, 1)})
    return strokes, [round(e, 2) for e in es]


def side_balance(xs, es, x_mid):
    """가운데 x_mid 기준 큰 x 쪽(먼 쪽)과 작은 x 쪽(가까운 쪽)의 e·몫 길이 합 (mm²). 클수록 모래가 많다."""
    pts = sorted(zip(xs, es))
    xs_ = [q[0] for q in pts]
    w = weights(xs_)
    far = sum(e * wi for (x, e), wi in zip(pts, w) if x > x_mid)
    near = sum(e * wi for (x, e), wi in zip(pts, w) if x <= x_mid)
    return far, near


def build_sweeps(xs, zs, T, c):
    """높이 지도 → 실제로 할 쓸기 목록 (scraper_pick 과 live_view 가 같이 쓴다).

    c: scraper_pick 설정 (flat_plan_dz, flat_drag_mm, flat_finish_dz, flat_finish_n, flat_finish_up, flat_end_margin,
       flat_plan_max, flat_mid_x, flat_far_x, flat_end_x, floor_z, floor_margin, start_z).
    반환 (sweeps, info). sweeps: [{x0, x1, z(날 높이), cut(실제 깎이는 높이 = z − flat_drag_mm), label}].
    마무리 j 번째 쓸기(0부터)는 날 높이 T + flat_finish_dz + j·flat_finish_up (사용자 2026-12-13: 왕복의 돌아오는 두 번째 쓸기는 T + 3).
    """
    xn, xf = c["flat_end_x"], c["flat_far_x"]
    z_lo, z_hi = c["floor_z"] + c["floor_margin"], c["start_z"] - 1.0
    clamp = lambda z: min(max(round(z, 2), z_lo), z_hi)  # noqa: E731
    drag = c["flat_drag_mm"]
    st_, e_left = plan(xs, zs, T, x_min=xn, x_max=xf, max_strokes=int(c["flat_plan_max"]),
                       cut_dz=max(0.0, c["flat_plan_dz"] - drag))
    zt = clamp(T + c["flat_plan_dz"])
    mg = float(c["flat_end_margin"])
    for s_ in st_:   # 벽 쪽 끝으로 가는 계획 쓸기도 끝 x 를 벽 앞 mg 에서 멈춤 (출발 x 는 그대로)
        s_["x1"] = round(max(s_["x1"], xn + mg), 1) if s_["x1"] < s_["x0"] else round(min(s_["x1"], xf - mg), 1)
    st_ = [s_ for s_ in st_ if abs(s_["x0"] - s_["x1"]) >= 5.0]
    sw = [dict(x0=s_["x0"], x1=s_["x1"], z=zt, cut=round(zt - drag, 2),
               label=f"plan{k}_{s_['from'][0]:.0f}-{s_['from'][1]:.0f}to{s_['to'][0]:.0f}-{s_['to'][1]:.0f}_z{zt:g}")
          for k, s_ in enumerate(st_, 1)]
    far_v, near_v = side_balance(sorted(xs), e_left, c["flat_mid_x"])
    pull = far_v >= near_v   # 첫 번째는 많은 쪽에서 적은 쪽으로
    zfs = []
    for j in range(int(c["flat_finish_n"])):   # 출발은 벽 쪽 끝에 정확히, 도착은 반대쪽 벽 앞 mg 에서 멈춤
        pj = pull if j % 2 == 0 else not pull
        zf = clamp(T + c["flat_finish_dz"] + j * c.get("flat_finish_up", 0.0))
        zfs.append(zf)
        x0, x1 = (xf, xn + mg) if pj else (xn, xf - mg)
        sw.append(dict(x0=x0, x1=round(x1, 1), z=zf, cut=round(zf - drag, 2),
                       label=f"finish{j + 1}_{'pull' if pj else 'push'}_z{zf:g}"))
    info = dict(strokes=st_, e_after_plan=e_left, z_plan=zt, z_finish=zfs, balance_far_near=[round(far_v, 1), round(near_v, 1)],
                finish_first_dir="-X" if pull else "+X", end_margin=mg)
    return sw, info


PILE_H, PILE_SLOPE = 4.0, 0.4   # 날 앞 더미: 높이 4 mm, 비탈 약 22° (안식각 가정, 실측 아님)
WALL_X = (355, 659)   # 실제 벽 354.6·659.4 (surface_report.WALLS) 를 1 mm 칸으로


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


def simulate(g, sweeps, T, walls=WALL_X, upto=None):
    """쓸기 예상 (시뮬레이션 페이지와 같은 모델). g: grid() 결과 (바뀜).

    날이 지나가면 cut 위는 실어 가고, T(또는 cut 중 낮은 쪽) 아래는 실은 것으로 채움. 끝에서 남은 양은 날 앞에 비탈 더미로 쏟고 (PILE_H, PILE_SLOPE),
    벽 밖으로 나가는 양은 잃음. upto=(k, x): k 번째 쓸기(0부터)는 x 까지만 진행하고 멈춤 (실시간 표시).
    반환 잃은 양 (mm², 날 폭 1 mm 당).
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
                carry += g[i] - s["cut"]
                g[i] = s["cut"]
            elif g[i] < fill_to and carry > 0:
                f = min(fill_to - g[i], carry)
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
                g[i] += f
                carry -= f
                n += 1
            h += 0.5
        if part:
            break
    return lost
