"""평탄화 실시간 화면 (2026-12-13, 사용자: "지도를 실시간으로 만든 것을 확인하고, 지도가 어떻게 메꿔질지 그림으로 실시간 예상").

로봇·ROS 토픽을 쓰지 않고 로그 폴더만 읽는다 (scraper_pick·surface_probe·drag_probe 는 그대로).
  - 높이 지도: 가장 최근 *_scr_flatten 뒤의 첫 *_s04_surf (flat_surf_dir 을 줬으면 그 폴더). 재는 동안 events.log 에서 점마다 갱신.
  - 계획·예상: scr run.json 의 flatten.plan.sweeps (승인 전에 기록됨). 아직 없으면 지금까지 잰 점으로 같은 계산(plan_sweep.build_sweeps)을 해서 임시로 보여 줌.
  - 쓸기 진행: *_s04_drag 의 samples.csv 마지막 줄 (stroke, tcp_x) → 끝난 쓸기 + 지금 쓸기의 현재 x 까지 시뮬레이션.
  - 다시 잰 결과: 쓸기 뒤 두 번째 *_s04_surf.

실행: ros2 run paving_flatten live_view [--port 8092] [--root <logs/flatten>]   → 브라우저 http://<이 PC>:8092
기록: <root>/<시각>_live_view/events.log (시작·종료, 요청 오류)
"""
import argparse
import csv
import io
import json
import os
import re
import time
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from paving_flatten.plan_sweep import build_sweeps
from paving_flatten.sweep_model import WALL_X, grid, simulate
from paving_flatten.surface_report import LOG_ROOT, trap_mean

SURF_RE = re.compile(r'\[surf\] (\d+)/(\d+) x (\d+): 닿은 z (없음|[-\d.]+)')


def web_dir():
    try:
        from ament_index_python.packages import get_package_share_directory
        d = os.path.join(get_package_share_directory('paving_flatten'), 'web')
        if os.path.isfile(os.path.join(d, 'live.html')):
            return d
    except Exception:  # noqa: BLE001
        pass
    return os.path.join(os.path.dirname(__file__), '..', 'web')


def jload(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def tail_row(path):
    """samples.csv 의 머리줄과 마지막 완성된 줄 (dict)."""
    try:
        with open(path, 'rb') as f:
            head = f.readline().decode().strip().split(',')
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - 8192))
            lines = f.read().decode(errors='ignore').splitlines()
    except OSError:
        return None
    for ln in reversed(lines[1:] if n > 8192 else lines):
        v = next(csv.reader(io.StringIO(ln)))
        if len(v) == len(head) and v[0] != head[0]:
            return dict(zip(head, v))
    return None


def surf_points(d):
    """(xs 전체 계획, 잰 점 [{x, z(None=빈 곳)}], 끝남 여부)."""
    run = jload(os.path.join(d, 'run.json')) or {}
    cfg = run.get('config', {})
    plan_xs = [float(v) for v in cfg.get('xs', [])]
    summ = jload(os.path.join(d, 'summary.json'))
    if summ and summ.get('points'):
        pts = [dict(x=p['x'], z=p.get('z_contact')) for p in summ['points']]
    else:
        pts = []
        try:
            for m in SURF_RE.finditer(open(os.path.join(d, 'events.log'), encoding='utf-8').read()):
                pts.append(dict(x=float(m.group(3)), z=None if m.group(4) == '없음' else float(m.group(4))))
        except OSError:
            pass
    return plan_xs, pts, run.get('result', 'running') != 'running', float(cfg.get('floor_z', 6.2))


def state(root):
    names = sorted(n for n in os.listdir(root) if os.path.isdir(os.path.join(root, n)) and n[:8].isdigit())
    scr = next((n for n in reversed(names) if n.endswith('_scr_flatten')), None)
    after = [n for n in names if scr is None or n > scr]
    surfs = [n for n in after if n.endswith('_s04_surf')]
    drags = [n for n in after if n.endswith('_s04_drag')]
    out = dict(t=datetime.now().strftime('%H:%M:%S'), root=root, scr=scr, walls=WALL_X)
    scr_run = jload(os.path.join(root, scr, 'run.json')) if scr else None
    c = {}
    try:
        from paving_flatten.params import PARAMS
        c.update(PARAMS)
    except Exception:  # noqa: BLE001
        pass
    if scr_run:
        c.update(scr_run.get('config', {}))
        out['scr_result'] = scr_run.get('result')
    if not scr_run and surfs:   # scr 없이 surface_probe 만 돌린 경우: 가장 최근 것
        surfs = surfs[-1:]
    before_dir = c.get('flat_surf_dir') or (os.path.join(root, surfs[0]) if surfs else None)
    after_dir = None
    if drags and len(surfs) > (0 if c.get('flat_surf_dir') else 1):
        cand = [s for s in surfs if s > drags[0]]
        after_dir = os.path.join(root, cand[0]) if cand else None
    if not before_dir:
        out['msg'] = '측정 로그 없음 (scraper_pick 또는 surface_probe 실행을 기다림)'
        return out
    plan_xs, pts, done, floor_z = surf_points(before_dir)
    out['before'] = dict(dir=os.path.basename(before_dir), plan_xs=plan_xs, pts=pts, done=done)
    if not done:
        r = tail_row(os.path.join(before_dir, 'samples.csv'))
        if r:
            out['probe'] = dict(x=float(r['tcp_x']), z=float(r['tcp_z']))
    xs = [p['x'] for p in pts]
    zs = [floor_z + 1.0 if p['z'] is None else p['z'] for p in pts]
    if len(pts) < 3:
        return out
    flat = (scr_run or {}).get('flatten') or {}
    if flat.get('plan', {}).get('sweeps'):
        sw, T, fixed = flat['plan']['sweeps'], flat['plan'].get('T', flat.get('target')), True
    else:
        T = trap_mean(xs, zs)
        cp = dict(c, flat_planner='ot') if c.get('flat_planner') == 'robust' else c   # 측정 중 임시 미리보기는 빠른 ot (robust 는 계획마다 수 초)
        sw, info = build_sweeps(xs, zs, T, cp)
        T = info.get('T_plan') or T
        fixed = False
    out['T'] = round(T, 3)
    out['sweeps'] = sw
    out['plan_fixed'] = fixed   # False: 측정 중 임시 계획
    g = grid(xs, zs)
    out['grid0'] = [round(v, 2) for v in g]
    gp = list(g)
    out['lost'] = round(simulate(gp, sw, T), 1)
    out['predict'] = [round(v, 2) for v in gp]
    if drags and fixed:
        dd = os.path.join(root, drags[0])
        r = tail_row(os.path.join(dd, 'samples.csv'))
        drun = jload(os.path.join(dd, 'run.json')) or {}
        if r:
            k = max(1, int(float(r['stroke'])))
            bx = float(r['tcp_x'])
            gn = list(g)
            simulate(gn, sw, T, upto=(k - 1, bx) if drun.get('result', 'running') == 'running' else None)
            out['now'] = [round(v, 2) for v in gn]
            out['blade'] = dict(stroke=k, x=bx, z=float(r['tcp_z']), phase=r.get('phase'))
        out['drag'] = dict(dir=drags[0], result=drun.get('result', 'running'))
    if after_dir:
        _, apts, adone, _ = surf_points(after_dir)
        out['after'] = dict(dir=os.path.basename(after_dir), pts=apts, done=adone)
    return out


def main(args=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8092)
    ap.add_argument('--root', default=LOG_ROOT)
    a, _ = ap.parse_known_args(args)
    root = os.path.abspath(os.path.expanduser(a.root))
    ldir = os.path.join(root, f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_live_view")
    os.makedirs(ldir, exist_ok=True)
    logf = open(os.path.join(ldir, 'events.log'), 'a', buffering=1, encoding='utf-8')
    log = lambda lv, m: logf.write(f"{datetime.now().astimezone().isoformat(timespec='milliseconds')} {lv} {m}\n")  # noqa: E731
    wd = os.path.abspath(web_dir())
    log('INFO', f'start port {a.port} root {root} web {wd}')

    class H(SimpleHTTPRequestHandler):
        def __init__(self, *x, **kw):
            super().__init__(*x, directory=wd, **kw)

        def log_message(self, *x):
            pass

        def do_GET(self):
            if self.path.startswith('/api/state'):
                try:
                    body = json.dumps(state(root), ensure_ascii=False).encode()
                    code = 200
                except Exception as e:  # noqa: BLE001
                    log('ERROR', f'state: {e!r}')
                    body, code = json.dumps({'msg': f'오류: {e}'}, ensure_ascii=False).encode(), 500
                self.send_response(code)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path in ('/', ''):
                self.path = '/live.html'
            super().do_GET()

    srv = ThreadingHTTPServer(('0.0.0.0', a.port), H)
    print(f'[live] http://localhost:{a.port}  (로그 폴더 {root}, 기록 {ldir})')
    t0 = time.monotonic()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        log('INFO', f'end after {time.monotonic() - t0:.0f} s')
        srv.server_close()


if __name__ == '__main__':
    main()
