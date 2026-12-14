import json
import math
import os

from paving_flatten.map_check import fit_rigid, map_points, parse_answer

MAP = os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'docs', 'parts', 'system', '작업맵', 'AI_절대좌표.json')


def test_map_points_from_main_map():
    m = json.load(open(MAP, encoding='utf-8'))
    pts = {p['name']: p for p in map_points(m, ['board', 'studs', 'sidewalk', 'docks'])}
    assert (pts['near_right']['x'], pts['near_right']['y']) == (330.0, -175.0)
    assert pts['near_wall_W07']['x'] == 362.083 and pts['far_wall_W10']['x'] == 666.875
    assert (pts['dock_roller']['x'], pts['dock_roller']['y']) == (517.0, -203.0)
    assert (pts['dock_scraper']['x'], pts['dock_scraper']['y']) == (582.0, -222.0)   # X480 정정본 (main f1aef7d)
    assert len(pts) == 2 + 5 + 4 + 2


def test_parse_answer():
    assert parse_answer('') == ('ok', 0.0, 0.0)
    assert parse_answer('-7.5 0') == ('typed', -7.5, 0.0) and parse_answer('1,2') == ('typed', 1.0, 2.0)
    assert parse_answer('j') == ('jog',) and parse_answer('x') is None


def test_fit_rigid_recovers_shift_and_rotation():
    th = math.radians(0.5)
    pts = [(330, -175), (643, -55), (370, 90), (643, 90), (514, 25)]
    cx, cy = sum(p[0] for p in pts) / 5, sum(p[1] for p in pts) / 5
    rows = []
    for x, y in pts:   # 실제 = 맵을 중심 기준 0.5° 돌리고 (−7.5, 2) 이동
        rx = cx + (x - cx) * math.cos(th) - (y - cy) * math.sin(th) - 7.5
        ry = cy + (x - cx) * math.sin(th) + (y - cy) * math.cos(th) + 2.0
        rows.append(dict(x=x, y=y, dx=rx - x, dy=ry - y))
    f = fit_rigid(rows)
    assert abs(f['tx'] + 7.5) < 0.05 and abs(f['ty'] - 2.0) < 0.05 and abs(f['theta_deg'] - 0.5) < 0.01 and f['rms_after'] < 0.05


def test_fit_rigid_wall_faces_use_one_component():
    rows = [dict(x=362.1, y=-118.9, dx=-7.5, dy=None), dict(x=666.9, y=-126.9, dx=-7.5, dy=None)]
    f = fit_rigid(rows)
    assert f['tx'] == -7.5 and f['ty'] == 0.0 and f['theta_deg'] is None
    assert fit_rigid([]) is None
