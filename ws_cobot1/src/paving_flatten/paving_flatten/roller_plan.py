"""롤러 지도로 계획하기 (v3, 2026-12-15 R2~). 로봇 없이 시험 가능.

roller_surface: 롤러 바퀴 바닥 궤적 → 윗면 추정. 바퀴(반지름 r)는 비탈·좁은 골에서 바로 아래가 아니라 앞뒤 높은 곳에 먼저 닿아
  궤적이 윗면보다 높다. 같은 원으로 되돌리면(형태학적 침식) 바퀴가 닿을 수 있는 면은 그대로, 바퀴가 못 들어가는 골만 원호로 남는다.
roller_to_xz: 롤러 줄 곡선 + 스크래퍼 끝점 → x 축 계획(plan_sweep.build_sweeps) 입력 (xs, zs).
  - 롤러 구간: 줄들의 같은 x 높이 평균 (1 mm).
  - 롤러 밖(양 끝): 스크래퍼 점. 두 공구의 높이 차이는 겹침점(롤러 구간 안에서 스크래퍼로도 잰 x)에서
    (스크래퍼 − 롤러 평균) 의 평균을 스크래퍼 점에서 빼서 롤러 기준으로 맞춘다. 겹침점 자체는 입력에서 뺀다.
    겹침점 주변이 비탈·빈 곳 경계면 그 점은 맞춤에 쓰지 않는다 (실측 155043: 390 옆 경계에서 맞춤이 끝점을 1.26 mm 틀음).
"""


def roller_surface(curve, r=32.0):
    """[(x, 바퀴 바닥 z)] (1 mm 간격) → [(x, 윗면 추정)]. h(x) = min_u z(x − u) + (r − √(r² − u²)), 곡선 안의 u 만."""
    import math
    k = int(r)
    drop = [r - math.sqrt(r * r - u * u) for u in range(-k, k + 1)]
    zs = [z for _, z in curve]
    n = len(zs)
    return [(x, min(zs[i - u] + drop[u + k] for u in range(-k, k + 1) if 0 <= i - u < n)) for i, (x, _) in enumerate(curve)]


def lane_mean(lanes):
    """{y: [(x, z)]} → [(x, 평균 z)] (모든 줄에 있는 x 만)."""
    ds = [dict(c) for c in lanes.values()]
    xs = sorted(set.intersection(*(set(d) for d in ds)))
    return [(x, sum(d[x] for d in ds) / len(ds)) for x in xs]


def flat_near(m, x, w, tol):
    """롤러 평균 곡선 m(dict) 이 x ± w 에서 높이 폭(최고 − 최저) ≤ tol 인가. 비탈·빈 곳 경계에서는 두 공구가 같은 곳을 못 잼."""
    v = [m[u] for u in range(int(x - w), int(x + w) + 1) if u in m]
    return bool(v) and max(v) - min(v) <= tol


def roller_to_xz(lanes, points, overlap=(390.0, 630.0), r=32.0, flat_w=10, flat_tol=0.5):
    """반환 (xs, zs, info). info = dict(offset=스크래퍼 − 롤러 평균 (mm), n_overlap=맞춤에 쓴 겹침점 수, n_roller, n_points).
    r=None 이면 궤적 그대로 (되돌리기 없음). 겹침점은 주변 ± flat_w mm 가 평평(높이 폭 ≤ flat_tol)할 때만 쓰고, 없으면 맞춤 0."""
    if r:
        lanes = {y: roller_surface(c, r) for y, c in lanes.items()}
    mean = lane_mean(lanes)
    m = dict(mean)
    lo, hi = mean[0][0], mean[-1][0]
    pts = dict(points)
    ds = [pts[x] - m[x] for x in overlap if x in pts and x in m and flat_near(m, x, flat_w, flat_tol)]
    off = sum(ds) / len(ds) if ds else 0.0
    ends = [(x, z - off) for x, z in sorted(pts.items()) if x < lo or x > hi]
    xz = sorted(mean + ends)
    return [x for x, _ in xz], [z for _, z in xz], dict(offset=round(off, 3), n_overlap=len(ds), n_roller=len(mean), n_points=len(ends))
