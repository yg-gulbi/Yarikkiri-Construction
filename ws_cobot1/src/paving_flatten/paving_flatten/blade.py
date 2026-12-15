"""90° 로 돌린 스크래퍼 V5 날과 인도 옆벽 사이 틈 (계획 plan_y 와 실행 drag_probe 가 같이 씀)."""
Y_WALL = (-159.0, -78.8)   # 인도 옆벽 안쪽 면 y (작업맵, BASE)
Y_CENTER = sum(Y_WALL) / 2
WALL_TOP_Z = 31.2
Y_GAP = 1.4                # 최소 틈 mm (계산값. 사용자 2026-12-15 "벽쪽에 더 붙게": 3.8 → 약 1.5)
HALF_T = ((0.0, 1.15), (10.0, 2.83), (14.0, 3.6), (17.0, 4.2), (20.0, 4.81), (21.0, 5.64), (22.0, 6.48), (23.0, 7.32))   # 날 끝 위 높이 → 반두께 (STL 단면)


def half_t(z):
    """날 끝이 z 일 때 벽 윗면 높이에서 날의 반두께."""
    h = WALL_TOP_Z - z
    if h >= HALF_T[-1][0]:
        return HALF_T[-1][1]
    return next(a[1] + (b[1] - a[1]) * (h - a[0]) / (b[0] - a[0]) for a, b in zip(HALF_T, HALF_T[1:]) if h <= b[0])


def y_gap(y, z):
    """날 가운데가 y(BASE)일 때 가까운 옆벽까지의 틈."""
    return min(y - Y_WALL[0], Y_WALL[1] - y) - half_t(z)


def y_reach(z, gap=Y_GAP + 0.1):
    """날 가운데가 갈 수 있는 |y| (인도 가운데 기준)."""
    return round((Y_WALL[1] - Y_WALL[0]) / 2 - half_t(z) - gap, 1)
