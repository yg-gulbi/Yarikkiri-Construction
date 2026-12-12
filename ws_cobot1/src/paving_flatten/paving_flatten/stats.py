"""측정값 요약 계산 (ROS 없이 시험 가능)."""
import math


def _mean_std(vals):
    n = len(vals)
    m = sum(vals) / n
    return m, math.sqrt(sum((v - m) ** 2 for v in vals) / n)


def summarize(t_mono, columns, miss_factor=2.5):
    """t_mono: 샘플 시각(s) 목록, columns: {이름: 값 목록}. 주기·누락·축별 통계를 돌려준다."""
    n = len(t_mono)
    out = {'samples': n}
    if n < 2:
        return out
    dts = [b - a for a, b in zip(t_mono, t_mono[1:])]
    dt_sorted = sorted(dts)
    med = dt_sorted[len(dts) // 2]
    out.update({
        'duration_s': t_mono[-1] - t_mono[0],
        'rate_hz': (n - 1) / (t_mono[-1] - t_mono[0]),
        'dt_median_s': med,
        'dt_max_s': dt_sorted[-1],
        'gaps_over_factor': sum(1 for d in dts if d > miss_factor * med),
        'miss_factor': miss_factor,
        'axes': {},
    })
    for name, vals in columns.items():
        vals = [v for v in vals if v is not None]
        if not vals:
            continue
        m, s = _mean_std(vals)
        out['axes'][name] = {'mean': m, 'std': s, 'min': min(vals), 'max': max(vals)}
    return out


def press_response(t_rel, columns, base_end, win_start, win_end):
    """누름 확인: 기준 구간 [0, base_end)와 누름 구간 [win_start, win_end)의 평균 차이를 축별로, 크기순으로 돌려준다."""
    res = []
    for name, vals in columns.items():
        base = [v for t, v in zip(t_rel, vals) if t < base_end and v is not None]
        win = [v for t, v in zip(t_rel, vals) if win_start <= t < win_end and v is not None]
        if len(base) < 2 or len(win) < 2:
            continue
        bm, bs = _mean_std(base)
        wm = sum(win) / len(win)
        res.append({'axis': name, 'delta': wm - bm, 'base_std': bs,
                    'snr': abs(wm - bm) / bs if bs > 0 else float('inf')})
    return sorted(res, key=lambda r: abs(r['delta']), reverse=True)
