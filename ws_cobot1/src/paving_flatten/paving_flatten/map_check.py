"""작업맵 XY 위치 확인 (2026-12-13, 사용자: "z 축은 TCP 때문에 잘못되더라도 위치는 맞아야").

빈 그리퍼로 작업맵(main 93def59, docs/parts/system/작업맵/AI_절대좌표.json)의 기준점 위에 차례로 멈춘다.
z 는 보지 않는다(공중 hover_z). 점마다 실제 표지와 그리퍼 끝(TCP)의 XY 차이를 기록한다.
  Enter        맞음 (차이 0)
  dx dy        실제 표지 − 그리퍼 끝, mm (+X = 로봇 정면 먼 쪽, +Y = 로봇 왼쪽). 예: "-7.5 0"
  j            펜던트로 그리퍼 끝을 표지 위로 조그해 맞춘 뒤(수동 → 다시 자동) Enter → 실제 자세 − 명령 자세를 차이로 기록
  s / q        건너뜀 / 끝
끝나면 2D 강체 맞춤(평행이동 tx·ty + 회전 θ)으로 "맵 → 실제" 어긋남을 낸다.

점 묶음 (groups):
  board     레고판 모서리 near_right (330, −175), 오른쪽 변 가운데 (522.5, −175)
  studs     도로 스터드 C17R3·C17R20·C8R3·C8R20·C12R12 (자갈이 없어 보이는 곳)
  sidewalk  인도 벽 안쪽 면: 가까운 벽 x 362.1, 먼 벽 x 666.9, 오른쪽 벽 y −159.0, 왼쪽 벽 y −78.8
            (가까운 벽은 2026-12-13 실측으로 x 354.6 추정 → 맵 −7.5)
  docks     롤러 받침 (517, −203), 스크래퍼 받침 (582, −222) (X480 정정본, main f1aef7d) — 받침을 맵대로 놓았는지 확인. 높이 dock_hover_z
로그: logs/flatten/<시각>_s00_mapchk/ (points.csv, summary.json, events.log)

ros2 run paving_flatten map_check --ros-args -p groups:="[board, studs, sidewalk]"
"""
import csv
import json
import math
import os
import sys
import time

MAP_DEFAULT = '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/docs/parts/system/작업맵/AI_절대좌표.json'
STUDS = ['C17R3', 'C17R20', 'C8R3', 'C8R20', 'C12R12']


def map_points(m, groups):
    """[{name, group, x, y, kind}] — kind: corner / stud / wall_x (x 면) / wall_y (y 면) / dock."""
    ref, walls, studs = m['reference_points_xy_mm'], {w['id']: w['bounds_mm'] for w in m['wall_regions']}, m['stud_centers_xy_mm']
    y_mid = (walls['W09']['y_max'] + walls['W08']['y_min']) / 2
    pts = {
        'board': [('near_right', *ref['near_right'], 'corner'), ('right_edge_center', *ref['right_edge_center'], 'edge')],
        'studs': [(n, *studs[n], 'stud') for n in STUDS],
        'sidewalk': [('near_wall_W07', walls['W09']['x_min'], y_mid, 'wall_x'),
                     ('far_wall_W10', walls['W10']['x_min'], (walls['W10']['y_min'] + walls['W10']['y_max']) / 2, 'wall_x'),
                     ('right_wall_W09', (walls['W09']['x_min'] + walls['W09']['x_max']) / 2, walls['W09']['y_max'], 'wall_y'),
                     ('left_wall_W08', (walls['W08']['x_min'] + walls['W08']['x_max']) / 2, walls['W08']['y_min'], 'wall_y')],
        'docks': [(f'dock_{k}', *m['tool_docks'][k]['center_xy_mm'], 'dock') for k in ('roller', 'scraper')],
    }
    return [dict(name=n, group=g, x=round(float(x), 3), y=round(float(y), 3), kind=k) for g in groups for n, x, y, k in pts[g]]


def parse_answer(s):
    """입력 → ('ok', 0, 0) / ('typed', dx, dy) / ('jog',) / ('skip',) / ('quit',) / None (잘못된 입력)."""
    s = s.strip().lower()
    if s == '':
        return ('ok', 0.0, 0.0)
    if s in ('j', 's', 'q'):
        return {'j': ('jog',), 's': ('skip',), 'q': ('quit',)}[s]
    try:
        dx, dy = (float(v) for v in s.replace(',', ' ').split())
        return ('typed', dx, dy)
    except ValueError:
        return None


def fit_rigid(rows):
    """실제 − 맵 차이로 평행이동 (tx, ty) 와 작은 회전 θ (맵 점들의 중심 기준) 를 최소제곱으로.
    벽 면처럼 한 성분만 의미 있는 점은 그 성분만 쓴다 (dx 또는 dy 가 None). 반환 None 또는 dict."""
    eq = []   # (식 종류, 맵 점, 값): dx ≈ tx − θ·(y − cy), dy ≈ ty + θ·(x − cx)
    for w in rows:
        if w.get('dx') is not None:
            eq.append(('x', w['x'], w['y'], w['dx']))
        if w.get('dy') is not None:
            eq.append(('y', w['x'], w['y'], w['dy']))
    if not eq:
        return None
    used = {(x, y) for _, x, y, _ in eq}
    cx, cy = sum(x for x, _ in used) / len(used), sum(y for _, y in used) / len(used)
    nx, ny = sum(k == 'x' for k, *_ in eq), sum(k == 'y' for k, *_ in eq)
    rot = nx >= 1 and ny >= 1 and len(eq) >= 3
    # 정규방정식 (미지수 tx, ty, θ). 회전을 못 구하면 θ = 0 으로 평행이동만.
    A = [[0.0] * 3 for _ in range(3)]
    bvec = [0.0] * 3
    for k, x, y, v in eq:
        row = [1.0, 0.0, -(y - cy)] if k == 'x' else [0.0, 1.0, (x - cx)]
        if not rot:
            row[2] = 0.0
        for i in range(3):
            bvec[i] += row[i] * v
            for j in range(3):
                A[i][j] += row[i] * row[j]
    for i, cnt in ((0, nx), (1, ny), (2, 1 if rot else 0)):
        if cnt == 0:
            A[i][i], bvec[i] = 1.0, 0.0
    sol = _solve3(A, bvec)
    tx, ty, th = sol
    res = [v - ((tx - th * (y - cy)) if k == 'x' else (ty + th * (x - cx))) for k, x, y, v in eq]
    return dict(tx=round(tx, 2), ty=round(ty, 2), theta_deg=round(math.degrees(th), 3) if rot else None,
                center=(round(cx, 1), round(cy, 1)), rms_after=round((sum(e * e for e in res) / len(res)) ** 0.5, 2),
                n_eq=len(eq), n_x=nx, n_y=ny)


def _solve3(A, b):
    M = [A[i][:] + [b[i]] for i in range(3)]
    for i in range(3):
        piv = max(range(i, 3), key=lambda r: abs(M[r][i]))
        M[i], M[piv] = M[piv], M[i]
        if abs(M[i][i]) < 1e-12:
            continue
        for r in range(3):
            if r != i:
                f = M[r][i] / M[i][i]
                M[r] = [a - f * c for a, c in zip(M[r], M[i])]
    return [M[i][3] / M[i][i] if abs(M[i][i]) > 1e-12 else 0.0 for i in range(3)]


def main(args=None):
    import rclpy
    from rclpy.node import Node
    from rclpy.signals import SignalHandlerOptions
    from paving_flatten import core
    from paving_flatten.robot import RealRobot
    from paving_flatten.run_log import RunLog
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    pn = Node('flatten_map_check')
    p = lambda n, v: pn.declare_parameter(n, v).value  # noqa: E731
    c = dict(map_path=os.path.expanduser(p('map_path', MAP_DEFAULT)), groups=list(p('groups', ['board', 'studs', 'sidewalk'])),
             travel_z=float(p('travel_z', 140.0)), hover_z=float(p('hover_z', 40.0)), dock_hover_z=float(p('dock_hover_z', 140.0)),
             vel=float(p('vel', 80.0)), down_vel=float(p('down_vel', 20.0)),
             tool_name=p('tool_name', 'Tool Weight'), tcp_name=p('tcp_name', 'GripperDA_v1'))
    log_root = os.path.expanduser(p('log_root', '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten'))
    cfg = core.load_config(p('config', '') or None)
    with open(c['map_path'], encoding='utf-8') as f:
        m = json.load(f)
    pts = map_points(m, c['groups'])
    log = RunLog(log_root, 's00', 'mapchk', 'MAP-XY-01', ' '.join(sys.argv), dict(c, n_points=len(pts)))
    print(f'[map] 로그 폴더: {log.dir}  점 {len(pts)}개 {c["groups"]}')
    r = RealRobot(cfg['srv_prefix'])
    rows, result, start = [], 'error', None
    say = lambda msg: (print(msg), log.event('INFO', msg))  # noqa: E731
    try:
        missing = r.wait()
        if missing:
            raise RuntimeError(f'서비스 없음: {missing}')
        bad = r.check_tool_tcp(c['tool_name'], c['tcp_name'])
        if bad:
            raise RuntimeError(bad + ' (빈 그리퍼로 확인)')
        start = r.get_pose()
        rot = start[3:]
        log.set_info(start_pose=start)
        input(f'[map] 빈 그리퍼, 다문 상태로 시작합니다. 이동 높이 z {c["travel_z"]:.0f}. 주변 확인 후 Enter (Ctrl+C 취소) ')
        r.move_line([*start[:2], max(start[2], c['travel_z']), *rot], c['vel'], 60.0)
        for i, q in enumerate(pts, 1):
            hz = c['dock_hover_z'] if q['kind'] == 'dock' else c['hover_z']
            cmd = [q['x'], q['y'], hz, *rot]
            row = dict(q, hover_z=hz, dx=None, dy=None, method='', note='')
            try:
                r.move_line([q['x'], q['y'], c['travel_z'], *rot], c['vel'], 60.0)
                r.move_line(cmd, c['down_vel'], 40.0)
            except Exception as e:  # noqa: BLE001  닿지 못하는 점은 건너뜀
                row.update(method='unreachable', note=repr(e))
                rows.append(row)
                say(f'[map] {i}/{len(pts)} {q["name"]}: 이동 실패 → 건너뜀 ({e})')
                continue
            pose = r.get_pose()
            row.update(pose_x=round(pose[0], 2), pose_y=round(pose[1], 2))
            hint = {'stud': '스터드 중심', 'corner': '판 모서리', 'edge': '판 오른쪽 변', 'wall_x': '벽 안쪽 면 (x)',
                    'wall_y': '벽 안쪽 면 (y)', 'dock': '받침 중심'}[q['kind']]
            while True:
                a = parse_answer(input(f'[map] {i}/{len(pts)} {q["name"]} 맵 ({q["x"]:.1f}, {q["y"]:.1f}) → {hint}. '
                                       'Enter 맞음 / "dx dy" / j 조그 / s 건너뜀 / q 끝: '))
                if a is not None:
                    break
                print('[map] 입력 예: Enter, "-7.5 0", j, s, q')
            if a[0] == 'quit':
                rows.append(dict(row, method='quit'))
                break
            if a[0] == 'skip':
                row['method'] = 'skip'
            elif a[0] == 'jog':
                input('[map] 펜던트 수동 모드로 그리퍼 끝을 표지 위에 맞추고, 자동 모드로 되돌린 뒤 Enter ')
                time.sleep(1.0)
                pj = r.get_pose()
                row.update(method='jog', dx=round(pj[0] - pose[0], 2), dy=round(pj[1] - pose[1], 2))
            else:
                row.update(method=a[0], dx=a[1], dy=a[2])
            if q['kind'] in ('wall_x',) and row['dx'] is not None:   # x 면: 벽을 따라가는 y 차이는 의미 없음
                row['dy'] = None
            if q['kind'] in ('wall_y', 'edge') and row['dy'] is not None:
                row['dx'] = None
            rows.append(row)
            say(f"[map] {q['name']}: {row['method']} dx {row['dx']} dy {row['dy']}")
            r.move_line([*r.get_pose()[:2], c['travel_z'], *rot], c['down_vel'], 40.0)
        r.move_line([*start[:2], max(start[2], c['travel_z']), *rot], c['vel'], 60.0)
        result = 'ok'
    except KeyboardInterrupt:
        result = 'user_stop'
        try:
            r.stop(1)
        except Exception:  # noqa: BLE001
            pass
    except Exception as e:  # noqa: BLE001
        result = f'error: {e}'
        print(f'[map] 오류: {e}')
    finally:
        fit = fit_rigid(rows)
        groups = {}
        for g in {w['group'] for w in rows}:
            ex = [w['dx'] for w in rows if w['group'] == g and w.get('dx') is not None]
            ey = [w['dy'] for w in rows if w['group'] == g and w.get('dy') is not None]
            groups[g] = dict(n_dx=len(ex), dx=round(sum(ex) / len(ex), 2) if ex else None,
                             n_dy=len(ey), dy=round(sum(ey) / len(ey), 2) if ey else None)
        if rows:
            keys = ['name', 'group', 'kind', 'x', 'y', 'hover_z', 'pose_x', 'pose_y', 'method', 'dx', 'dy', 'note']
            with open(os.path.join(log.dir, 'points.csv'), 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, fieldnames=keys, extrasaction='ignore')
                w.writeheader()
                w.writerows(rows)
        log.finish(result, dict(points=rows, groups=groups, fit=fit))
        print(f'[map] 묶음별 평균 차이 (실제 − 맵, mm): {groups}')
        if fit:
            th = '구하지 못함' if fit['theta_deg'] is None else f"{fit['theta_deg']:+.3f}°"
            print(f"[map] 강체 맞춤: 평행이동 ({fit['tx']:+.2f}, {fit['ty']:+.2f}) mm, 회전 {th}, "
                  f"맞춘 뒤 남는 RMS {fit['rms_after']:.2f} mm (식 {fit['n_eq']}개: x {fit['n_x']}, y {fit['n_y']})")
        print(f'[map] 결과={result} 로그: {log.dir}')
        r.close()
        pn.destroy_node()
        rclpy.try_shutdown()
    return 0 if result == 'ok' else 1


if __name__ == '__main__':
    raise SystemExit(main())
