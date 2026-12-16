"""통합 평탄화(flatten_all → scraper_pick → plan_roller → drag_probe 인자) 시험. 로봇·ROS 없이 가짜로 (2026-12-16)."""
import json
import os
import shlex
import sys
import types

import numpy as np
import pytest

from paving_flatten import blade
from paving_flatten import flatten_all as fa
from paving_flatten import plan_roller as Q
from paving_flatten import plan_y as P
from paving_flatten.params import PARAMS

SLEEVE = 1.0
XS = PARAMS['roll_point_xs']


def ground(x, y):
    """참 윗면: x 400~560 오른쪽이 낮고, 롤러가 못 가는 595~615 에 둔덕."""
    return 14.0 + (0.06 * y if 480 < x < 580 else 0.0) + (3.0 if 585 < x < 625 else 0.0) - (3.0 if x > 630 else 0.0)


def write_roll(d, f=ground, stop='done'):
    os.makedirs(d)
    rows = [dict(lane=k, y=-118.5 + y, stop=stop, profile=[dict(x=float(x), z=f(x, y) + SLEEVE) for x in range(396, 571)])
            for k, y in enumerate((0.0, 22.0, -22.0), 1)]
    json.dump(dict(mode='roll', rows=rows), open(os.path.join(d, 'summary.json'), 'w'))
    json.dump(dict(result='ok'), open(os.path.join(d, 'run.json'), 'w'))
    return str(d)


def write_surf(d):
    os.makedirs(d)
    pts = [dict(x=x, z_contact=max(ground(x, y) for y in range(-37, 38)), stop_reason='contact') for x in XS]
    json.dump(dict(points=pts), open(os.path.join(d, 'summary.json'), 'w'))
    json.dump(dict(result='ok'), open(os.path.join(d, 'run.json'), 'w'))
    return str(d)


@pytest.fixture(scope='module')
def planned(tmp_path_factory):
    t = tmp_path_factory.mktemp('p')
    c = dict(PARAMS, start_y=-118.5, flat_robust_iters=150)
    lanes, pts = Q.load(write_roll(str(t / 'r')), write_surf(str(t / 's')), c)
    return Q.plan(lanes, pts, c), c


def test_map_keeps_points_outside_real_roller_range():
    """실기 20261215_215224 원인: 롤러가 안 간 595·615 점을 버리면 목표가 낮아진다."""
    lanes = {y: [(float(x), ground(x, y) + SLEEVE) for x in range(396, 571)] for y in (-22.0, 0.0, 22.0)}
    H, _, ends, _ = Q.make_map(lanes, [(x, ground(x, 0)) for x in XS], SLEEVE)
    assert {595.0, 615.0} <= {x for x, _ in ends}
    assert abs(H[P.iy(0), P.ix(605)] - 17.0) < 0.1
    with pytest.raises(ValueError):
        Q.make_map(lanes, [(380.0, 14.0)], SLEEVE)


def test_plan_keeps_sand_and_limits(planned):
    pl, c = planned
    pr = pl['predict']
    assert pr['sd'] < 0.7 * pr['sd0']
    assert pr['lost'] < 3.0                                       # cm³ (넘친 계획은 같은 모델에서 21.5)
    assert Q.wall_ok(pl['sweeps'], c)
    assert all(s['z'] >= pl['T'] - 0.51 for s in pl['sweeps'])     # 평균보다 깊게 파지 않음
    assert all(c['flat_end_x'] <= min(s['x0'], s['x1']) and max(s['x0'], s['x1']) <= c['flat_far_x'] for s in pl['sweeps'])
    for s in pl['y_sweeps']:
        assert s['z'] >= pl['T'] - P.CUT_BELOW - 0.01
        assert blade.Y_GAP <= blade.y_gap(blade.Y_CENTER + s['y0'], s['z']) < blade.Y_GAP + 0.3   # 시작은 벽에 붙음
    json.dumps([pl['sweeps'], pl['y_sweeps'], pl['info'], pr])


def test_drag_args_accepted(planned):
    from paving_flatten import drag_probe as dp
    pl, c = planned
    a = shlex.split(Q.drag_args(pl, dict(c, start_z=pl['start_z']), pause=True))
    kv = dict(v.split(':=', 1) for v in a if ':=' in v)
    g = lambda k: json.loads(kv[k])  # noqa: E731
    assert kv['pause_between'] == 'true'
    assert len(g('depths')) == len(g('starts_x')) == len(g('lengths')) == len(pl['sweeps'])
    if pl['y_sweeps']:
        q = list(zip(g('y_xc'), g('y_from'), g('y_to'), g('y_z')))
        assert dp.y_problem(q, pl['start_z'], 8.2, c['start_y']) is None


def test_too_high_pile_refused():
    lanes = {y: [(float(x), 26.0) for x in range(396, 571)] for y in (-22.0, 0.0, 22.0)}
    with pytest.raises(ValueError, match='너무 높음'):
        Q.plan(lanes, [(652.0, 25.0), (361.0, 25.0)], dict(PARAMS, flat_robust_iters=5))


def test_refine_limits_wall_pushes():
    sw = [dict(x0=500.0, x1=652.0, z=14.0) for _ in range(4)]
    G = P.ensemble(np.full((81, 305), 14.0))
    out, _ = Q.refine_x(G, sw, 14.0, PARAMS, iters=5)
    assert Q.wall_ok(out, PARAMS)


# ----- scraper_pick 흐름 (가짜 로봇) -----

def run_pick(monkeypatch, tmp_path, over, answers, drag_rc=0):
    """가짜 DSR 로 scraper_pick.main 실행 → (동작 기록, run.json)."""
    rec, pos = [], [572.0, -220.0, 77.5, 171.8, 179.02, 82.32]
    from paving_flatten import scraper_pick as sp

    class Node:
        def declare_parameter(self, k, v):
            return types.SimpleNamespace(value=over.get(k, v))

        def get_logger(self):
            return types.SimpleNamespace(info=lambda m: None, warning=lambda m: None, error=lambda m: None)

        def create_client(self, *a):
            return types.SimpleNamespace(wait_for_service=lambda timeout_sec: False)

        def destroy_node(self):
            pass
    dsr = types.ModuleType('DSR_ROBOT2')

    def movel(p, vel, acc, ref, mod):
        pos[:] = list(p)
        rec.append(('move', [round(v, 1) for v in sp.tf.tip_from_tcp(p, sp.tf.tip_d('scraper'))]))
        return 0
    for k, v in dict(movel=movel, wait=lambda t: None, get_current_posx=lambda ref: (list(pos), 0), check_motion=lambda: 0,
                     set_digital_output=lambda n, v: rec.append(('do', n, v)), get_tcp=lambda: 'GripperDA_v1',
                     get_tool=lambda: 'Tool Weight', DR_BASE=0, DR_MV_MOD_ABS=0).items():
        setattr(dsr, k, v)
    for n in ('movel', 'get_current_posx', 'set_digital_output', 'check_motion', 'get_current_tcp', 'get_current_tool'):
        setattr(dsr, '_ros2_' + n, types.SimpleNamespace(wait_for_service=lambda timeout_sec: True))
    common = types.ModuleType('DR_common2')
    common.posx = list
    monkeypatch.setitem(sys.modules, 'DSR_ROBOT2', dsr)
    monkeypatch.setitem(sys.modules, 'DR_common2', common)
    monkeypatch.setattr(sp.rclpy, 'init', lambda **k: None)
    monkeypatch.setattr(sp.rclpy, 'create_node', lambda *a, **k: Node())
    monkeypatch.setattr(sp.rclpy, 'ok', lambda: False)
    monkeypatch.setattr(sp.tf, 'check_pair', lambda pair, info: None)

    class Popen:
        def __init__(self, cmd):
            rec.append(('run', cmd[3], cmd))
            self.rc = 0
            if cmd[3] == 'surface_probe':
                n = sum(r[0] == 'run' and r[1] == 'surface_probe' for r in rec)
                write_surf(str(tmp_path / f'2099123{n}_000001_s04_surf'))
                pos[0] = 361.0
            else:
                os.makedirs(tmp_path / '20991231_000002_s04_drag')
                pos[0], pos[5] = 590.0, pos[5] - 90.0   # 90° 쓸기로 끝난 것처럼
                self.rc = drag_rc

        def wait(self, timeout=None):
            return self.rc
    monkeypatch.setattr(sp.subprocess, 'Popen', Popen)
    it = iter(answers)

    def ask(m=''):
        v = next(it)
        if v == '^C':
            raise KeyboardInterrupt
        return v
    monkeypatch.setattr('builtins.input', ask)
    monkeypatch.setattr(sys, 'argv', ['scraper_pick'])
    sp.main()
    d = [x for x in os.listdir(tmp_path) if x.endswith('_scr_flatten')][0]
    return rec, json.load(open(tmp_path / d / 'run.json')), tmp_path / d


@pytest.mark.parametrize('answers,drag_rc,swept', [([], 0, True), (['', ''], 0, True), (['', '^C'], 0, False), (['', ''], 1, True)])   # [] = Enter 없음 (기본)
def test_pick_flow(monkeypatch, tmp_path, answers, drag_rc, swept):
    over = dict(action='flatten', start_y=-118.5, flat_roll_dir=write_roll(str(tmp_path / 'r')), log_root=str(tmp_path), flat_robust_iters=60)
    if answers:
        over['interactive'] = True
    rec, run, d = run_pick(monkeypatch, tmp_path, over, answers, drag_rc)
    runs = [r[1] for r in rec if r[0] == 'run']
    assert runs == ['surface_probe'] + (['drag_probe'] if swept else []) + (['surface_probe'] if swept and drag_rc == 0 else [])   # 정상 쓸기 뒤에만 끝점 다시 재기
    assert run['result'] == 'ok' and (d / 'plan.png').exists() and run['flatten']['plan']['sweeps']
    assert [r for r in rec if r[0] == 'do'][-1] == ('do', PARAMS['open_do'], 1)                   # 언제나 반납
    mv = [r[1] for r in rec if r[0] == 'move']
    assert mv[-1][2] == PARAMS['travel_z']                                                        # 반납 뒤 높은 곳에서 끝남
    low = [(p, q) for p, q in zip(mv, mv[1:]) if p[:2] != q[:2] and max(p[2], q[2]) < PARAMS['travel_z'] and min(p[1], q[1]) < -160]
    assert not low                                                                                # 받침 쪽에서는 낮게 수평 이동하지 않음
    if swept:
        i = [k for k, r in enumerate(rec) if r[0] == 'run'][1]
        assert rec[i - 1][1][:3] == [620.0, -118.5, 21.2] and rec[i - 2][1][2] >= 26.2             # x 620, 높은 길로 이동 뒤 내림
        assert run['flatten']['drag_rc'] == drag_rc
    if swept and drag_rc == 0:
        f, i0 = run['flatten'], [k for k, r in enumerate(rec) if r[0] == 'run'][0]
        assert f['after_rc'] == 0 and f['surf_after_dir'] != f['surf_dir'] and f['after']['n'] == len(XS)
        assert [k for k, r in enumerate(rec) if r[0] == 'run'][-1] < [k for k, r in enumerate(rec) if r[0] == 'do'][-1]   # 반납 전에 잼
        j = [k for k, r in enumerate(rec) if r[0] == 'run'][-1]
        assert rec[j - 1][1][:3] == [620.0, -118.5, 26.2] and rec[j - 1][1][3:] == rec[i0 - 1][1][3:]   # 처음 잴 때와 같은 위치·자세


# ----- flatten_all 순서 -----

def fake_ros(monkeypatch, root, *, roll_stop='done', pick_result='ok', drag_rc=0, after_rc=0):
    calls = []

    class Popen:
        n = 0

        def __init__(self, cmd):
            kv = dict(c.split(':=', 1) for c in cmd if ':=' in c)
            calls.append(kv)
            Popen.n += 1
            s = f'2099010{Popen.n}_000000'
            os.makedirs(f'{root}/{s}_scr_flatten')
            res = dict(result=pick_result)
            if kv['tool'] == 'roller':
                write_roll(f'{root}/{s}_s05_roll', (lambda x, y: 14.0) if Popen.n > 1 else ground, roll_stop)
            else:
                res['flatten'] = dict(plan=dict(predict=dict(sd=0.5)), drag_dir='d', drag_rc=drag_rc, after_rc=after_rc,
                                      surf_dir=write_surf(f'{root}/{s}_b_s04_surf'), surf_after_dir=write_surf(f'{root}/{s}_c_s04_surf'))
            json.dump(res, open(f'{root}/{s}_scr_flatten/run.json', 'w'))

        def wait(self):
            return 0
    monkeypatch.setattr(fa.subprocess, 'Popen', Popen)
    return calls


def summary(root):
    d = [x for x in os.listdir(root) if x.endswith('_s06_all')][0]
    return json.load(open(f'{root}/{d}/summary.json')), json.load(open(f'{root}/{d}/run.json'))['result']


def test_all_ok(monkeypatch, tmp_path):
    calls = fake_ros(monkeypatch, tmp_path)
    assert fa.main(['--log-root', str(tmp_path), '--step']) == 0
    assert [c['tool'] for c in calls] == ['roller', 'scraper', 'roller']
    assert all('vel:=2.5' in fa.ROLL_ARGS and 'press_n:=2.0' in fa.ROLL_ARGS and c['roll_args'].startswith('-p mode') for c in calls[::2])
    assert calls[1]['flat_roll_dir'].endswith('_s05_roll') and calls[1]['flat_pause'] == 'true'
    s, r = summary(tmp_path)
    assert r == 'ok' and s['compare']['after']['sd'] == 0 < s['compare']['before']['sd']
    m = s['compare_map']   # 끝점까지 합친 비교: 롤러가 못 가는 끝점 6곳 모두, 끝이 안 평평하면 전체 σ 에 나타남
    assert len(m['ends']) == 6 and m['after']['sd'] > 0 and calls[1]['flat_after'] == 'true'


@pytest.mark.parametrize('kw,n', [(dict(roll_stop='force'), 1), (dict(pick_result='user_stop_returned'), 1), (dict(drag_rc=1), 2), (dict(after_rc=1), 2)])
def test_all_stops_after_failure(monkeypatch, tmp_path, kw, n):
    calls = fake_ros(monkeypatch, tmp_path, **kw)
    assert fa.main(['--log-root', str(tmp_path)]) == 1
    assert len(calls) == n and summary(tmp_path)[1].startswith('error')


def test_all_reuses_logs(monkeypatch, tmp_path):
    calls = fake_ros(monkeypatch, tmp_path)
    r = write_roll(str(tmp_path / 'old_s05_roll'))
    assert fa.main(['--log-root', str(tmp_path), '--roll', r, '--no-after']) == 0
    assert [c['tool'] for c in calls] == ['scraper'] and calls[0]['flat_roll_dir'] == r and calls[0]['flat_after'] == 'false'
