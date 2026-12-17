"""평탄화 3단계 "계획": 27점 높이 지도 → 쓸기 목록 (build_sweeps 가 입구, scraper_pick·live_view 가 부름).

계획 방법 (flat_planner):
  robust (기본, 2026-12-13): plan_robust. 12가지 가정 평균 점수(robust_score)가 낮은 계획을 무작위로 고치며 찾는다. 근거 E20.
         찾는 방법 flat_robust_search: anneal(기본, 2026-12-16, anneal.py) = 나빠진 변경도 가끔 받아들이는 담금질,
         rl = 강화학습으로 배운 정책이 쓸기를 하나씩 고름 (2026-12-16, rl_plan.py), local = 낮아질 때만 남기는 이전 지역 탐색.
         고른 방법이 안 되면 자동으로 다음 방법: rl → anneal → local.
  ot    : plan_ot. 토량곡선(1차원 최적 수송) + 한 번에 옮기는 양 상한 + 마무리 왕복.
  greedy: plan. 가장 큰 남는 곳 → 가장 가까운 모자란 곳, 되풀이 + 마무리 왕복.
시뮬레이션 모델(grid, simulate, load_cap)은 sweep_model.py.
"""

from paving_flatten.sweep_model import PILE_H, PILE_SLOPE, WALL_X, grid, load_cap, simulate  # noqa: F401  (옛 경로 plan_sweep.grid 등도 그대로)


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
ROBUST_CUTS = (0.0, 1.0, 2.0, 3.0, 4.5)   # 깎는 높이 후보 = 평균 Tw + 이 값. 높은 더미는 높은 날로 먼저 나눠 깎는다 (2026-12-16, 이전 0·1)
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


SEARCH_NEXT = {"rl": ("rl", "anneal", "local"), "anneal": ("anneal", "local"), "local": ("local",)}   # 안 되면 다음 방법


def check_search(c):
    """로봇을 움직이기 전 확인: 고른 탐색 방법을 이 컴퓨터·설정에서 쓸 수 있는지. 반환 (실제로 쓸 방법, 못 쓰는 이유)."""
    why = []
    for how in SEARCH_NEXT[c.get("flat_robust_search", "anneal")]:
        try:
            if how != "local":
                from paving_flatten import anneal
                anneal.load_lib()
            if how == "rl":
                from paving_flatten import rl_plan
                rl_plan.load_policy(c)
            break
        except Exception as e:
            why.append(f"{how}: {type(e).__name__}: {e}")
    return how, "; ".join(why)


def _c_search(how, g0, Tw, c, start, sweep, max_n):
    """담금질(anneal.py)·강화학습(rl_plan.py) 계획. 반환 (쓸기 목록, J, 본 계획 수). J 는 robust_score 로 다시 계산해 C 와 다르면 예외."""
    from paving_flatten import anneal
    hs = [sweep(0, 0, Tw + k) for k in ROBUST_CUTS]
    num = {round(h["z"], 6): i for i, h in enumerate(hs)}
    cuts = [[h["z"] - d for d, _, _ in ROBUST_ENS] for h in hs]
    caps = [[load_cap(h["z"] - d, dict(c, flat_repose_tan=tan)) for d, _, tan in ROBUST_ENS] for h in hs]
    conf = dict(wall0=WALL_X[0], ev0=ROBUST_EVAL[0] - WALL_X[0], ev1=ROBUST_EVAL[1] - WALL_X[0], max_n=max_n,
                xn=int(round(c["flat_end_x"])), xf=int(round(c["flat_far_x"])), T=Tw, wall_top=c.get("flat_wall_top_z", 1e9),
                pile_h=PILE_H, pile_slope=PILE_SLOPE, lost_w=c.get("flat_robust_lost", 0.02), time_w=0.0005)
    effs, seed, max_s = [e for _, e, _ in ROBUST_ENS], int(c.get("flat_robust_seed", 0)), float(c.get("flat_anneal_max_s", 60.0))
    if how == "rl":
        from paving_flatten import rl_plan
        p, j, done = rl_plan.search(g0, conf, cuts, caps, effs, c, int(c.get("flat_rl_plans", 2560)), seed, max_s)
    else:
        p, j, done = anneal.search(g0, conf, cuts, caps, effs,
                                   [(int(round(s["x0"])), int(round(s["x1"])), num[round(s["z"], 6)]) for s in start],
                                   int(c.get("flat_anneal_iters", 1200000)), seed, max_s)
    sw = [dict(hs[h], x0=float(a), x1=float(b)) for a, b, h in p]
    J = robust_score(g0, sw, Tw, c)
    if abs(J - j) > 1e-3:
        raise RuntimeError(f"C 와 Python 의 J 가 다름: {j:.4f} / {J:.4f}")
    return sw, J, done


def plan_robust(xs, zs, c):
    """출발 계획에서 쓸기 하나를 무작위로 고치며 robust_score 가 낮은 계획을 찾는다.

    flat_robust_search anneal: "하나씩" 에서 출발해 담금질 (끝점 5 mm 간격). rl: 배운 정책으로 계획을 여러 개 뽑아 가장 좋은 것.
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
        from paving_flatten.surface_report import trap_mean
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
            cur, cj, iters = _c_search(how, g0, Tw, c, seeds["하나씩"], sweep, max_n)
            start, n_ok = "정책" if how == "rl" else "하나씩", None
            break
        except Exception as e:   # gcc 없음·배운 조건과 다름 등: 평탄화를 멈추지 않고 다음 방법으로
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
            elif op < 0.8 and len(sw) > 1:   # 마지막 하나는 남김 (빈 계획이면 drag_probe 인자를 못 만듦)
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
    for k, s in enumerate(cur, 1):
        s["label"] = f"r{k}_{s['x0']:.0f}to{s['x1']:.0f}_z{s['z']:g}"
    info = dict(strokes=[], e_after_plan=[], z_plan=None, z_finish=[], balance_far_near=[0.0, 0.0], finish_first_dir="",
                end_margin=float(c["flat_end_margin"]), planner="robust", load_cap=round(load_cap(Tw, c), 1),
                T_plan=round(Tw, 3), robust=dict(search=how, search_error="; ".join(err), start=start, seed_J={k: round(v, 3) for k, v in sj.items()},
                                                 J=round(cj, 3), accepted=n_ok, iters=iters))
    return cur, info
