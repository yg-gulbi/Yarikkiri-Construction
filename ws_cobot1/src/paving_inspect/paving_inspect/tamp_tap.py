"""다짐판 두드리기 평탄화 시험 노드 (tamp_tap, 12-15). 시험용: 안 되면 이 파일과 config/tamp_tap.yaml 을 통째로 지운다.

tamp_flat(힘 제어 누르기, 통합 시험용)은 건드리지 않고, 다짐판 집기·반납·자리 계산·CSV 는 tamp_flat 것을 그대로 가져다 쓴다.
tamp_flat 의 tap 방식과 다른 점 (12-15 실기: 힘이 55 N 넘으면 로봇 정지가 잦았고, 40~45 N 에서는 없었음):
- 치는 깊이·강성을 줄여 최대 힘을 45 N 안쪽으로 (yaml tap.depth_mm, stiffness)
- 상한(max_force_n)을 넘어도 정지 명령(move_stop, QSTOP)을 보내지 않음: 그 타격은 내리기가 끝날 때까지 기다린 뒤 올라감
  (예전 tap 은 상한 초과 → QSTOP 직후 멈춘 적이 많았음). 전체 중단(abort_force_n)만 정지 명령을 보냄
- 타격마다 걸린 시간·최대 힘 로그, 이동 실패(move_fail)면 더 움직이지 않음
"""
import os
import time

from paving_common.robot_io import TapResult, tap_targets
from paving_inspect.tamp_flat import (TampAbort, parse_areas, pick_plate, place_plate, spot_xs,
                                      write_csv)


def tap_soft(robot, x, y, z_top, orient, t, z_min=None, log=None):
    """(x, y) 닿은 높이 z_top 을 다짐판으로 t['count'] 번 친다. 정지 명령 없는 두드리기.
    로봇 객체에 dr 이 없으면(가짜 로봇) robot.tap_down 을 그대로 쓴다."""
    if not hasattr(robot, 'dr'):
        return robot.tap_down(x, y, z_top, orient, t, z_min)
    info = log.info if log else (lambda m: None)
    z_up, z_down = tap_targets(z_top, t, z_min)
    up, down = [x, y, z_up, *orient], [x, y, z_down, *orient]
    if robot.ws.check(up) or robot.ws.check(down):
        info(f'두드리기 거부 (SR-S06): ({x:.1f}, {y:.1f}) z {z_up:.1f}↔{z_down:.1f}')
        return TapResult(False, reason='invalid_target')
    dr = robot.dr
    vel, acc = t.get('vel', 40.0), t.get('acc', t.get('vel', 40.0))
    limit, abort = t.get('max_force_n', 45.0), t.get('abort_force_n', 60.0)
    poll = float(t.get('poll_s', 0.02))
    n = int(t.get('count', 5))
    info(f'두드리기 시작 ({x:.1f}, {y:.1f}) z {z_up:.2f}↔{z_down:.2f}, {n}회, {vel} mm/s, '
         f'상한 {limit} N(정지 명령 없음) / 전체 중단 {abort} N, 확인 간격 {poll * 1000:.0f} ms')
    robot.movel(up, t.get('approach_vel', 30), t.get('approach_acc', 30))
    dr.set_ref_coord(dr.DR_BASE)
    dr.task_compliance_ctrl(t.get('stiffness', [3000, 3000, 6000, 200, 200, 200]))
    res = TapResult(True)
    try:
        time.sleep(t.get('settle_s', 0.3))
        f0 = dr.get_tool_force(dr.DR_BASE)[2]
        for k in range(1, n + 1):
            t0, peak, note = time.monotonic(), 0.0, ''
            ret = dr.amovel(robot.posx(*down), vel=vel, acc=acc, ref=dr.DR_BASE, mod=dr.DR_MV_MOD_ABS)
            if ret not in (0, None):
                res.ok, res.reason = False, f'move_fail(tap {k} 내리기 ret={ret})'
                break
            t_end = t0 + abs(z_up - z_down) / vel + 3.0
            while time.monotonic() < t_end:
                df = abs(dr.get_tool_force(dr.DR_BASE)[2] - f0)
                peak = max(peak, df)
                if df > abort:
                    robot._move_stop()
                    res.ok, res.reason, note = False, 'abort_force', ' 전체 중단'
                    break
                if df > limit and not note:
                    res.over_force += 1     # 정지 명령 없이 기록만, 내리기가 끝날 때까지 기다림
                    note = ' 상한 초과'
                st = dr.check_motion()
                if st == 0:
                    break
                if st is None or st < 0:
                    res.ok, res.reason = False, f'move_fail(tap {k} 동작 확인 실패 {st})'
                    break
                time.sleep(poll)
            res.peak_force = max(res.peak_force, peak)
            if not res.ok and res.reason.startswith('move_fail'):
                break
            res.taps = k
            ret = dr.movel(robot.posx(*up), vel=vel, acc=acc, ref=dr.DR_BASE, mod=dr.DR_MV_MOD_ABS)
            info(f'  타격 {k}/{n}: {time.monotonic() - t0:.2f} s, 최대 {peak:.1f} N{note}')
            if ret not in (0, None):
                res.ok, res.reason = False, f'move_fail(tap {k} 올리기 ret={ret})'
                break
            if not res.ok:
                break
    except Exception as e:
        try:
            robot._move_stop()
        except Exception:
            pass
        res = TapResult(False, res.taps, res.peak_force, f'error: {e}', res.over_force)
    finally:
        time.sleep(0.3)
        dr.release_compliance_ctrl()
    info(f'두드리기 결과: {res}')
    if res.reason.startswith('move_fail'):
        return res
    robot.movel(up, t.get('approach_vel', 30), t.get('approach_acc', 30))
    return res


def run_tamp_tap(robot, cfg, areas, dry_run=False, log=None, rows=None):
    """다짐판 두드리기 평탄화 한 번 (순서는 tamp_flat 과 같음: 집기 → 자리마다 측정·두드리기·재측정 → 반납)."""
    info = log.info if log else (lambda m: None)
    rows = [] if rows is None else rows
    tm, pr, tp = cfg['tamper'], cfg['probe'], cfg['tap']
    off = float(tm['plate_offset_mm'])
    orient = list(tm.get('orient') or [0, 180, 0])
    xs = spot_xs(cfg['wall_x'], cfg.get('wall_margin_mm', 3.0), cfg.get('step_mm', 57.0))
    bed = float(cfg['bed_z'])
    travel = float(cfg['travel_z']) + off
    z_start = bed + cfg.get('probe_above_mm', 25.0) + off
    z_limit = bed - cfg.get('probe_below_mm', 10.0) + off
    z_high = bed + cfg.get('max_contact_above_mm', 20.0)
    mv, ma = pr.get('approach_vel', 30), pr.get('approach_acc', 30)
    info(f'다짐판 두드리기 시험: 인도 {areas}, 자리 X {xs}, 판 바닥 측정 {z_start - off:.1f}→{z_limit - off:.1f}'
         + (', 위치 확인만(dry_run)' if dry_run else ''))

    pick_plate(robot, tm, travel)
    robot_stopped = False
    try:
        for area in areas:
            y = float(cfg['areas'][area]['y'])
            for i, x in enumerate(xs, 1):
                row = {'area': area, 'spot': i, 'x': x, 'y': y, 'method': 'tap_soft'}
                rows.append(row)
                robot.movel([x, y, travel, *orient], mv, ma)
                if dry_run:
                    row['reason'] = 'dry_run'
                    continue
                r = robot.probe_z(x, y, z_start, z_limit, orient, pr)
                if not r.ok:
                    row['reason'] = f'no_contact:{r.reason}'
                    info(f'{area} {i}번 자리 ({x:.1f}, {y:.1f}): 바닥이 안 닿음({r.reason}) → 건너뜀')
                    robot.movel([x, y, travel, *orient], mv, ma)
                    continue
                before = r.z - off
                row['z_before'] = round(before, 3)
                if before > z_high:
                    row['reason'] = 'too_high'
                    robot.movel([x, y, travel, *orient], mv, ma)
                    raise TampAbort(f'{area} {i}번 자리 판 바닥 {before:.1f} 에서 닿음 (> {z_high:.1f}): '
                                    f'벽이나 물체에 걸린 것으로 보고 중단')
                tr = tap_soft(robot, x, y, r.z, orient, tp, z_limit, log)
                row.update(taps=tr.taps, peak_force_n=round(tr.peak_force, 2),
                           over_force=getattr(tr, 'over_force', 0), reason=tr.reason)
                if not tr.ok:
                    robot_stopped = tr.reason.startswith('move_fail')
                    if robot_stopped:
                        raise TampAbort(f'{area} {i}번 자리 두드리는 중 로봇 정지: {tr.reason}. 펜던트 알람 확인, '
                                        f'다짐판을 쥔 채 홈 안에 있음 → Z 로만 먼저 올린 뒤 거치대에 손으로 반납')
                    robot.movel([x, y, travel, *orient], mv, ma)
                    raise TampAbort(f'{area} {i}번 자리 두드리기 중단: {tr.reason} (최대 {tr.peak_force:.1f} N)')
                if cfg.get('re_measure', True):
                    r2 = robot.probe_z(x, y, z_start, z_limit, orient, pr)
                    if r2.ok:
                        row['z_after'] = round(r2.z - off, 3)
                        row['settle_mm'] = round(before - (r2.z - off), 3)
                info(f"{area} {i}번 자리: 판 바닥 {before:.2f} → {row.get('z_after', '재측정 실패')}, "
                     f"{tr.taps}번 침, 최대 {tr.peak_force:.1f} N, 상한 초과 {row['over_force']}번")
                robot.movel([x, y, travel, *orient], mv, ma)
    finally:
        if not robot_stopped:
            place_plate(robot, tm, travel)
    return rows


def main(args=None):
    import rclpy
    import yaml
    from ament_index_python.packages import get_package_share_directory
    from paving_common.geometry import Workspace
    from paving_common.robot_io import RobotIO

    rclpy.init(args=args)
    tmp = rclpy.create_node('tamp_tap_param')
    default_cfg = os.path.join(get_package_share_directory('paving_inspect'), 'config', 'tamp_tap.yaml')
    cfg_path = tmp.declare_parameter('config', default_cfg).value
    area = str(tmp.declare_parameter('area', 'upper').value)
    dry_run = bool(tmp.declare_parameter('dry_run', False).value)
    tmp.destroy_node()

    with open(cfg_path, encoding='utf-8') as f:
        cfg = yaml.safe_load(f)
    node = rclpy.create_node('tamp_tap', namespace=cfg['robot']['id'])
    log = node.get_logger()
    log.info(f'설정 파일: {cfg_path}, 인도: {area}, dry_run: {dry_run}')
    rows = []
    try:
        areas = parse_areas(area, cfg['areas'])
        ws = Workspace(**{k: (tuple(v) if isinstance(v, list) else v) for k, v in cfg['workspace'].items()})
        robot = RobotIO(node, ws, cfg['robot']['id'], cfg['robot']['model'])
        r = cfg['robot']
        robot.setup(r.get('tool_name', ''), r.get('tcp_name', ''), r.get('set_autonomous', True))
        robot.ensure_tcp(r.get('tcp_name', ''))
        home = (r.get('home_j', [0, 0, 90, 0, 90, 0]), r.get('home_vel', 30), r.get('home_acc', 30))
        robot.movej(*home)
        run_tamp_tap(robot, cfg, areas, dry_run, log, rows)
        robot.movej(*home)
        log.info('다짐판 두드리기 시험 끝')
    except KeyboardInterrupt:
        log.warn('Ctrl+C: 중단. 다짐판을 쥐고 있을 수 있으니 펜던트에서 확인 후 손으로 거치대에 반납')
    except Exception as e:
        log.error(f'다짐판 두드리기 중단: {e}')
    finally:
        if rows:
            log.info(f"결과 기록 {write_csv(rows, cfg.get('log_dir', '~/c1_logs/tamp_tap'))}")
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
