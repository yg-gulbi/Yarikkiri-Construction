"""한 번에 돌리는 진단 (2026-12-13): 통신 지연 · 정지 잡음 · x 558~574 계단(공중).

시험 (tests 파라미터, 기본 전부):
  comm  : read_data_rt / check_motion 을 번갈아 comm_s 초 동안 부름. 대기 제한 5 s 로 길게 줘서
          '늦은 응답'과 '응답 없음'을 구분 (E18). 로봇 안 움직임.
  noise : 지금 자세에서 noise_s 초 동안 정지 힘 값 (A: 컨트롤러 외력, B: 관절 토크로 계산). 로봇 안 움직임.
  step  : 공중에서만 움직임. 판을 쥔 상태(툴 Sk Weight, TCP FLAT PLATE), 지금 z ≥ air_z_min 이어야 시작.
          1) z 30 에서 x 600 → 540 (−X) → 600 (+X), 5 mm/s
          2) z 21.2 에서 같은 왕복
          3) x 570 · 565 · 560 에서 z 30 → 20 수직 하강, 1 mm/s (높이 측정과 같은 동작, 공중)
          Fx·Fz 계단이 관절3 각도 q3 ≈ 57.6° 에서 생기는지(E13), Fz 에도 생기는지 본다.
          시작 전 계획을 보여 주고 Enter 를 기다림 (Ctrl+C 취소). 힘 20 N 넘으면 즉시 정지.

ros2 run paving_flatten diag_check                      # 전부
ros2 run paving_flatten diag_check --ros-args -p tests:="[comm, noise]"   # 로봇 안 움직이는 것만
로그: logs/flatten/<시각>_diag_check/ (samples.csv, latency.csv, summary.json, report.md, report.png)
"""
import csv
import os
import statistics as st
import sys
import time

import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions

from paving_flatten import core
from paving_flatten.run_log import RunLog


def step_jump(xs, win=15):
    """앞뒤 win 샘플 중앙값 차이가 가장 큰 곳 (인덱스, 차이). 샘플이 모자라면 (None, 0)."""
    best, at = 0.0, None
    for i in range(win, len(xs) - win):
        d = st.median(xs[i:i + win]) - st.median(xs[i - win:i])
        if abs(d) > abs(best):
            best, at = d, i
    return at, best


def stats(v):
    v = sorted(v)
    q = lambda f: v[min(len(v) - 1, int(f * len(v)))]  # noqa: E731
    return {'n': len(v), 'median_ms': round(1000 * st.median(v), 1), 'p99_ms': round(1000 * q(0.99), 1),
            'max_ms': round(1000 * v[-1], 1), 'over_0.1s': sum(x > 0.1 for x in v),
            'over_0.5s': sum(x > 0.5 for x in v), 'over_1s': sum(x > 1.0 for x in v)}


def main(args=None):
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    pn = Node('flatten_diag_check')
    p = pn.declare_parameter
    tests = [str(t).strip() for t in p('tests', ['comm', 'noise', 'step']).value]
    comm_s = float(p('comm_s', 60.0).value)
    noise_s = float(p('noise_s', 10.0).value)
    air_z_min = float(p('air_z_min', 20.0).value)     # 이보다 낮게는 안 감 (자갈 최고 약 18.3, 155043)
    zs_pass = [float(v) for v in p('pass_z', [30.0, 21.2]).value]
    x_hi, x_lo = float(p('x_hi', 600.0).value), float(p('x_lo', 540.0).value)
    v_pass = float(p('v_pass', 5.0).value)
    v_down = float(p('v_down', 1.0).value)
    down_xs = [float(v) for v in p('down_xs', [570.0, 565.0, 560.0]).value]
    down_z = (float(p('down_z_top', 30.0).value), float(p('down_z_bot', 20.0).value))
    fmax = float(p('force_max_n', 20.0).value)
    log_root = os.path.expanduser(p('log_root', '~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten').value)
    cfg = core.load_config(p('config', '').value or None)
    conf = dict(tests=tests, comm_s=comm_s, noise_s=noise_s, air_z_min=air_z_min, pass_z=zs_pass, x_hi=x_hi, x_lo=x_lo,
                v_pass=v_pass, v_down=v_down, down_xs=down_xs, down_z=down_z, force_max_n=fmax, host=os.uname().nodename,
                ros_domain=os.environ.get('ROS_DOMAIN_ID'), discovery=os.environ.get('ROS_DISCOVERY_SERVER'))
    log = RunLog(log_root, 'diag', 'check', 'EXP-F06-DIAG', ' '.join(sys.argv), conf)
    log.open_samples(['t', 'test', 'seg', 'x', 'y', 'z', 'q3', 'a_fx', 'a_fy', 'a_fz', 'b_fx', 'b_fy', 'b_fz', 'dt'])
    print(f'[diag] 로그 폴더: {log.dir}')
    from paving_flatten.robot import RealRobot
    from dsr_msgs2.srv import CheckMotion, ReadDataRt
    from paving_flatten import tool_frame as tf
    r = tf.TipRobot(RealRobot(cfg['srv_prefix']), 'scraper')   # 자세 = V5 날 끝 (툴·TCP 는 바꾸지 않음 2026-12-15)
    t0 = time.monotonic()
    out, result = {}, 'error'
    tcp_mm = cfg['plate']['tcp_length_mm']

    def say(level, msg):
        print(f'[diag] {msg}')
        log.event(level, msg)

    def sample(test, seg, last):
        pose, ext = r.read(0.5)
        now = time.monotonic()
        if pose is None:
            return None, last
        j = getattr(r, 'last_joint', None)
        b = core.joint_wrench(j[:6], j[12:18], tcp_mm) if j else [None] * 6
        row = dict(t=now - t0, x=pose[0], y=pose[1], z=pose[2], q3=j[2] if j else None,
                   a=ext[:3], b=b[:3], dt=None if last is None else now - last)
        log.add([round(row['t'], 4), test, seg, *[round(v, 3) for v in pose[:3]], '' if j is None else round(j[2], 4),
                 *[round(v, 4) for v in ext[:3]], *['' if v is None else round(v, 4) for v in b[:3]],
                 '' if row['dt'] is None else round(row['dt'], 4)])
        return row, now

    def base_force():
        for _ in range(10):   # 정지 기준 힘 (응답 지연 대비 여러 번)
            pose, ext = r.read(0.5)
            if ext is not None:
                return ext[:3]
        raise RuntimeError('정지 기준 힘을 읽지 못함 (read_data_rt 응답 없음 10번)')

    def move_rec(test, seg, target, vel, base):
        """target 까지 움직이며 기록. 힘 크기(정지 기준 대비) > fmax 면 정지·오류."""
        rows, last = [], None
        r.move_line(target, vel, 20.0, wait=False)
        t_chk = time.monotonic()
        while True:
            row, last = sample(test, seg, last)
            if row:
                rows.append(row)
                mag = sum((a - b0) ** 2 for a, b0 in zip(row['a'], base)) ** 0.5
                if mag > fmax:
                    r.stop(1)
                    raise RuntimeError(f'{seg}: 힘 {mag:.1f} N > {fmax} N → 정지')
            if time.monotonic() - t_chk > 0.5:
                t_chk = time.monotonic()
                if not r.is_moving():
                    break
        return rows

    def analyze(seg, rows):
        res = {'seg': seg, 'n': len(rows)}
        dts = [w['dt'] for w in rows if w['dt'] is not None]
        if dts:
            res['gap_max_s'] = round(max(dts), 3)
            res['gaps_over_0.1s'] = sum(d > 0.1 for d in dts)
        for key, idx, name in (('a', 0, 'a_fx'), ('a', 2, 'a_fz'), ('b', 0, 'b_fx'), ('b', 2, 'b_fz')):
            sig = [w[key][idx] for w in rows if w[key][idx] is not None]
            if len(sig) < 40:
                continue
            i, d = step_jump(sig)
            w = rows[i] if i is not None else None
            res[name] = {'jump_n': round(d, 2), 'at_x': w and round(w['x'], 1), 'at_z': w and round(w['z'], 2),
                         'at_q3': w and w['q3'] is not None and round(w['q3'], 3), 'sd_n': round(st.pstdev(sig), 3)}
        return res

    try:
        missing = r.wait()
        if missing:
            raise RuntimeError(f'서비스 없음: {missing}')
        say('INFO', f'호스트 {conf["host"]}, ROS_DOMAIN_ID {conf["ros_domain"]}, DISCOVERY {conf["discovery"]}, 시험 {tests}')

        if 'comm' in tests:   # 1) 통신
            say('INFO', f'[comm] {comm_s:.0f} s 동안 read_data_rt / check_motion 응답 시간 (대기 제한 5 s)')
            lat = {'rt': [], 'cm': []}
            fails = {'rt': 0, 'cm': 0}
            req = {'rt': (r.cli['rt'], ReadDataRt.Request()), 'cm': (r.cli['check_motion'], CheckMotion.Request())}
            with open(os.path.join(log.dir, 'latency.csv'), 'w', newline='') as f:
                w = csv.writer(f)
                w.writerow(['t', 'srv', 'latency_s', 'ok'])
                end = time.monotonic() + comm_s
                while time.monotonic() < end:
                    for k in ('rt', 'cm'):
                        a = time.monotonic()
                        fut = req[k][0].call_async(req[k][1])
                        rclpy.spin_until_future_complete(r.node, fut, timeout_sec=5.0)
                        d = time.monotonic() - a
                        ok = fut.done() and fut.result() is not None
                        if ok:
                            lat[k].append(d)
                        else:
                            fut.cancel()
                            fails[k] += 1
                        w.writerow([round(a - t0, 4), k, round(d, 4), int(ok)])
            out['comm'] = {k: {**stats(lat[k]), 'no_response': fails[k]} for k in lat if lat[k]}
            for k, v in out['comm'].items():
                say('INFO', f"[comm] {k}: n {v['n']} 응답없음 {v['no_response']} 중앙 {v['median_ms']} ms p99 {v['p99_ms']} 최대 {v['max_ms']} ms"
                            f" | >0.1 s {v['over_0.1s']} >0.5 s {v['over_0.5s']} >1 s {v['over_1s']}")

        if 'noise' in tests:   # 2) 정지 잡음
            say('INFO', f'[noise] {noise_s:.0f} s 정지 힘 값')
            rows, last, end = [], None, time.monotonic() + noise_s
            while time.monotonic() < end:
                row, last = sample('noise', 'still', last)
                if row:
                    rows.append(row)
            sd = lambda s, i: (lambda v: round(st.pstdev(v), 3) if len(v) > 1 else None)([w[s][i] for w in rows if w[s][i] is not None])  # noqa: E731
            out['noise'] = {'n': len(rows), 'a_fx_sd_n': sd('a', 0), 'a_fz_sd_n': sd('a', 2), 'b_fx_sd_n': sd('b', 0), 'b_fz_sd_n': sd('b', 2)}
            say('INFO', f"[noise] σ A Fx {out['noise']['a_fx_sd_n']} Fz {out['noise']['a_fz_sd_n']} · B Fx {out['noise']['b_fx_sd_n']} Fz {out['noise']['b_fz_sd_n']} N")

        if 'step' in tests:   # 3) 계단 (공중만)
            bad, info = tf.check_robot(r, cfg['plate']['tool_name'], cfg['plate']['tcp_name'])
            if bad:
                raise RuntimeError(bad)
            log.set_info(fixed_frame=info)
            start = r.get_pose()
            if start[2] < air_z_min:
                raise RuntimeError(f'지금 z {start[2]:.1f} < {air_z_min} → 공중이 아님. 판을 자갈 위 z ≥ {air_z_min} 로 올린 뒤 다시')
            if min(zs_pass + [down_z[1]]) < air_z_min:
                raise RuntimeError(f'시험 높이 {zs_pass}, 하강 바닥 {down_z[1]} 중 {air_z_min} 보다 낮은 것이 있음')
            y, rot = start[1], start[3:]
            print(f'[diag] 계단 시험 계획 (y {y:.1f}, 모두 공중):')
            for z_ in zs_pass:
                print(f'[diag]   z {z_:g}: x {x_hi:g} → {x_lo:g} → {x_hi:g}, {v_pass:g} mm/s')
            print(f'[diag]   x {down_xs} 에서 z {down_z[0]:g} → {down_z[1]:g}, {v_down:g} mm/s')
            input('[diag] 판을 쥐었고 아래가 비어 있으면 Enter (Ctrl+C 취소) ')
            r.move_line([start[0], y, max(start[2], 30.0), *rot], 20.0, 40.0, wait=True)
            out['step'] = []
            for z_ in zs_pass:
                r.move_line([x_hi, y, max(z_, 30.0), *rot], 20.0, 40.0, wait=True)
                r.move_line([x_hi, y, z_, *rot], 10.0, 20.0, wait=True)
                time.sleep(0.5)
                base = base_force()
                for seg, tx in ((f'z{z_:g}_-X', x_lo), (f'z{z_:g}_+X', x_hi)):
                    res = analyze(seg, move_rec('step', seg, [tx, y, z_, *rot], v_pass, base))
                    out['step'].append(res)
                    say('INFO', f"[step] {seg}: " + ', '.join(f"{k} 계단 {v['jump_n']:+.2f} N @ x {v['at_x']} q3 {v['at_q3']}"
                                                                for k, v in res.items() if isinstance(v, dict)))
                r.move_line([x_hi, y, 30.0, *rot], 10.0, 20.0, wait=True)
            for xd in down_xs:
                r.move_line([xd, y, down_z[0], *rot], 20.0, 40.0, wait=True)
                time.sleep(0.5)
                base = base_force()
                seg = f'down_x{xd:g}'
                res = analyze(seg, move_rec('step', seg, [xd, y, down_z[1], *rot], v_down, base))
                out['step'].append(res)
                say('INFO', f"[step] {seg}: " + ', '.join(f"{k} 계단 {v['jump_n']:+.2f} N @ z {v['at_z']} q3 {v['at_q3']}"
                                                            for k, v in res.items() if isinstance(v, dict)))
                r.move_line([xd, y, down_z[0], *rot], 10.0, 20.0, wait=True)
            r.move_line([start[0], y, max(start[2], 30.0), *rot], 20.0, 40.0, wait=True)
            r.move_line(start, 10.0, 20.0, wait=True)
        result = 'ok'
    except KeyboardInterrupt:
        result = 'user_stop'
        try:
            r.stop(1)
        except Exception:  # noqa: BLE001
            pass
    except Exception as e:  # noqa: BLE001
        result = f'error: {e}'
        say('ERROR', str(e))
        try:
            r.stop(1)
        except Exception:  # noqa: BLE001
            pass
    finally:
        log.finish(result, out)
        try:
            write_report(log.dir, out, conf, result)
            print(f'[diag] 보고: {log.dir}/report.md')
        except Exception as ex:  # noqa: BLE001  보고 실패는 기록에 영향 없음
            print(f'[diag] 보고 실패: {ex}')
        print(f'[diag] 결과={result} 로그: {log.dir}')
        r.close()
        pn.destroy_node()
        rclpy.try_shutdown()
    if result != 'ok':
        sys.exit(1)


def write_report(d, out, conf, result):
    """report.md (판정 포함) 와 report.png (가능하면)."""
    L = [f'# 진단 결과 — {os.path.basename(d)}', '', f'- 호스트 {conf["host"]}, ROS_DOMAIN_ID {conf["ros_domain"]}, '
         f'DISCOVERY {conf["discovery"]}, 결과 {result}', '']
    if 'comm' in out:
        L += ['## 통신 (대기 제한 5 s)', '', '| 서비스 | n | 응답 없음 | 중앙 ms | p99 ms | 최대 ms | >0.1 s | >0.5 s | >1 s |', '|---|---|---|---|---|---|---|---|---|']
        for k, v in out['comm'].items():
            L.append(f"| {k} | {v['n']} | {v['no_response']} | {v['median_ms']} | {v['p99_ms']} | {v['max_ms']} | {v['over_0.1s']} | {v['over_0.5s']} | {v['over_1s']} |")
        worst = max(v['over_0.5s'] + v['no_response'] for v in out['comm'].values())
        L += ['', f"판정: {'통신 양호 (0.5 s 넘는 응답·응답 없음 0)' if worst == 0 else f'0.5 s 넘는 응답·5 s 응답 없음 {worst}번 → 측정 끊김 가능 (E18)'}. "
              '비교: 노트북 Wi-Fi 3.5분에 >0.5 s 11·4번, >1 s 10·4번.', '']
    if 'noise' in out:
        n = out['noise']
        L += ['## 정지 잡음', '', f"σ (N): A Fx {n['a_fx_sd_n']}, A Fz {n['a_fz_sd_n']}, B Fx {n['b_fx_sd_n']}, B Fz {n['b_fz_sd_n']} (n {n['n']})", '']
    if out.get('step'):
        L += ['## 계단 (공중)', '', '앞뒤 15샘플 중앙값 차이가 가장 큰 곳. A = 컨트롤러 외력, B = 관절 토크로 계산.', '',
              '| 구간 | 샘플 | 최대 끊김 s | A Fx 계단 | A Fz 계단 | B Fx 계단 | B Fz 계단 | A Fz 위치 (x, z, q3) |', '|---|---|---|---|---|---|---|---|']
        for s in out['step']:
            g = lambda k: f"{s[k]['jump_n']:+.2f}" if k in s else '-'  # noqa: E731
            az = s.get('a_fz', {})
            L.append(f"| {s['seg']} | {s['n']} | {s.get('gap_max_s', '-')} | {g('a_fx')} | {g('a_fz')} | {g('b_fx')} | {g('b_fz')} | "
                     f"{az.get('at_x', '-')}, {az.get('at_z', '-')}, {az.get('at_q3', '-')} |")
        fz = max((abs(s['a_fz']['jump_n']) for s in out['step'] if 'a_fz' in s), default=0)
        fx = max((abs(s['a_fx']['jump_n']) for s in out['step'] if 'a_fx' in s), default=0)
        L += ['', f'판정: A Fx 계단 최대 {fx:.2f} N, A Fz 계단 최대 {fz:.2f} N. '
              + ('Fz 계단 0.5 N 이상 → x 560·570 측정 제외 유지.' if fz >= 0.5 else 'Fz 계단 0.5 N 미만 → x 560·570 을 측정점에 넣어도 됨 (Fx 는 별개).'), '']
    L += ['계산: diag_check.py (summary.json, samples.csv, latency.csv)', '']
    open(os.path.join(d, 'report.md'), 'w', encoding='utf-8').write('\n'.join(L))
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except Exception:  # noqa: BLE001
        return
    rows = list(csv.DictReader(open(os.path.join(d, 'samples.csv'))))
    segs = [s for s in dict.fromkeys(w['seg'] for w in rows if w['test'] == 'step')]
    if not segs:
        return
    fig, axs = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    for seg in segs:
        w = [x for x in rows if x['seg'] == seg and x['q3']]
        q = [float(x['q3']) for x in w]
        axs[0].plot(q, [float(x['a_fx']) for x in w], lw=0.8, label=seg)
        axs[1].plot(q, [float(x['a_fz']) for x in w], lw=0.8, label=seg)
    for a, t in zip(axs, ('A Fx (N)', 'A Fz (N)')):
        a.axvspan(57.47, 57.75, color='#ff4f00', alpha=0.15)
        a.set_ylabel(t)
        a.grid(alpha=0.3)
    axs[1].set_xlabel('q3 (deg) — shaded: E13 step band 57.47~57.75')
    axs[0].legend(fontsize=7, ncol=3)
    fig.tight_layout()
    fig.savefig(os.path.join(d, 'report.png'), dpi=130)


if __name__ == '__main__':
    main()
