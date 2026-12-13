import copy
import os

from paving_flatten import core, runner, sim

CFG = core.load_config(os.path.join(os.path.dirname(__file__), '..', 'config', 'flatten.yaml'))


class NullLog:
    def event(self, level, msg):
        pass

    def add(self, row):
        pass


def cfg(**z):
    c = copy.deepcopy(CFG)
    c['z'].update(z)
    return c


def test_validate_real_needs_measured():
    c = cfg()
    assert core.validate(c, real=False) == []
    errs = core.validate(c, real=True)
    assert any('area.measured' in e for e in errs) and any('plate.measured' in e for e in errs)


def test_edge_push_measurement_20261212():
    # 3단계 실측: base +X 로 날 모서리를 밂. A(+Y) ext Fx +6.48, Mz −0.121 / B(−Y) +6.89, +0.155
    c = cfg()
    c['plate']['tcp_offset_y'] = 0.0
    yA = core.y_centroid(*core.resistance(c, [6.483, 0, 0, 0, 0, -0.121], [0] * 6, direction=-1), 0.3)
    yB = core.y_centroid(*core.resistance(c, [6.894, 0, 0, 0, 0, 0.155], [0] * 6, direction=-1), 0.3)
    assert yA > 15 and yB < -15                # +X 로 미는 힘 = 당길 때 자갈이 주는 힘과 같은 방향 → R > 0


def test_y_centroid_sign_and_guard():
    # 저항이 왼쪽(+Y) 20 mm 에 있으면: Mz = −y·Fx = −0.02·Fx → y_c = +20
    assert abs(core.y_centroid(10.0, -0.2, 0.3) - 20.0) < 1e-9
    assert core.y_centroid(0.1, -0.2, 0.3) is None
    assert core.left_share(None, 75) == 0.5
    assert core.left_share(1e6, 75) == 1.0


def test_resistance_direction_and_tcp_offset():
    c = cfg()
    c['plate']['tcp_offset_y'] = 0.0
    c['force']['sign'] = -1                 # 반작용 부호 설정일 때의 계산 확인
    tare = [0.0] * 6
    ext = [-5.0, 0, 0, 0, 0, 0.1]          # 반작용 부호 → 가해진 Fx = +5, Mz = −0.1
    R, M = core.resistance(c, ext, tare, -1)
    assert R == 5.0 and abs(M + 0.1) < 1e-12
    R2, M2 = core.resistance(c, [5.0, 0, 0, 0, 0, -0.1], tare, +1)    # 밀 때는 부호가 뒤집힘
    assert R2 == 5.0 and abs(M2 + 0.1) < 1e-12
    c['plate']['tcp_offset_y'] = 10.0       # TCP 가 10 mm 왼쪽으로 잘못 잡힘 → Mz + 0.01·Fx
    _, M3 = core.resistance(c, ext, tare, -1)
    assert abs(M3 - (-0.1 + 0.05)) < 1e-12


def test_bin_stroke_drops_gaps():
    edges = [0, 10, 20]
    s = [{'x': 5, 'fx': 1.0, 'mz': 0.0}, {'x': 6, 'fx': 100.0, 'mz': 0.0, 'gap': True}, {'x': 15, 'fx': 2.0, 'mz': -0.02}]
    b = core.bin_stroke(s, edges, 0.3)
    assert b[0]['fx'] == 1.0 and b[0]['n'] == 1
    assert abs(b[1]['y_c'] - 10.0) < 1e-9


def test_estimate_map_uses_onset_level():
    c = cfg(floor=0.0)
    c['force']['drag_gain_n_per_mm'] = 0.8   # 지도 계산 논리 시험: 모의 모델 값으로 고정 (실측 0.20 에서는 1 mm = 0.2 N < 임계 0.3 N, 7단계에서 재설계)
    a = c['force']['drag_gain_n_per_mm']
    none = {'n': 0, 'fx': None, 'mz': None, 'y_c': None}
    hi = {'z': 12.0, 'bins': [dict(none, row=r) for r in range(4)]}
    hi['bins'][1] = {'row': 1, 'n': 5, 'fx': 2 * a, 'mz': 0.0, 'y_c': 0.0}             # 줄1: h = 12 + 2
    lo = {'z': 10.0, 'bins': [{'row': r, 'n': 5, 'fx': 1 * a, 'mz': 0.0, 'y_c': 0.0} for r in range(4)]}
    lo['bins'][1] = {'row': 1, 'n': 5, 'fx': 9 * a, 'mz': 0.0, 'y_c': 0.0}             # 깎인 뒤 값 → 무시해야 함
    m = core.estimate_map([lo, hi], c)
    assert abs(m['rows'][1]['h'] - 14.0) < 1e-9
    assert abs(m['rows'][0]['h'] - 11.0) < 1e-9


def test_plan_moves_toward_deficit_and_blocks_without_push():
    c = cfg(floor=0.0)

    def mk(hs):
        return {'rows': [{'row': i, 'h': h, 'h_left': h, 'h_right': h, 'status': 'ok'} for i, h in enumerate(hs)]}
    p = core.plan_moves(mk([6, 10, 14, 10]), c)          # 줄2 남음 → 줄0 (−X 쪽) 으로 당김
    st = [m for m in p['moves'] if m['type'] == 'strike']
    assert st and st[0]['row'] == 2 and st[0]['to_row'] == 0 and st[0]['x_from'] > st[0]['x_to']
    p = core.plan_moves(mk([14, 10, 10, 6]), c)          # 모자란 줄이 먼 쪽 → 당기기만으로는 못 함
    assert p['moves'] == [] and p['blocked_rows'] == [0]
    c['plan']['allow_push'] = True
    p = core.plan_moves(mk([14, 10, 10, 6]), c)
    assert p['moves'][0]['x_to'] > p['moves'][0]['x_from']


def test_plan_lateral_sign():
    c = cfg(floor=0.0)
    m = {'rows': [{'row': 0, 'h': 10, 'h_left': 14, 'h_right': 6, 'status': 'ok'}] +
         [{'row': i, 'h': 10, 'h_left': 10, 'h_right': 10, 'status': 'ok'} for i in (1, 2, 3)]}
    mv = core.plan_moves(m, c)['moves'][0]
    assert mv['type'] == 'lateral' and mv['to'] == 'right' and mv['yaw'] < 0     # −yaw → −Y(오른쪽)


def test_z_lower_limit_refuses():
    c = cfg(floor=50.0)
    r = runner.Runner(sim.SimRobot(c, bumps=[], noise=False), c, NullLog())
    try:
        r.stroke(500, 480, 51.0)
    except runner.SafetyStop as e:
        assert 'Z 하한' in str(e)
    else:
        raise AssertionError('하한 아래 명령이 통과함')


def test_sim_flat_field_resistance_matches_gain():
    c = cfg(floor=50.0)
    rb = sim.SimRobot(c, bumps=[], noise=False, carry_gain=0.0)
    rec = runner.Runner(rb, c, NullLog()).stroke(520, 500, 58.0)     # 깊이 2 mm
    fx = [b['fx'] for b in rec['bins'] if b['fx'] is not None]
    assert all(abs(f - 2 * c['force']['drag_gain_n_per_mm']) < 0.1 for f in fx)


def test_sim_y_centroid_sees_left_heavy():
    c = cfg(floor=50.0)
    c['force']['drag_gain_n_per_mm'] = 0.8   # 모의 모델 값으로 고정 (실측 0.20 이면 이 둔덕 저항이 임계 아래)
    yc = core.plate_center_y(c)
    rb = sim.SimRobot(c, bumps=[(510, yc + 25, 6, 15)], layer=6.0, noise=False, carry_gain=0.0)
    rec = runner.Runner(rb, c, NullLog()).stroke(560, 460, 57.0)
    ys = [b['y_c'] for b in rec['bins'] if b['y_c'] is not None]
    assert ys and max(ys) > 10                                         # 왼쪽(+Y) 이 무거움


def test_sim_floor_touch_and_auto_runs():
    c = cfg()
    rb = sim.SimRobot(c, seed=1)
    r = runner.Runner(rb, c, NullLog())
    z = r.floor_touch(*runner.touch_point(c), rb.floor + 40, rb.floor - 10)
    assert abs(z - rb.floor) < 0.5
    assert r.auto(truth_fn=rb.truth) in ('done', 'stuck', 'max_iter', 'short')


def test_transit_goes_up_first_and_turns_only_at_safe_height():
    c = cfg(floor=50.0)
    rb = sim.SimRobot(c, bumps=[], noise=False)
    rb.pose[:3] = [300.0, -118.9, 60.0]                # 영역 밖, 벽(75)보다 낮은 곳에서 시작
    path = []
    orig = rb.move_line

    def rec(pos, vel, acc, wait=True):
        path.append((rb.get_pose(), list(pos)))
        return orig(pos, vel, acc, wait)
    rb.move_line = rec
    runner.Runner(rb, c, NullLog()).stroke(560, 500, 58.0, yaw=20.0)
    z_safe = 50.0 + c['z']['safe_offset']
    first_from, first_to = path[0]
    assert first_to[:2] == first_from[:2] and first_to[2] == z_safe       # 처음엔 수직 상승만
    for frm, to in path:
        if abs(to[3] - frm[3]) > 1e-6:                                    # 자세가 바뀌는 이동은
            assert min(frm[2], to[2]) >= z_safe - 1e-6                    # 안전 높이에서만
        if abs(to[0] - frm[0]) + abs(to[1] - frm[1]) > 1e-6 and min(frm[2], to[2]) < z_safe - 1e-6:
            assert min(frm[2], to[2]) >= 50.0 + c['z']['floor_margin'] - 1e-6   # 낮은 수평 이동은 당기기·후퇴뿐
            assert c['area']['x_min'] <= to[0] <= c['area']['x_max']           # 인도 안에서만


def test_fit_stiffness():
    from paving_flatten.stiffness_probe import fit_stiffness
    pts = [{'travel': 0.5 * i, 'force': max(0.0, 2.0 * (0.5 * i - 1.0)) + 0.02} for i in range(1, 11)]   # 1 mm 에서 닿고 2 N/mm
    f = fit_stiffness(pts, 0.5)
    assert f['contact'] and abs(f['contact_travel_mm'] - 1.5) < 1e-9
    assert abs(f['k_n_per_mm'] - 2.0) < 1e-6 and abs(f['deflection_at_3n_mm'] - 1.5) < 1e-6
    assert fit_stiffness([{'travel': 1, 'force': 0.1}], 0.5) == {'contact': False}


def test_drag_analysis():
    from paving_flatten.drag_probe import analyze, stroke_stats
    import random
    rng = random.Random(0)

    def mk(depth, gain=0.8, sd=0.05):
        return [{'x': 640 - i * 0.3, 'R': gain * depth + rng.gauss(0, sd), 'M': 0.0} for i in range(500)]
    strokes = [{'depth': d, 'stats': stroke_stats(mk(d), 20.0, 0.3)} for d in (0.0, 2.0, 4.0, 6.0, 4.0)]
    a = analyze(strokes)
    assert abs(a['gain_n_per_mm'] - 0.8) < 0.02 and a['r2'] > 0.99
    assert a['snr_2mm'] > 20 and all(a['pass'].values())
    assert strokes[1]['stats']['n'] < 500                      # 시작 20 mm 는 뺌


def test_joint_wrench_matches_controller_below_x565():
    # 20261212_120227_s01_press (x 542.5, 정지): 이 구간에서는 컨트롤러 external_tcp_force 와 같아야 한다
    q = [-12.346875, 28.159214, 63.195831, 0.000529, 89.376106, -13.150043]
    tau = [-0.777474, 0.525250, -0.116781, 0.168493, 0.190220, 0.401692]
    ext = [2.0116, -1.1077, 0.7787, 0.7191, 1.0912, -0.4121]
    w = core.joint_wrench(q, tau, 453.5)
    for a, b in zip(w[:3], ext[:3]):
        assert abs(a - b) < 0.3
    for a, b in zip(w[3:], ext[3:]):
        assert abs(a - b) < 0.3


def test_drag_analysis_removes_air_baseline_and_boundary():
    # 공중 2줄 + 자갈 1줄 합성. A 는 x≥560 에서 +4 N 계단, 자갈 줄은 모든 x 에서 +1 N, Mz 는 y_c=+20 mm 가 되게.
    from paving_flatten import drag_analysis

    def stroke(k, depth, add_fx, add_mz):
        rows = []
        for i in range(5):
            rows.append({'stroke': k, 'phase': 'base', 'depth': depth, 'tcp_x': 660.0, 'tcp_z': 16.0,
                         **{f'ext_{a}': 0.0 for a in drag_analysis.FT}, **{f'jw_{a}': 0.0 for a in drag_analysis.FT}})
        for i in range(301):
            x = 660.0 - i * 0.5
            step = 4.0 if x >= 560 else 0.0
            v = {'fx': add_fx, 'fy': 0.0, 'fz': 0.0, 'mx': 0.0, 'my': 0.0, 'mz': add_mz}
            rows.append({'stroke': k, 'phase': 'drag', 'depth': depth, 'tcp_x': x, 'tcp_z': 16.0 - depth,
                         **{f'ext_{a}': v[a] + (step if a == 'fx' else 0.0) for a in drag_analysis.FT},
                         **{f'jw_{a}': v[a] for a in drag_analysis.FT}})
        return rows

    rows = stroke(1, 0.0, 0.0, 0.0) + stroke(2, 0.0, 0.0, 0.0) + stroke(3, 8.0, 1.0, -0.02)
    cfg = {'force': {'sign': 1}, 'plate': {'tcp_offset_y': 0.0}}
    res = drag_analysis.analyze_rows(rows, cfg)
    for name in ('A', 'B'):
        s = res['signals'][name]
        assert abs(s['air_repeat_sd']) < 1e-9
        assert abs(s['strokes'][3]['R_mean'] - 1.0) < 1e-6
        assert abs(s['strokes'][3]['y_c'] - 20.0) < 1e-3
    assert res['signals']['A']['strokes'][3]['n_bins'] < res['signals']['B']['strokes'][3]['n_bins']


def test_drag_analysis_groups_y_c_by_label():
    # 왼쪽(+Y) 배치는 y_c +20, 오른쪽은 −20 이 되도록 Mz 를 준 합성 줄
    from paving_flatten import drag_analysis

    def stroke(k, add_fx, add_mz):
        rows = [{'stroke': k, 'phase': 'base', 'depth': 0.0 if add_fx == 0 else 8.0, 'tcp_x': 660.0, 'tcp_z': 16.0,
                 **{f'ext_{a}': 0.0 for a in drag_analysis.FT}, **{f'jw_{a}': 0.0 for a in drag_analysis.FT}}] * 3
        for i in range(201):
            v = {'fx': add_fx, 'fy': 0.0, 'fz': 0.0, 'mx': 0.0, 'my': 0.0, 'mz': add_mz}
            rows.append({'stroke': k, 'phase': 'drag', 'depth': 0.0 if add_fx == 0 else 8.0, 'tcp_x': 620.0 - i * 0.5,
                         'tcp_z': 10.0, **{f'ext_{a}': v[a] for a in drag_analysis.FT},
                         **{f'jw_{a}': v[a] for a in drag_analysis.FT}})
        return rows

    rows = stroke(1, 0.0, 0.0) + stroke(2, 1.0, -0.02) + stroke(3, 1.0, -0.02) + stroke(4, 1.0, 0.02)
    res = drag_analysis.analyze_rows(rows, {'force': {'sign': 1}, 'plate': {'tcp_offset_y': 0.0}},
                                     labels=['air', 'left', 'left', 'right'])
    g = res['signals']['B']['y_c_by_label']
    assert g['left']['n'] == 2 and abs(g['left']['mean'] - 20.0) < 1e-3
    assert g['right']['n'] == 1 and abs(g['right']['mean'] + 20.0) < 1e-3
    assert 'air' not in g


def test_surface_find_contact():
    from paving_flatten.surface_probe import find_contact
    zs = [20.0 - 0.1 * i for i in range(60)]
    dfz = [0.05] * 40 + [0.6] * 20          # z 16.0 부터 닿음
    assert abs(find_contact(zs, dfz, 0.5, 5) - 16.0) < 1e-9
    assert find_contact(zs, [0.6, 0.0] * 30, 0.5, 5) is None   # 튀는 샘플은 연속이 아니라 무시


def test_level_map_per_cell():
    # 칸 2개(출발 x 620, 555). 칸마다 공중 2줄 + 높이 3단계(2 mm 간격). 윗면: 칸1 z 13.6, 칸2 z 11.5, a = 0.2 N/mm.
    # 위 줄이 깎은 뒤 다음 줄은 한 단계(2 mm)만 깎는다. 칸2 는 공중에서 x 마다 다른 기준선(+1 N 오프셋)을 갖는다.
    from paving_flatten import drag_analysis

    a, top = 0.2, {620.0: 13.6, 555.0: 11.5}
    off = {620.0: 0.0, 555.0: 1.0}

    def stroke(k, x0, z, fx, mz=0.0):
        rows = [{'stroke': k, 'phase': 'base', 'depth': 0.0, 'tcp_x': x0, 'tcp_z': 21.2,
                 **{f'ext_{c}': 0.0 for c in drag_analysis.FT}, **{f'jw_{c}': 0.0 for c in drag_analysis.FT}}] * 3
        for i in range(91):
            x = x0 - i * 0.5
            v = {'fx': fx + off[x0] * (x - 500) / 100, 'fy': 0.0, 'fz': 0.0, 'mx': 0.0, 'my': 0.0, 'mz': mz}
            rows.append({'stroke': k, 'phase': 'drag', 'depth': 21.2 - z, 'tcp_x': x, 'tcp_z': z,
                         **{f'ext_{c}': v[c] for c in drag_analysis.FT}, **{f'jw_{c}': v[c] for c in drag_analysis.FT}})
        return rows

    rows, k, cut = [], 0, dict(top)
    for x0 in (620.0, 555.0, 620.0, 555.0):
        k += 1
        rows += stroke(k, x0, 21.2, 0.0)
    for z in (14.2, 12.2, 10.2):
        for x0 in (620.0, 555.0):
            k += 1
            d = max(0.0, cut[x0] - z)
            cut[x0] = min(cut[x0], z)
            rows += stroke(k, x0, z, a * d, mz=-0.02 * a * d if x0 == 620.0 else 0.0)
    res = drag_analysis.analyze_rows(rows, {'force': {'sign': 1}, 'plate': {'tcp_offset_y': 0.0}},
                                     skip_mm=10.0, end_skip_mm=5.0, length_mm=45.0)
    m = drag_analysis.level_map(res)
    c1, c2 = m[620.0], m[555.0]
    assert c1['z_on'] == 12.2 and abs(c1['h'] - 13.6) < 0.05 and abs(c1['gain'] - a) < 1e-6
    assert c1['side'] is None                       # R_on 0.28 N < 0.5 → 방향 내지 않음
    m2 = drag_analysis.level_map(res, dir_min_r=0.2)
    assert m2[620.0]['side'] == 'left'              # y_c = +20 mm
    assert c2['z_on'] == 10.2 and c2['gain_src'] == 'config' and abs(c2['h'] - 11.5) < 0.05
    assert c2['status'] == 'ok'


def test_drag_analysis_push_stroke_sign():
    # +X 로 미는 줄(음수 길이): 자갈이 −X 로 미는 힘(Fx −1 N)이 저항 R +1 N 이 되어야 한다 (9a 양쪽 쓸기)
    from paving_flatten import drag_analysis

    def stroke(k, fx):
        rows = [{'stroke': k, 'phase': 'base', 'depth': 0.0 if fx == 0 else 5.0, 'tcp_x': 372.0, 'tcp_z': 21.2,
                 **{f'ext_{c}': 0.0 for c in drag_analysis.FT}, **{f'jw_{c}': 0.0 for c in drag_analysis.FT}}] * 3
        for i in range(201):
            v = {'fx': fx, 'fy': 0.0, 'fz': 0.0, 'mx': 0.0, 'my': 0.0, 'mz': 0.0}
            rows.append({'stroke': k, 'phase': 'drag', 'depth': 0.0 if fx == 0 else 5.0, 'tcp_x': 372.0 + i * 0.5, 'tcp_z': 16.0,
                         **{f'ext_{c}': v[c] for c in drag_analysis.FT}, **{f'jw_{c}': v[c] for c in drag_analysis.FT}})
        return rows

    rows = stroke(1, 0.0) + stroke(2, -1.0)
    res = drag_analysis.analyze_rows(rows, {'force': {'sign': 1}, 'plate': {'tcp_offset_y': 0.0}}, lengths=[-100.0, -100.0])
    assert abs(res['signals']['A']['strokes'][2]['R_mean'] - 1.0) < 1e-9


def test_surface_report_areas():
    from paving_flatten.surface_report import trap_mean, signed_areas
    xs = [0.0, 10.0, 20.0]
    assert abs(trap_mean(xs, [1.0, 1.0, 1.0]) - 1.0) < 1e-9
    pos, neg = signed_areas(xs, [1.0, -1.0, 1.0])   # 부호 바뀌는 칸은 0 지점(5, 15)에서 나눔
    assert abs(pos - 5.0) < 1e-9 and abs(neg + 5.0) < 1e-9


def test_surface_find_contact_back():
    from paving_flatten.surface_probe import find_contact_back
    zs = [20.0 - 0.05 * i for i in range(200)]            # 20.0 → 10.05
    drift = [0.04 * (20.0 - z) for z in zs]              # 공중에서 천천히 오름 (최대 +0.4)
    dfz = [d + (max(0.0, (12.0 - z) * 1.0) if z < 12.0 else 0.0) for d, z in zip(drift, zs)]   # z 12 에서 닿아 1 N/mm
    zc = find_contact_back(zs, dfz, 'stop_n')
    assert 11.5 < zc <= 12.05                             # 드리프트가 아닌 실제 닿은 곳 근처
    assert find_contact_back(zs, dfz, 'floor') is None    # 하한까지 내려갔으면 빈 곳


def test_plan_sweep_moves_surplus_to_nearest_deficit():
    from paving_flatten.plan_sweep import plan
    xs = [370.0, 390.0, 410.0, 430.0, 450.0, 470.0]
    zs = [9.0, 9.0, 10.0, 10.0, 11.0, 11.0]          # T 10: 큰 x 쪽이 남고 작은 x 쪽이 모자람
    st_, es = plan(xs, zs, 10.0)
    assert len(st_) == 1 and st_[0]['dir'] == '-X'
    assert st_[0]['x0'] == 480.0 and st_[0]['x1'] == 370.0   # 남는 곳 바깥(470+10)에서 모자란 곳 끝까지
    assert max(abs(e) for e in es) < 1e-6                     # 양이 맞으면 모두 T


def test_plan_sweep_cut_dz_and_side_balance():
    from paving_flatten.plan_sweep import plan, side_balance
    xs = [370.0, 390.0, 410.0, 430.0, 450.0, 470.0]
    zs = [9.0, 9.0, 10.0, 10.0, 11.0, 11.0]
    st_, es = plan(xs, zs, 10.0, cut_dz=0.5)                  # T+0.5 로 쓸면 남는 곳에 0.5 가 남고 실어 가는 양은 절반
    assert st_[0]['vol'] == 20.0 and es[-1] == 0.5 and es[0] < 0
    far, near = side_balance(xs, es, 420.0)
    assert far > near                                         # 먼 쪽이 많음 → 마무리는 −X 당기기
    far2, near2 = side_balance(xs, [1.0, 0, 0, 0, 0, -1.0], 420.0)
    assert near2 > far2
