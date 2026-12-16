import json

from paving_flatten import flatten_steps as fs
from paving_flatten.params import PARAMS


def surf_dir(tmp_path):
    xs = [float(x) for x in PARAMS['flat_xs']]
    pts = [dict(x=x, z_contact=(14.0 if 560 <= x <= 620 else 9.0 if 420 <= x <= 480 else 11.0)) for x in xs]
    pts[3] = dict(x=xs[3], z_contact=None, stop_reason='floor')        # 빈 곳 → floor_z + 1
    pts[5] = dict(x=xs[5], z_contact=None, stop_reason='force')        # 측정 실패 → 뺌
    (tmp_path / 'summary.json').write_text(json.dumps(dict(points=pts)))
    (tmp_path / 'run.json').write_text(json.dumps(dict(config=dict(floor_z=6.2))))
    return str(tmp_path)


def test_summarize_surface_empty_and_failed_points(tmp_path):
    s = fs.summarize_surface(surf_dir(tmp_path), 6.2)
    assert s['z'][3] == 7.2 and s['z'][5] is None and s['n'] == len(PARAMS['flat_xs']) - 1


def test_make_plan_drag_args_match_sweeps(tmp_path):
    p = dict(PARAMS, flat_planner='ot', flat_end_extra_mm=0.0)
    pl = fs.make_plan(surf_dir(tmp_path), p)
    sw = pl['sweeps']
    assert sw and pl['T_plan'] == pl['T']
    depths = [round(p['start_z'] - s['z'], 3) for s in sw]
    assert f'-p depths:="{depths}"' in pl['drag_args']
    assert f'-p starts_x:="{[s["x0"] for s in sw]}"' in pl['drag_args']
    lines = fs.approval_lines(pl, 'd')
    n_fin = sum(s['label'].startswith('finish') for s in sw)
    assert n_fin == p['flat_finish_n'] and any('기본쓸기(마무리 왕복) 2번' in x for x in lines)
    assert len(lines) == len(sw) + 7   # 머리 3 + 계획쓸기·기본쓸기 제목 2 + 양 끝 안내 1 + live_view 1
    before = fs.summarize_surface(surf_dir(tmp_path), 6.2)
    assert fs.plan_lines(pl, before, p)[0].startswith('[scr] 예상 결과')
    e = pl['predict']['ens']   # 12가지 가정 범위: 평균 ≤ 가장 나쁜, 승인 전 출력 둘째 줄
    assert 0 <= e['sd_mean'] <= e['sd_worst'] and fs.plan_lines(pl, before, p)[1].startswith('[scr] 예상 범위')


def test_drag_args_go_1mm_closer_only_at_ends():
    from paving_flatten.flatten_steps import to_drag_args
    from paving_flatten.params import PARAMS
    sw = [dict(x0=652.0, x1=362.0, z=15.0, label='a'), dict(x0=362.0, x1=500.0, z=15.0, label='b'), dict(x0=600.0, x1=652.0, z=15.0, label='c'),
          dict(x0=600.0, x1=500.0, z=15.0, label='d')]
    a = to_drag_args(sw, PARAMS)
    assert '-p starts_x:="[653.0, 361.0, 600.0, 600.0]"' in a
    assert '-p lengths:="[292.0, -139.0, -53.0, 100.0]"' in a
