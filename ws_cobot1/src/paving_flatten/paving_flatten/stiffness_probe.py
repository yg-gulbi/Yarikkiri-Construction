"""3단계 EXP-F06-07: 스크래퍼 탄성(강성) 자동 측정. 로봇을 움직인다.

움직임 (자세는 시작 자세 그대로, 베이스 기준 한 축으로만 평행 이동):
  0. 시작 위치 = 실행할 때의 현재 위치. 날 끝을 고정물(또는 바닥)에서 약 1 mm 떨어뜨려 두고 실행한다.
  1. 5초 카운트다운 (Ctrl+C 로 취소)
  2. 3초 정지 기준값
  3. axis 방향(dir)으로 step_mm 씩 이동 → settle_s 기다림 → hold_s 동안 평균 기록  … 반복
  4. 멈추는 조건 (먼저 오는 것): 힘 ≥ force_max_n · 닿은 뒤 post_contact_mm 이동 · 전체 max_travel_mm 이동
     이동 중에도 힘이 force_max_n + 3 을 넘으면 즉시 QSTOP
  5. 시작 위치로 천천히 돌아와 3초 기록 (기준값으로 돌아오는지 = 날이 테이프 안에서 밀렸는지)

ros2 run paving_flatten stiffness_probe --ros-args -p axis:=x -p test_id:=EXP-F06-07-x
ros2 run paving_flatten stiffness_probe --ros-args -p axis:=z -p force_max_n:=15.0 -p test_id:=EXP-F06-07-z
"""
import os
import sys
import time

import rclpy

from paving_flatten import core
from paving_flatten.run_log import RunLog

AX = {'x': 0, 'y': 1, 'z': 2}
FT = ['fx', 'fy', 'fz', 'mx', 'my', 'mz']
POSE = ['x', 'y', 'z', 'rx', 'ry', 'rz']


def fit_stiffness(points, contact_n):
    """points: [{'travel', 'force'}] (force = 이동을 막는 힘, 기준값 뺀 값, +).

    닿은 점 = force 가 contact_n 을 처음 넘은 점. 그 점과 이후 점으로 직선 맞춤 → k (N/mm).
    """
    idx = next((i for i, p in enumerate(points) if p['force'] > contact_n), None)
    if idx is None:
        return {'contact': False}
    pts = points[idx:]
    out = {'contact': True, 'contact_travel_mm': points[idx]['travel'], 'points_after_contact': len(pts)}
    if len(pts) < 2:
        return out
    xs = [p['travel'] for p in pts]
    ys = [p['force'] for p in pts]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den <= 0:
        return out
    k = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    res = [y - (my + k * (x - mx)) for x, y in zip(xs, ys)]
    out.update(k_n_per_mm=k, fit_rms_n=(sum(r * r for r in res) / len(res)) ** 0.5,
               deflection_at_3n_mm=(3.0 / k) if k > 0 else None)
    return out


def main(args=None):
    rclpy.init(args=args)
    from rclpy.node import Node
    pnode = Node('flatten_stiffness_probe')
    p = pnode.declare_parameter
    axis = p('axis', 'x').value
    direction = int(p('direction', -1).value)          # x: −X(로봇 쪽 고정물로), z: −Z(아래로)
    step = float(p('step_mm', 0.5).value)
    settle = float(p('settle_s', 1.0).value)
    hold = float(p('hold_s', 2.0).value)
    fmax = float(p('force_max_n', 10.0).value)
    post_max = float(p('post_contact_mm', 4.0).value)
    travel_max = float(p('max_travel_mm', 12.0).value)
    contact_n = float(p('contact_n', 1.5).value)   # 닿지 않고 움직이기만 해도 ~0.7 N 변함 (2026-12-12)
    vel = float(p('vel_mm_s', 2.0).value)
    sign = float(p('force_sign', 1.0).value)            # 3단계 확정: 읽은 값 = 가해진 힘
    test_id = p('test_id', f'EXP-F06-07-{axis}').value
    prefix = p('srv_prefix', '/dsr01/dsr_controller2').value
    log_root = os.path.expanduser(p('log_root', '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten').value)
    if axis not in AX or direction not in (-1, 1) or step <= 0 or step > 1.0 or travel_max > 15:
        print('[stiffness] 잘못된 설정 (axis x|y|z, direction ±1, 0 < step ≤ 1, max_travel ≤ 15)')
        return
    ai = AX[axis]
    cfg = dict(axis=axis, direction=direction, step_mm=step, settle_s=settle, hold_s=hold, force_max_n=fmax,
               post_contact_mm=post_max, max_travel_mm=travel_max, contact_n=contact_n, vel_mm_s=vel,
               force_sign=sign, prefix=prefix, environment='real (로봇이 움직임)')
    log = RunLog(log_root, 's03', f'stiff_{axis}', test_id, ' '.join(sys.argv), cfg)
    log.open_samples(['t', 'phase', 'step', *[f'tcp_{a}' for a in POSE], *[f'ext_{a}' for a in FT], 'resist'])
    print(f'[stiffness] 로그 폴더: {log.dir}')
    from paving_flatten.robot import RealRobot
    from paving_flatten import tool_frame as tf
    r = tf.TipRobot(RealRobot(prefix), 'scraper')   # 자세 = V5 날 끝 (GripperDA_v1 − 4.7, 툴·TCP 는 바꾸지 않음 2026-12-15)
    result, points, summary = 'error', [], {}
    start = None
    t0 = time.monotonic()

    def sample(phase, k, base):
        pose, ext = r.read()
        if pose is None:
            return None
        f = [sign * (e - b) for e, b in zip(ext, base)]
        resist = -direction * f[ai]                     # 이동을 막는 힘 (+)
        log.add([round(time.monotonic() - t0, 4), phase, k, *[round(v, 3) for v in pose],
                 *[round(v, 4) for v in ext], round(resist, 4)])
        return pose, ext, resist

    def average(phase, k, base, sec):
        acc, n, last = [0.0] * 6, 0, None
        t_end = time.monotonic() + sec
        while time.monotonic() < t_end:
            s = sample(phase, k, base)
            if s is None:
                continue
            last = s
            acc = [a + e for a, e in zip(acc, s[1])]
            n += 1
        if n == 0:
            raise RuntimeError('read_data_rt 응답 없음')
        return [a / n for a in acc], last[0]

    def move(target, k, base, limit):
        r.move_line(target, vel, 10.0, wait=False)
        while r.is_moving():
            s = sample('move', k, base)
            if s and s[2] > limit:
                r.stop(1)
                raise RuntimeError(f'이동 중 힘 {s[2]:.1f} N > {limit:.1f} N — 정지')

    try:
        missing = r.wait()
        if missing:
            raise RuntimeError(f'서비스 없음: {missing}')
        plate = core.load_config(None)['plate']
        bad, info = tf.check_robot(r, plate['tool_name'], plate['tcp_name'])
        if bad:
            raise RuntimeError(bad)
        log.set_info(fixed_frame=info)
        log.event('INFO', f"tool/tcp ok: {plate['tool_name']!r}, {plate['tcp_name']!r}, {info}")
        start = r.get_pose()
        log.set_info(start_pose=start)
        arrow = {'x': ('+X', '−X'), 'y': ('+Y', '−Y'), 'z': ('+Z(위)', '−Z(아래)')}[axis][0 if direction > 0 else 1]
        print(f'[stiffness] 시작 위치 {[round(v, 2) for v in start]}')
        print(f'[stiffness] {arrow} 로 {step} mm 씩, 최대 {travel_max} mm, 힘 {fmax} N 에서 멈춤. 자세는 그대로.')
        for i in range(5, 0, -1):
            print(f'[stiffness] {i}초 뒤 시작 (Ctrl+C 취소)')
            time.sleep(1.0)
        log.event('INFO', 'start')
        base, _ = average('base', 0, [0.0] * 6, 3.0)
        zero = [0.0] * 6
        k, post_start = 0, None
        stop_reason = 'max_travel'
        while True:
            k += 1
            travel = k * step
            if travel > travel_max + 1e-9:
                break
            tgt = list(start)
            tgt[ai] = start[ai] + direction * travel
            move(tgt, k, base, fmax + 3.0)
            time.sleep(settle)
            mean, pose = average('hold', k, base, hold)
            f = [sign * (m - b) for m, b in zip(mean, base)]
            resist = -direction * f[ai]
            actual = direction * (pose[ai] - start[ai])
            points.append({'step': k, 'travel': travel, 'travel_actual': actual, 'force': resist,
                           'f': f})
            print(f'[stiffness] {k:2d}: {travel:4.1f} mm (실제 {actual:5.2f})  막는 힘 {resist:6.2f} N')
            log.event('INFO', f'step {k} travel {travel:.2f} actual {actual:.3f} resist {resist:.3f}')
            if resist > contact_n and post_start is None:
                post_start = travel
            if resist >= fmax:
                stop_reason = 'force_max'
                break
            if post_start is not None and travel - post_start >= post_max - 1e-9:
                stop_reason = 'post_contact'
                break
        log.event('INFO', f'stop reason {stop_reason}')
        print(f'[stiffness] 멈춤: {stop_reason}. 시작 위치로 돌아갑니다.')
        r.move_line(start, vel, 10.0, wait=True)
        time.sleep(settle)
        back, _ = average('return', 0, base, 3.0)
        ret = [sign * (b - z) for b, z in zip(back, base)]
        summary = {'stop_reason': stop_reason, 'points': points,
                   'fit': fit_stiffness([{'travel': p_['travel_actual'], 'force': p_['force']} for p_ in points], contact_n),
                   'return_offset': {a: round(v, 3) for a, v in zip(FT, ret)}}
        result = 'ok'
    except KeyboardInterrupt:
        result = 'user_stop'
        r.stop(1)
    except Exception as e:  # noqa: BLE001
        result = f'error: {e}'
        log.event('ERROR', str(e))
        print(f'[stiffness] 오류: {e}')
        try:
            r.stop(1)
            if start is not None and '힘' in str(e):     # 힘 한계로 멈췄으면 같은 축으로 시작 위치까지 뺀다
                time.sleep(0.5)
                r.move_line(start, vel, 10.0, wait=True)
                start = None
                print('[stiffness] 시작 위치로 뺐습니다.')
        except Exception:  # noqa: BLE001
            pass
    finally:
        if result != 'ok' and start is not None and result != 'error: 서비스 없음':
            print('[stiffness] 시작 위치로 돌아가지 않았습니다. 펜던트로 직접 빼 주세요.')
        log.finish(result, summary)
        fit = summary.get('fit', {})
        if fit.get('k_n_per_mm'):
            print(f"[stiffness] 강성 k = {fit['k_n_per_mm']:.2f} N/mm, 3 N 일 때 휨 {fit['deflection_at_3n_mm']:.2f} mm, "
                  f"닿은 위치 {fit['contact_travel_mm']:.2f} mm")
        if 'return_offset' in summary:
            print(f"[stiffness] 돌아온 뒤 기준값 차이: {summary['return_offset']}")
        print(f'[stiffness] 결과={result} 로그: {log.dir}')
        r.close()
        pnode.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
