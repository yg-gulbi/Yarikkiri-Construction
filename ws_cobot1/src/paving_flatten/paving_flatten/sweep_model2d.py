"""2D 쓸기 모델 + 롤러 측정 흉내 (R1, 2026-12-15, 롤러 3D 지도 흐름용. 실측 미검증).

지도 H[iy][ix]: x 1 mm (WALL_X 355~659, 305칸) × y 1 mm (인도 가운데 기준 −40~+40, 81칸).
쓸기 하나는 sweep_model.simulate 를 그대로 쓴다 (모델을 새로 만들지 않음):
  - x 쓸기 (날 끝선이 y 방향, 지금 쓸기): 날이 덮는 y 행마다 1차원 simulate.
  - y 쓸기 (날 90° 회전, 날 끝선이 x 방향): 날이 덮는 x 열마다 1차원 simulate, 벽 = 인도 옆벽 y ±40.
가정: 행·열 사이로 옆으로 흐르는 모래는 없음. 벽 너머(칸 밖)로 나간 양은 잃음 (1차원 모델과 같은 가정).
잃음은 mm³ (칸 1 mm × 1 mm 의 합).
"""
import math
import random

from paving_flatten.sweep_model import WALL_X, simulate

WALL_Y = (-40, 40)       # 인도 안쪽 폭 80 mm (작업맵 80.2), 가운데 0
BLADE_W = 75             # 날 폭 mm
ROLLER_R, ROLLER_W = 32.0, 24   # 롤러 V6 Ø64 × 24
LANES = (-25.0, 0.0, 25.0)      # 롤러 줄 y (가운데 ± (40 − 12 − 여유 3), 2026-12-15 시뮬레이션 가정)
ROLLER_X = (385, 630)           # 롤러가 지나가는 x (벽 − 바퀴 반지름)
SCRAPER_XS = (361.0, 370.0, 380.0, 390.0, 630.0, 640.0, 654.0)   # 끝점 + 겹침점 390·630 (롤러와 높이 맞춤용)
NX, NY = WALL_X[1] - WALL_X[0] + 1, WALL_Y[1] - WALL_Y[0] + 1


def blank(z=11.0):
    return [[z] * NX for _ in range(NY)]


def iy(y):
    return int(round(y)) - WALL_Y[0]


def ix(x):
    return int(round(x)) - WALL_X[0]


def band(center, width=BLADE_W, lo=WALL_Y[0], hi=WALL_Y[1]):
    """날이 덮는 1 mm 칸 좌표 (가운데 center, 폭 width), 벽 안쪽만."""
    a = int(round(center - (width - 1) / 2))
    return [v for v in range(a, a + width) if lo <= v <= hi]


def sweep_x(H, s, T, blade_y=0.0, fill_eff=1.0, wall_top=None):
    """x 쓸기 하나: 날이 덮는 y 행마다 simulate. s = dict(x0, x1, cut, cap). 반환 잃음 mm³."""
    lost = 0.0
    for y in band(blade_y):
        lost += simulate(H[iy(y)], [dict(s)], T, fill_eff=fill_eff, wall_top=wall_top)
    return lost


def sweep_y(H, s, T, fill_eff=1.0, wall_top=None):
    """y 쓸기 하나 (날 90° 회전): s = dict(xc, y0, y1, cut, cap). 날이 덮는 x 열마다 y 방향 simulate. 반환 잃음 mm³."""
    lost = 0.0
    for x in band(s["xc"], lo=WALL_X[0], hi=WALL_X[1]):
        j = ix(x)
        col = [H[i][j] for i in range(NY)]
        lost += simulate(col, [dict(x0=s["y0"], x1=s["y1"], cut=s["cut"], cap=s.get("cap"))], T, walls=WALL_Y, fill_eff=fill_eff, wall_top=wall_top)
        for i in range(NY):
            H[i][j] = col[i]
    return lost


def volume(H):
    return sum(sum(r) for r in H)


def stats(H, x_rng=(365, 650), y_rng=WALL_Y):
    """σ (mm), 평균. 기본은 x 365~650 × 인도 폭 전체 (날이 못 닿는 벽 옆 칸 포함)."""
    v = [H[iy(y)][ix(x)] for y in range(y_rng[0], y_rng[1] + 1) for x in range(x_rng[0], x_rng[1] + 1)]
    m = sum(v) / len(v)
    return dict(sd=(sum((a - m) ** 2 for a in v) / len(v)) ** 0.5, mean=m)


def roller_lane(H, y, xs=ROLLER_X, r=ROLLER_R, w=ROLLER_W):
    """롤러 한 줄 측정 흉내: 바퀴 바닥 높이 = 폭 w 안 최고점의 x 방향 원(반지름 r) 덮개. 1 mm 곡선 [(x, z)].
    폭 방향: 바퀴는 가장 높은 돌에 얹힘 (최댓값). 진행 방향: 원이 구멍을 건너뜀 (z(x) = max_u h(x+u) − (r − √(r² − u²)))."""
    rows = [iy(v) for v in band(y, w)]
    top = [max(H[i][j] for i in rows) for j in range(NX)]
    k = int(r)
    drop = [r - math.sqrt(r * r - u * u) for u in range(-k, k + 1)]
    out = []
    for x in range(xs[0], xs[1] + 1):
        j = ix(x)
        out.append((float(x), max(top[j + u] - drop[u + k] for u in range(-k, k + 1) if 0 <= j + u < NX)))
    return out


def scraper_point(H, x, blade_y=0.0):
    """스크래퍼 점 측정 흉내 (surface_probe): 날을 수직으로 내려 처음 닿는 높이 = 날 끝선(y 75 mm) 위 최고점."""
    j = ix(x)
    return max(H[iy(y)][j] for y in band(blade_y))


def measure(H, sn=0.0, rnd=None, lanes=LANES, scraper_xs=SCRAPER_XS):
    """롤러 3줄 + 스크래퍼 끝점. sn: 측정 잡음 σ (mm). 반환 dict(lanes={y: [(x, z)]}, points=[(x, z)])."""
    rnd = rnd or random.Random(0)
    nz = (lambda: rnd.gauss(0, sn)) if sn else (lambda: 0.0)
    return dict(lanes={y: [(x, z + nz()) for x, z in roller_lane(H, y)] for y in lanes},
                points=[(x, scraper_point(H, x) + nz()) for x in scraper_xs])
