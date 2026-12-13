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
