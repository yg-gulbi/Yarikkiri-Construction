"""정밀 평탄화 계산 (로봇 없이 시험 가능): 높이 지도 → 쓸기 계획 → 예상.

출처: feat/part1-flatten-v2-scraper-integration (파트1, 2026-12-14) 의 paving_flatten 패키지
  sweep_model.py (grid, simulate, load_cap) · plan_sweep.py (build_sweeps, plan_robust 등)
  surface_report.trap_mean · surface_probe.find_contact_back · flatten_steps (요약·예상)
계획 탐색(plan_robust)은 12-17 에 -integration-final (cea3825) 의 담금질로 바꿈 (anneal.py, anneal.c. 강화학습 rl 은 안 옮김).
계산 내용은 바꾸지 않았다. 바꾼 것은 import 경로와, 결과를 파일(summary.json) 대신 점 목록으로 주고받는 입구(summarize, make_plan)뿐이다.

좌표: z 는 어떤 기준이든 같은 기준이면 된다 (scraper_node 는 TCP GripperDA_v1 기준 로봇 z 로 넣는다).
  계획은 잰 높이의 평균(T)과 차이로 깎는 높이를 정하므로, 절대값이 쓰이는 곳은 바닥 하한(floor_z + floor_margin),
  쓸기 상한(start_z − 1), 날 앞 더미 상한(flat_wall_top_z) 세 곳뿐이다.
x: 인도 벽 x 355~659 (WALL_X) 는 위·아래 인도 모두 같다고 본다 (scraper_node 끝 x 354.06 이 두 인도 같음).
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
    return max(1.0, H * H / (2.0 * c.get("flat_repose_tan", 0.7)))   # 0 이면 simulate 가 상한 없음으로 봄 → 1 이상 (12-16 최종안)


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
    반환 잃은 양 (mm², 날 폭 1 mm 당). wall_top 을 주면 쓸기 끝에 벽 윗면보다 높게 쏟은 양도 더한다 (옆 벽을 넘을 수 있는 양, 지도에서 빼지는 않음).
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


def trap_mean(xs, zs):
    pts = sorted(zip(xs, zs))
    area = sum((x2 - x1) * (z1 + z2) / 2 for (x1, z1), (x2, z2) in zip(pts, pts[1:]))
    return area / (pts[-1][0] - pts[0][0])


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
    """욕심쟁이 계획 (flat_planner greedy, 2026-12-13 첫 계획 방법).

    1. e = z − T. e > tol 인 연속 구간 = 남는 곳, e < −tol = 모자란 곳.
    2. 남는 양(Σ e·점 몫 길이)이 가장 큰 남는 곳을 고른다.
    3. 가운데끼리 가장 가까운 모자란 곳으로 보낸다 (같으면 더 많이 모자란 곳).
    4. 쓸기 = 남는 곳의 반대쪽 끝(점 몫 길이 절반 바깥)에 꽂아, 모자란 곳 안으로 들어가 실어 온 양만큼 메워질 때까지 간 x 에서 든다.
    5. 남는 곳은 깎였고 모자란 곳은 채워졌다고 보고 e 를 고친 뒤 되풀이 (최대 max_strokes). 남는 곳이 남았는데 모자란 곳이 없으면 멈춘다.
    cut_dz: 쓸기 높이가 T + cut_dz 라서 남는 곳이 그만큼 덜 깎인다고 보고 e 를 남긴다 (실어 가는 양도 그만큼 적음)."""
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
    """높이 지도 → 실제로 할 쓸기 목록 = 계획쓸기 + 기본쓸기(마무리 왕복). scraper_pick·live_view 가 같이 쓴다.

    c: 설정 (params.PARAMS). 반환 (sweeps, info). sweeps: [{x0, x1, z(날 높이), cut(깎이는 높이 = z − flat_drag_mm), cap, label}].
    계획쓸기: flat_planner robust(plan_robust) / ot(plan_ot) / greedy(plan). label 이 finish 로 시작하면 기본쓸기.
    기본쓸기: finish_sweeps. robust 는 탐색이 마지막 쓸기까지 정해서 기본쓸기를 붙이지 않는다 (E20 검증 조건 그대로).
    """
    if c.get("flat_planner", "ot") == "robust":   # 강건 지역 탐색 (사용자 2026-12-13: "가장 좋았던 알고리즘으로", E20)
        return plan_robust(xs, zs, c)
    xn, xf = c["flat_end_x"], c["flat_far_x"]
    drag = c["flat_drag_mm"]
    zt = _clamp(T + c["flat_plan_dz"], c)
    mg = float(c["flat_end_margin"])
    cap = load_cap(zt - drag, c)
    if c.get("flat_planner", "ot") == "ot":   # 토량곡선(1차원 최적 수송) + 한 번에 옮기는 양 상한 (사용자 2026-12-13)
        sw, st_, e_left = plan_ot(xs, zs, T, c, zt, cap)
    else:                                     # 이전 욕심쟁이 계획 (flat_planner:=greedy)
        st_, e_left = plan(xs, zs, T, x_min=xn, x_max=xf, max_strokes=int(c["flat_plan_max"]),
                           cut_dz=max(0.0, c["flat_plan_dz"] - drag))
        for s_ in st_:   # 벽 쪽 끝으로 가는 계획 쓸기도 끝 x 를 벽 앞 mg 에서 멈춤 (출발 x 는 그대로)
            s_["x1"] = round(max(s_["x1"], xn + mg), 1) if s_["x1"] < s_["x0"] else round(min(s_["x1"], xf - mg), 1)
        st_ = [s_ for s_ in st_ if abs(s_["x0"] - s_["x1"]) >= 5.0]
        sw = [dict(x0=s_["x0"], x1=s_["x1"], z=zt, cut=round(zt - drag, 2), cap=cap,
                   label=f"plan{k}_{s_['from'][0]:.0f}-{s_['from'][1]:.0f}to{s_['to'][0]:.0f}-{s_['to'][1]:.0f}_z{zt:g}")
              for k, s_ in enumerate(st_, 1)]
    fin, zfs, pull, far_v, near_v = finish_sweeps(xs, e_left, T, c)
    info = dict(strokes=st_, e_after_plan=e_left, z_plan=zt, z_finish=zfs, balance_far_near=[round(far_v, 1), round(near_v, 1)],
                finish_first_dir="-X" if pull else "+X", end_margin=mg, planner=c.get("flat_planner", "ot"), load_cap=round(cap, 1))
    return sw + fin, info


def _clamp(z, c):
    """날 높이를 바닥 + floor_margin ~ start_z − 1 안으로."""
    return min(max(round(z, 2), c["floor_z"] + c["floor_margin"]), c["start_z"] - 1.0)


def finish_sweeps(xs, e_left, T, c):
    """기본쓸기 = 마무리 왕복 flat_finish_n 번. 첫 번째는 계획 뒤 많이 남은 쪽 → 적은 쪽, 그다음은 번갈아 반대.

    j 번째(0부터) 날 높이 T + flat_finish_dz + j·flat_finish_up (사용자 2026-12-13: 돌아오는 두 번째 쓸기는 T + 3).
    출발은 벽 쪽 끝에 정확히, 도착은 반대쪽 벽 앞 flat_end_margin 에서 멈춤. 반환 (쓸기 목록, 날 높이들, 첫 방향 −X 여부, 먼 쪽 양, 가까운 쪽 양).
    """
    xn, xf, mg, drag = c["flat_end_x"], c["flat_far_x"], float(c["flat_end_margin"]), c["flat_drag_mm"]
    far_v, near_v = side_balance(sorted(xs), e_left, c["flat_mid_x"])
    pull = far_v >= near_v
    sw, zfs = [], []
    for j in range(int(c["flat_finish_n"])):
        pj = pull if j % 2 == 0 else not pull
        zf = _clamp(T + c["flat_finish_dz"] + j * c.get("flat_finish_up", 0.0), c)
        zfs.append(zf)
        x0, x1 = (xf, xn + mg) if pj else (xn, xf - mg)
        sw.append(dict(x0=x0, x1=round(x1, 1), z=zf, cut=round(zf - drag, 2), cap=load_cap(zf - drag, c),
                       label=f"finish{j + 1}_{'pull' if pj else 'push'}_z{zf:g}"))
    return sw, zfs, pull, far_v, near_v


def plan_ot(xs, zs, T, c, zt, cap, eps=2.0, min_load=15.0):
    """토량곡선(mass-haul) 계획 = 1차원 최적 수송. 사용자 2026-12-13.

    F(x) = 가까운 쪽 끝 flat_end_x 부터 x 까지 ∫(z − T) dx (mm²). x 를 지나 옮겨야 하는 양이 |F|, 방향이 부호 (+ 면 +X).
    1차원에서 F 를 따라 옮기는 것이 총 이동(양 × 거리) 최소 (토목 Bruckner 토량곡선, Kantorovich 흙 이동 문제).
    한 번 쓸기 = F 부호가 같은 구간 하나: F 가 0 을 지나는 곳(남는 곳 시작)에 꽂아 F 가 다시 0 이 되는 곳까지.
    날 앞에 실은 양이 cap 을 넘으면 그 자리에서 든다 (더미는 거기 남고 다음 쓸기가 이어 옮김).
    매번 simulate 로 지도를 고쳐 다시 F 를 계산, 옮길 양(구간의 |F| 최대)이 가장 큰 구간부터. 옮길 양 < min_load 이거나 아무것도 못 옮기면 끝. 최대 flat_plan_max 번.
    반환 (sweeps, strokes(출력용), 계획 뒤 잰 점들의 e).
    """
    xn, xf = c["flat_end_x"], c["flat_far_x"]
    mg = float(c["flat_end_margin"])
    drag = c["flat_drag_mm"]
    g = grid(xs, zs)
    lo, hi = int(round(xn)) - WALL_X[0], int(round(xf)) - WALL_X[0]
    sw, st_ = [], []
    for k in range(int(c["flat_plan_max"])):
        if max(abs(g[i] - T) for i in range(lo, hi + 1)) <= 0.5:
            break
        e = [g[i] - T for i in range(lo, hi + 1)]   # 기준은 깎는 높이 T (범위 평균으로 하면 평평해진 뒤에도 F 가 비스듬히 쌓여 빈 쓸기를 왕복함)
        F, acc = [], 0.0
        for v in e:
            acc += v
            F.append(acc)
        segs, i0, cur = [], None, 0   # F 부호가 같은 구간 (a, b, 부호, 옮길 양 max|F|)
        for i, v in enumerate(F + [0.0]):
            sg = 0 if abs(v) <= eps else (1 if v > 0 else -1)
            if i0 is not None and (i == len(F) or sg != cur):
                segs.append((i0, i - 1, cur, max(abs(u) for u in F[i0:i])))
                i0 = None
            if i0 is None and i < len(F) and sg != 0:
                i0, cur = i, sg
        if not segs:
            break
        a, b, sg, peak = max(segs, key=lambda t: t[3])
        if peak < min_load:
            break
        xa, xb = xn + a, xn + b + 1
        x0, x1 = (xa, min(xb, xf - mg)) if sg > 0 else (xb, max(xa, xn + mg))
        if abs(x1 - x0) < 5.0:
            break
        s_ = dict(x0=float(x0), x1=float(x1), z=zt, cut=round(zt - drag, 2), cap=cap, lift_at_cap=True)
        g_prev = list(g)
        simulate(g, [s_], T)
        if sum(abs(p - q) for p, q in zip(g, g_prev)) < 1.0:   # 아무것도 못 옮김 → 그만
            break
        s_.pop("lift_at_cap")
        s_["label"] = f"ot{k + 1}_{s_['x0']:.0f}to{s_['x1']:.0f}_z{zt:g}"
        sw.append(s_)
        st_.append(dict(x0=s_["x0"], x1=s_["x1"], dir="+X" if sg > 0 else "-X", vol=round(min(peak, cap), 1),
                        **{"from": (xa, xb), "to": (s_["x0"], s_["x1"])}, left_over=round(max(0.0, peak - cap), 1)))
    e_left = [round(g[int(round(x)) - WALL_X[0]] - T, 2) for x in sorted(xs)]
    return sw, st_, e_left




# 강건 지역 탐색 (docs/parts/flatten/evidence/E20_계획_방법_비교.md, logs/flatten/20261213_method_cmp/robust.py local_r 와 같은 탐색)
# 실제 δ(날이 더 들어가는 깊이)·η(구멍 채움 비율)를 모르므로 계획 하나를 12가지 가정에서 시뮬레이션한 평균 점수로 고른다.
# (δ 날이 더 파고드는 깊이 mm, η 구멍 채움, 더미 각도 tan → 한 번 상한). 2026-12-14 쓸기 전후 실측 4쌍에 맞춘 값(δ 1, η 1, tan 0.2)과 그 둘레 (2026-12-16)
ROBUST_ENS = [(d, e, t) for d in (0.5, 1.0, 1.5) for e in (1.0, 0.5) for t in (0.2, 0.35)]
ROBUST_CUTS = (0.0, 1.0, 2.0, 3.0, 4.5)   # 깎는 높이 후보 = 평균 Tw + 이 값. 높은 더미는 높은 날로 먼저 나눠 깎는다 (flat 브랜치 2ce046e 와 같음).
#   12-17 (run 106 부터, 커밋 0460f61 20:28) (0, 1) 로 줄였다가 12-17 밤 되돌림 (docs/parts/flatten/정밀모드_flat맞춤_2026-12-17.md):
#   12-17 run 85~105 계획에서 +4.5 는 쓸기 65번 중 5번뿐이었고, (0, 1) 로 돈 run 106~110 도 평탄화 후 σ 0.72~1.86 으로 나아지지 않음.
#   "5 mm 높다"는 느낌은 바닥 5.79 가 실제(1.50 추정)보다 약 4.3 mm 높아 재기 시작·진입 높이가 그만큼 떠 있던 것일 가능성이 큼 (추정).
#   같은 후보를 쓰는 flat 브랜치는 12-17 21:35 σ 3.12 → 0.65
ROBUST_EVAL = (365, 650)   # σ 를 보는 x 범위 (1 mm 칸)


def robust_score(g0, sw, T, c, ens=ROBUST_ENS):
    """J = 가정마다 (σ칸 + flat_robust_lost·잃음 + 0.0005·시간) 의 평균. 시간 = 날 이동 /10 mm/s + 쓸기마다 20 s (추정)."""
    lo, hi = ROBUST_EVAL[0] - WALL_X[0], ROBUST_EVAL[1] - WALL_X[0]
    t = sum(abs(s["x1"] - s["x0"]) for s in sw) / 10.0 + 20.0 * len(sw)
    tot = 0.0
    for d, e, tan in ens:
        ct = dict(c, flat_repose_tan=tan)
        g = list(g0)
        real = [dict(s, cut=s["z"] - d, cap=load_cap(s["z"] - d, ct)) for s in sw]
        lost = simulate(g, real, T, fill_eff=e, wall_top=c.get("flat_wall_top_z"))   # 벽보다 높게 쏟은 양도 벌점
        v = g[lo:hi + 1]
        m = sum(v) / len(v)
        tot += (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5 + c.get("flat_robust_lost", 0.02) * lost + 0.0005 * t
    return tot / len(ens)


def one_by_one(g0, Tw, c, pos, sweep, max_n):
    """출발 계획: 가능한 쓸기(10 mm 격자 × ROBUST_CUTS)를 모두 해 보고 (σ + 벌점) 을 가장 많이 줄이는 것을 하나씩 붙인다.
    가운데 가정 (δ 1, η 1, tan 0.2) 하나로만 본다. 높은 더미를 가장자리부터 조금씩 덜어 내는 순서가 나온다 (2026-12-16)."""
    lo, hi = ROBUST_EVAL[0] - WALL_X[0], ROBUST_EVAL[1] - WALL_X[0]
    ct = dict(c, flat_repose_tan=0.2)
    pen, top = c.get("flat_robust_lost", 0.02), c.get("flat_wall_top_z")

    def sd(g):
        v = g[lo:hi + 1]
        m = sum(v) / len(v)
        return (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5

    cand = [sweep(a, b, Tw + k) for a in pos for b in pos if abs(a - b) >= 20 for k in ROBUST_CUTS]
    out, g, now = [], list(g0), sd(g0)
    while len(out) < max_n:
        best = None
        for s in cand:
            h = list(g)
            lost = simulate(h, [dict(s, cut=s["z"] - 1.0, cap=load_cap(s["z"] - 1.0, ct))], Tw, wall_top=top)
            j = sd(h) + pen * lost + 0.0005 * (abs(s["x1"] - s["x0"]) / 10.0 + 20.0)
            if best is None or j < best[0]:
                best = (j, s, h)
        if best[0] >= now - 1e-6:
            break
        out.append(dict(best[1]))
        g, now = best[2], sd(best[2])
    return out or [dict(cand[0])]


SEARCH_NEXT = {"anneal": ("anneal", "local"), "local": ("local",)}   # 안 되면 다음 방법


def _c_search(g0, Tw, c, start, sweep, max_n):
    """담금질(anneal.py) 계획. 반환 (쓸기 목록, J, 본 계획 수). J 는 robust_score 로 다시 계산해 C 와 다르면 예외."""
    from paving_scraper import anneal
    hs = [sweep(0, 0, Tw + k) for k in ROBUST_CUTS]
    num = {round(h["z"], 6): i for i, h in enumerate(hs)}
    cuts = [[h["z"] - d for d, _, _ in ROBUST_ENS] for h in hs]
    caps = [[load_cap(h["z"] - d, dict(c, flat_repose_tan=tan)) for d, _, tan in ROBUST_ENS] for h in hs]
    conf = dict(wall0=WALL_X[0], ev0=ROBUST_EVAL[0] - WALL_X[0], ev1=ROBUST_EVAL[1] - WALL_X[0], max_n=max_n,
                xn=int(round(c["flat_end_x"])), xf=int(round(c["flat_far_x"])), T=Tw, wall_top=c.get("flat_wall_top_z", 1e9),
                pile_h=PILE_H, pile_slope=PILE_SLOPE, lost_w=c.get("flat_robust_lost", 0.02), time_w=0.0005)
    effs, seed, max_s = [e for _, e, _ in ROBUST_ENS], int(c.get("flat_robust_seed", 0)), float(c.get("flat_anneal_max_s", 60.0))
    p, j, done = anneal.search(g0, conf, cuts, caps, effs,
                               [(int(round(s["x0"])), int(round(s["x1"])), num[round(s["z"], 6)]) for s in start],
                               int(c.get("flat_anneal_iters", 1200000)), seed, max_s, c.get("flat_poll"))
    sw = [dict(hs[h], x0=float(a), x1=float(b)) for a, b, h in p]
    J = robust_score(g0, sw, Tw, c)
    if abs(J - j) > 1e-3:
        raise RuntimeError(f"C 와 Python 의 J 가 다름: {j:.4f} / {J:.4f}")
    return sw, J, done


def plan_robust(xs, zs, c):
    """출발 계획에서 쓸기 하나를 무작위로 고치며 robust_score 가 낮은 계획을 찾는다.

    flat_robust_search anneal: "하나씩" 에서 출발해 담금질 (끝점 5 mm 간격).
    안 되면 다음 방법(SEARCH_NEXT)으로 넘어가고 info 의 search_error 에 이유를 남김.
    local: 출발 계획(greedy, ot_점T, ot_벽T, 하나씩) 중 가장 좋은 것에서, 낮아질 때만 남긴다.

    바꾸기: 끝점 ±5/10/20 mm (50%), 깎는 높이 Tw + ROBUST_CUTS (15%), 하나 빼기 (15%), 10 mm 격자의 새 쓸기 넣기 (20%, 최대 flat_robust_max 개).
    Tw = 잰 점을 이은 1 mm 지도의 벽~벽 평균. 날 높이 z = 깎는 높이 + flat_drag_mm. 마무리 왕복은 따로 붙이지 않는다 (탐색이 정함).
    """
    import random
    xn, xf = c["flat_end_x"], c["flat_far_x"]
    z_lo, z_hi = c["floor_z"] + c["floor_margin"], c["start_z"] - 1.0
    drag = c["flat_drag_mm"]
    g0 = grid(xs, zs)
    Tw = sum(g0) / len(g0)
    pos = [float(xn)] + [float(x) for x in range(360, 659, 10) if xn < x < xf] + [float(xf)]   # 양 끝(flat_end_x~flat_far_x) 밖으로 나가지 않게
    max_n = int(c.get("flat_robust_max", 10))

    def sweep(x0, x1, cut):
        z = min(max(round(cut + drag, 3), z_lo), z_hi)
        return dict(x0=float(x0), x1=float(x1), z=z, cut=round(z - drag, 3), cap=load_cap(z - drag, c))

    seeds = {}
    for name, planner, T in (("greedy", "greedy", None), ("ot_점T", "ot", None), ("ot_벽T", "ot", Tw)):
        T_ = trap_mean(xs, zs) if T is None else T
        sw_, _ = build_sweeps(xs, zs, T_, dict(c, flat_planner=planner))
        seeds[name] = [dict(x0=s["x0"], x1=s["x1"], z=s["z"], cut=s["cut"], cap=s["cap"]) for s in sw_]
    seeds["하나씩"] = one_by_one(g0, Tw, c, [x for x in pos if x % 10 == 0 or x in (xn, xf)], sweep, max_n)
    sj = {k: robust_score(g0, v, Tw, c) for k, v in seeds.items()}
    start, err, iters = min(sj, key=sj.get), [], int(c.get("flat_robust_iters", 1500))
    for how in SEARCH_NEXT[c.get("flat_robust_search", "anneal")]:
        if how == "local":   # 아래에서
            break
        try:
            cur, cj, iters = _c_search(g0, Tw, c, seeds["하나씩"], sweep, max_n)
            start, n_ok = "하나씩", None
            break
        except Exception as e:   # gcc 없음 등: 평탄화를 멈추지 않고 다음 방법으로
            err.append(f"{how}: {type(e).__name__}: {e}")

    def search(cur, cj, rnd, n):
        n_ok = 0
        for _ in range(n):
            sw = [dict(s) for s in cur]
            op = rnd.random()
            if op < 0.5 and sw:
                s = rnd.choice(sw)
                key = rnd.choice(("x0", "x1"))
                s[key] = float(min(max(s[key] + rnd.choice((-20, -10, -5, 5, 10, 20)), xn), xf))
                if abs(s["x1"] - s["x0"]) < 20:
                    continue
            elif op < 0.65 and sw:
                s = rnd.choice(sw)
                s.update(sweep(s["x0"], s["x1"], Tw + rnd.choice(ROBUST_CUTS)))
            elif op < 0.8 and len(sw) > 1:   # 마지막 하나는 남김
                sw.pop(rnd.randrange(len(sw)))
            elif len(sw) < max_n:
                a, b = rnd.sample(pos, 2)
                if abs(a - b) < 20:
                    continue
                sw.insert(rnd.randrange(len(sw) + 1), sweep(a, b, Tw + rnd.choice(ROBUST_CUTS)))
            else:
                continue
            j = robust_score(g0, sw, Tw, c)
            if j < cj:
                cur, cj = sw, j
                n_ok += 1
        return cj, cur, rnd, n_ok

    # 탐색 하나는 나쁜 계획에 갇힐 때가 있다 (같은 지도에서 σ 0.4 ~ 2.1) → 4번 따로 출발해 가장 좋은 것만 이어서 탐색 (2026-12-16)
    if how == "local":
        runs = [search(seeds[start], sj[start], random.Random(int(c.get("flat_robust_seed", 0)) * 100 + q), iters // 4) for q in range(4)]
        cj, cur, rnd, n1 = min(runs, key=lambda v: v[0])
        cj, cur, _, n_ok = search(cur, cj, rnd, iters * 2 // 3)
        n_ok += n1
    # 쓸지 않는 것이 더 나으면 쓸기 0번 (12-17 사용자 "애초에 평평하면 긁기 작업을 안하는거같은데 그거 코드 없어졌냐?").
    #   local 은 출발 계획(greedy·ot)이 비어 있으면 0번이 나왔지만 (12-16 11:39 실기 "쓸기 0번"), 담금질은 "하나씩" 에서 출발하고
    #   하나씩은 빈 목록이면 후보 하나를 넣고, 담금질은 마지막 하나를 못 빼서 평평해도 늘 한 번 이상 쓸었음 → 빈 계획과 비교
    j0 = robust_score(g0, [], Tw, c)
    if j0 <= cj:
        cur, cj, start = [], j0, "쓸기 없음"
    for k, s in enumerate(cur, 1):
        s["label"] = f"r{k}_{s['x0']:.0f}to{s['x1']:.0f}_z{s['z']:g}"
    info = dict(strokes=[], e_after_plan=[], z_plan=None, z_finish=[], balance_far_near=[0.0, 0.0], finish_first_dir="",
                end_margin=float(c["flat_end_margin"]), planner="robust", load_cap=round(load_cap(Tw, c), 1),
                T_plan=round(Tw, 3), robust=dict(search=how, search_error="; ".join(err), start=start, seed_J={k: round(v, 3) for k, v in sj.items()},
                                                 J=round(cj, 3), accepted=n_ok, iters=iters))
    return cur, info


# ===== scraper_node 정밀 모드 입구 (flatten_steps.py 를 파일 대신 점 목록으로) =====

def probe_xs(c):
    """재는 x: flat_xs + 양 끝(flat_far_x, flat_end_x), 먼 쪽부터 (scraper_pick.probe_xs 와 같음)."""
    return sorted({round(float(v), 1) for v in c["flat_xs"]} | {float(c["flat_far_x"]), float(c["flat_end_x"])}, reverse=True)


def point_z(pt, floor_z):
    """잰 점 하나 → 계획에 쓸 z. 닿음 = z_contact, 하한까지 안 닿음(floor) = 빈 곳 floor_z + 1, 그 밖 = None (측정 실패, 뺌).
    (surface_report.analyze·flatten_steps.summarize_surface 와 같은 규칙)"""
    if pt.get("z_contact") is not None:
        return float(pt["z_contact"])
    return floor_z + 1.0 if pt.get("stop_reason") == "floor" else None


def summarize(points, floor_z):
    """잰 점 목록 [{x, z_contact, stop_reason}] → {n, z(점별), mean, sd, min, max}. n 이 0 이면 {n: 0, z}."""
    zz = [point_z(q, floor_z) for q in points]
    ok = [v for v in zz if v is not None]
    if not ok:
        return {"n": 0, "z": zz}
    m = sum(ok) / len(ok)
    return {"n": len(ok), "z": zz, "mean": m, "min": min(ok), "max": max(ok),
            "sd": (sum((v - m) ** 2 for v in ok) / len(ok)) ** 0.5}


def _sd(v):
    m = sum(v) / len(v)
    return (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5


def predict_ens(xs, zs, sweeps, T, c):
    """12가지 가정(δ × η)마다 잰 점 위치의 예상 σ → 평균·가장 나쁜 값·잃음 평균 (flatten_steps.predict_ens 와 같음)."""
    sds, lost = [], []
    for dl, e, tan in ROBUST_ENS:
        ct = dict(c, flat_repose_tan=tan)
        g = grid(xs, zs)
        lost.append(simulate(g, [dict(s, cut=s["z"] - dl, cap=load_cap(s["z"] - dl, ct)) for s in sweeps], T, fill_eff=e))
        sds.append(_sd([max(c["floor_z"] + 1.0, g[int(round(x)) - WALL_X[0]]) for x in xs]))
    return dict(sd_mean=round(sum(sds) / len(sds), 2), sd_worst=round(max(sds), 2), lost_mean=round(sum(lost) / len(lost), 1))


def make_plan(points, c):
    """잰 점 목록 → 계획 dict(T, T_plan, sweeps, info, predict). 쓸 수 있는 점이 3개 미만이면 None.

    sweeps: [{x0, x1, z(날 높이), cut, cap, label}] — x0 에 꽂아 x1 까지 끌고 든다 (x1 < x0 면 −X 당김).
    c: 설정 (scraper_node 의 정밀 모드 설정을 이 모듈 이름으로 바꾼 것, flat_config 참고)."""
    rows = sorted(((float(q["x"]), point_z(q, c["floor_z"])) for q in points if point_z(q, c["floor_z"]) is not None),
                  key=lambda r: -r[0])
    if len(rows) < 3:
        return None
    xs, zs = [r[0] for r in rows], [r[1] for r in rows]
    T = trap_mean(xs, zs)
    sweeps, info = build_sweeps(xs, zs, T, c)
    T_plan = info.get("T_plan") or T
    g = grid(xs, zs)
    lost = simulate(g, [dict(s) for s in sweeps], T_plan)
    pz = [round(max(c["floor_z"] + 1.0, g[int(round(x)) - WALL_X[0]]), 2) for x in xs]
    return dict(T=T, T_plan=T_plan, sweeps=sweeps, info=info,
                predict=dict(z=pz, sd=round(_sd(pz), 2), lost=round(lost, 1), ens=predict_ens(xs, zs, sweeps, T_plan, c)))


# 정밀 모드 계획 설정 (feat/part1-flatten-v2-scraper-integration params.py 의 V5 실기 값, 2026-12-14).
# z 값(floor_z·start_z·flat_wall_top_z)은 넣지 않는다: scraper_node 가 인도마다 로봇 z 로 채운다 (flat_config).
PLAN_DEFAULTS = {
    "flat_xs": [640.0 - 10.0 * i for i in range(28)],   # 640 → 370, 10 mm 간격 28점 (+ 양 끝 = 30점)
    "flat_far_x": 656.0, "flat_end_x": 359.0,   # 12-18 사용자 요청: 654/361 에서 양쪽 2 mm 더 → 656/359. 사용자 실물 확인 "벽에 안 닿음"
                                                # (params 주석의 날 반두께 4.5~4.8 로 계산하면 벽 659.4/354.6 을 넘는 값이라, 닿으면 652/362 로 되돌린다)
                                                # 12-16 에는 "벽에 너무 붙음"으로 652/362 (틈 약 2.6~2.9) 로 되돌렸었다. 벽에 닿으면 652/362 로 되돌린다
    "flat_mid_x": 507.0,
    "flat_planner": "robust", "flat_robust_search": "anneal",   # 담금질 (12-17, 파트1 final cea3825). gcc 가 없는 등 못 쓰면 local 로
    "flat_anneal_iters": 1200000, "flat_anneal_max_s": 60.0,
    "flat_robust_iters": 3000, "flat_robust_seed": 0, "flat_robust_max": 20, "flat_robust_lost": 0.02,
    "flat_plan_max": 6, "flat_plan_dz": 0.0, "flat_finish_dz": 0.0, "flat_finish_up": 0.0, "flat_finish_n": 2,
    "flat_drag_mm": 0.0, "flat_end_margin": 10.0,
    "flat_wall_margin": 1.0, "flat_repose_tan": 0.2, "flat_max_load": 0.0,
    "floor_margin": 2.0,
}


def flat_config(floor_z, start_dz=15.0, wall_dz=15.0, **over):
    """인도 바닥(스터드 윗면) 로봇 z 하나로 계획 설정을 만든다.
    start_z = floor_z + 15 (쓸기 날 높이 상한 + 1, 원본 21.2 = 6.2 + 15), 벽 윗면 = floor_z + 15 (원본 21.2. 12-16 최종안: 실측 벽이 15 라 25 로는 넘침을 못 막음)."""
    c = dict(PLAN_DEFAULTS, floor_z=float(floor_z), start_z=float(floor_z) + start_dz, flat_wall_top_z=float(floor_z) + wall_dz)
    c.update(over)
    return c
