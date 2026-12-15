"""롤러 측정 계산 — 로봇 없이 시험 가능 (2026-12-13, 롤러 V6 Ø64 시험 ROLL-1·2용).

- guard: 힘제어 중 샘플마다 멈출 이유 (힘 한계, 너무 내려감, 들림)
- bin_profile: 굴린 기록 (x, z) → 1 mm 칸 중앙값 곡선
- stats: 힘·높이 흔들림 요약
"""
import statistics as st


def guard(z, mag, z_contact, lim):
    """멈출 이유 문자열 또는 None.
    lim: fmax (힘 크기 N), sink (닿은 z 아래로 허용 mm), lift (닿은 z 위로 허용 mm)."""
    if mag > lim['fmax']:
        return f'force {mag:.1f}'
    if z < z_contact - lim['sink']:
        return f'sink {z - z_contact:+.2f}'
    if z > z_contact + lim['lift']:   # 힘 방향 부호가 반대면 위로 올라간다
        return f'lift {z - z_contact:+.2f}'
    return None


def interp(table, x):
    """[[x, 값], ...] 직선 보간, 바깥은 끝값."""
    t = sorted(table)
    if x <= t[0][0]:
        return t[0][1]
    for (a, u), (b, v) in zip(t, t[1:]):
        if x <= b:
            return u + (v - u) * (x - a) / (b - a)
    return t[-1][1]


def steady(ts, vs, win, tol):
    """마지막 win 초 평균이 그 앞 win 초 평균과 tol 안이면 그 평균, 아니면 None (2026-12-15)."""
    if not ts or ts[-1] - ts[0] < 2 * win - 1e-6:
        return None
    t1 = ts[-1] - win
    last = [v for t, v in zip(ts, vs) if t > t1]
    prev = [v for t, v in zip(ts, vs) if t1 - win < t <= t1]
    if not last or not prev:
        return None
    m = sum(last) / len(last)
    return m if abs(m - sum(prev) / len(prev)) < tol else None


def bin_profile(xs, zs, step=1.0):
    """x 칸(step mm)마다 z 중앙값. 반환 [{x, z, n}] (x 오름차순)."""
    by = {}
    for x, z in zip(xs, zs):
        by.setdefault(round(x / step) * step, []).append(z)
    return [dict(x=round(k, 3), z=round(st.median(v), 3), n=len(v)) for k, v in sorted(by.items())]


def stats(v):
    v = [x for x in v if x is not None]
    if not v:
        return None
    return dict(n=len(v), mean=round(st.mean(v), 3), sd=round(st.pstdev(v), 3), min=round(min(v), 3), max=round(max(v), 3))


def step_size(xs, vals, before=(580.0, 600.0), after=(530.0, 550.0)):
    """관절3 약 57.6° 계단 크기 (2026-12-14): after 구간 중앙값 − before 구간 중앙값 (x mm). 한쪽이라도 5개 미만이면 None.
    계단은 x 약 558~574 (E13). before = 계단 앞(x 큰 쪽), after = 계단 뒤."""
    a = [v for x, v in zip(xs, vals) if before[0] <= x <= before[1]]
    b = [v for x, v in zip(xs, vals) if after[0] <= x <= after[1]]
    if len(a) < 5 or len(b) < 5:
        return None
    return round(st.median(b) - st.median(a), 3)
