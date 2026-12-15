"""높이 지도 합치기 (가상 지형 → roller_map·surface_probe 로그 형식 → 지도)."""
import json
import math
import random

import pytest

from paving_flatten import height_map as hm
from paving_flatten.roller_plan import roller_to_xz

YC = -119.5


def terrain(x, y):
    """완만한 언덕·골 + 폭 방향 기울기 (mm)."""
    return 12.0 + 1.5 * math.sin(x / 35.0) + 0.02 * y


def wheel(x, y, r=32):
    """Ø64 × 24 바퀴 바닥 z: 폭 안 최고점 위의 원 덮개."""
    return max(max(terrain(x + u, y + v) for v in (-12, 0, 12)) - (r - math.sqrt(r * r - u * u)) for u in range(-r, r + 1))


def write_logs(tmp, x0=620, ys=(-20, 0, 20), bias=0.6, noise=0.05, pts=(361, 370, 380, 390, 450, 500, 610, 640, 654)):
    rnd = random.Random(1)
    roll, surf = tmp / 'r_s05_roll', tmp / 's_s04_surf'
    roll.mkdir()
    surf.mkdir()
    rows = [dict(lane=i, **{'pass': 1}, y=YC + y, stop='done',
                 profile=[dict(x=float(x), z=wheel(x, y) - bias + rnd.gauss(0, noise), n=9) for x in range(385, x0 + 1) if x != 470])
            for i, y in enumerate(ys, 1)]
    (roll / 'summary.json').write_text(json.dumps(dict(mode='roll', rows=rows)))
    p = [dict(x=float(x), z_contact=max(terrain(x, y) for y in (-37, 37)), z_min=None, stop_reason='stop_n') for x in pts]
    (surf / 'summary.json').write_text(json.dumps(dict(points=p)))
    (surf / 'run.json').write_text(json.dumps(dict(config=dict(floor_z=6.2))))
    return roll, surf


def test_cli_restores_virtual_terrain(tmp_path):
    roll, surf = write_logs(tmp_path)
    out = tmp_path / 'logs'
    assert hm.main(['--roll', str(roll), '--surf', str(surf), '--log-root', str(out)]) == 0
    d = next(out.glob('*_s05_map'))
    m = json.loads((d / 'height_map.json').read_text())
    assert (d / 'height_map.png').stat().st_size > 0
    assert m['xs'][0] == 361.0 and m['xs'][-1] == 654.0 and m['info']['n_overlap'] >= 1 and not m['warnings']
    # 롤러 기준 높이에는 누름 깊이(일정한 값 0.6)가 남으므로 그대로 비교해도 완료 기준 0.5 mm 안이어야 함
    err = [z - terrain(x, 0) for x, z in zip(m['xs'], m['zs'])]
    mae = sum(map(abs, err)) / len(err)
    mean = sum(err) / len(err)
    shape = sum(abs(e - mean) for e in err) / len(err)
    print(f'평균 절대 오차 {mae:.3f}, 치우침 {mean:+.3f}, 모양 오차 {shape:.3f}, 최대 {max(map(abs, err)):.3f} mm')
    assert mae <= 0.5 and shape <= 0.2
    xs, zs, _ = roller_to_xz(*hm.load_map(d / 'height_map.json'), overlap=(390.0, 450.0, 500.0, 610.0))
    assert xs == m['xs'] and max(abs(a - b) for a, b in zip(zs, m['zs'])) < 0.002   # planner 입력으로 다시 읽어도 같음


def test_last_pass_used_and_stopped_lane_skipped(tmp_path):
    prof = lambda z: [dict(x=float(x), z=z, n=1) for x in range(400, 421)]  # noqa: E731
    rows = [dict(y=YC, stop='done', profile=prof(12.0)), dict(y=YC, stop='done', profile=prof(11.5)),
            dict(y=YC + 20, stop='force 21.0', profile=prof(15.0))]
    (tmp_path / 'summary.json').write_text(json.dumps(dict(mode='roll', rows=rows)))
    lanes = hm.load_lanes([str(tmp_path)], YC)
    assert list(lanes) == [0.0] and lanes[0.0][0] == (400.0, 11.5)
    assert hm.load_lanes([str(tmp_path)], YC, x_max=410)[0.0][-1][0] == 410.0


def test_gap_filled_or_rejected():
    assert hm.fill_1mm([(400, 10.0), (404, 12.0)])[2] == (402.0, 11.0)
    with pytest.raises(ValueError):
        hm.fill_1mm([(400, 10.0), (410, 12.0)])


def test_empty_overlap_not_used_and_warned():
    m = hm.build({0.0: [(float(x), 12.0) for x in range(385, 621)]}, [(370.0, 11.0), (500.0, 7.2)], {500.0})
    assert m['info']['n_overlap'] == 0 and m['info']['offset'] == 0.0
    assert len(m['warnings']) == 2   # 겹침점 없음, 먼 쪽 끝점 없음
