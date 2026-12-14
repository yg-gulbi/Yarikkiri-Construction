"""쓸기 날 높이 offset(날 높이 = T + offset) 을 실측으로 정하는 분석 (2026-12-13, 사용자: "이런 이유로 값을 정했다를 남기는 분석 스크립트").

정의: δ = 날 높이 − 쓴 뒤 그 자리 윗면 높이. 판이 휘어 날이 지령보다 더 들어가고(이전 스크래퍼에서 확인, 2026-12-14 정정), 판이 돌 꼭대기에 닿은 높이로 T 를 재고(측정 편향),
     끄는 힘에 날이 내려가는(처짐) 몫을 합친 값. 깎이는 높이를 T 에 맞추려면 offset = δ.
입력: scraper_pick flatten 한 번의 세 폴더 (쓸기 전 측정 *_s04_surf → 쓸기 *_s04_drag → 쓴 뒤 측정 *_s04_surf).
  - 날 높이·구간: drag samples.csv 의 phase=drag 줄 (쓸기마다 tcp_z 중앙값, 처음·마지막 tcp_x). 계획이 아니라 실제로 지나간 값.
계산:
  ① 직접 추정 δ_direct: 깎인 점(쓰기 전 e > 0.5 이고 쓰기 전 높이 > 그 점을 지난 가장 낮은 날)에서 (가장 낮은 날 − 쓴 뒤 높이) 의 중앙값.
     쓸기 끝 앞 PILE_MM 안(쏟은 더미)은 뺀다.
  ② 모델 추정 δ_model: plan_sweep.simulate 의 깎이는 높이를 날 − δ 로 놓고 δ 0~4 (0.25 간격) 중 쓴 뒤 측정과 RMSE 가 가장 작은 값.
  ③ 반복성 σ_rep (선택, --repeat A B): 쓸지 않고 두 번 잰 높이 차이의 σ / √2. offset 을 이 값의 2배보다 잘게 정할 수 없다.
결정 규칙 (보고서에 그대로 적음):
  - 권장 δ = δ_direct (깎인 점 3개 이상), 아니면 δ_model. 0.5 mm 단위로 반올림.
  - |δ_direct − δ_model| > 0.5 → 더미 모양 가정(PILE_H, PILE_SLOPE) 재검토 표시.
  - |권장 − 지금 값| < max(0.5, 2σ_rep) → 지금 값 유지 (측정 분해능 안의 차이).
  - 돌아오는 쓸기 +flat_finish_up 은 한 번의 실행으로 정할 수 없다 → 실행마다 logs/flatten/offset_history.csv 에 쌓아 같은 조건끼리 쓴 뒤 σ 로 비교.
계획 방식별 (2026-12-13): scr run.json 의 flatten.plan.planner (없으면 실행 때 바꾼 flat_planner, 그것도 없으면 ot = 옛 실행).
  - robust: 날 z = 깎는 높이(Tw 또는 Tw+1) + flat_drag_mm 이므로 offset = flat_drag_mm 하나. T 는 계획이 쓴 Tw (plan.T, 없으면 쓰기 전 1 mm 지도의 벽~벽 평균).
  - ot·greedy: offset = flat_plan_dz (flat_finish_dz·flat_drag_mm 같이), T 는 잰 점의 사다리꼴 평균.
출력: <쓴 뒤 측정 폴더>/offset_report.md · .json · .png, events.log 에 시작·끝. 누적: <root>/offset_history.csv.

실행: ros2 run paving_flatten offset_report [--scr <scr_flatten 폴더>] [--before B --drag D --after A] [--repeat R1 R2] [--root <logs/flatten>]
      생략하면 가장 최근에 쓸기 전·쓸기·쓴 뒤가 모두 있는 scr_flatten.
"""
import argparse
import csv
import json
import os
import statistics as st
from datetime import datetime

from paving_flatten.sweep_model import WALL_X, grid, simulate
from paving_flatten.surface_report import LOG_ROOT, analyze

PILE_MM = 15.0   # 쓸기 끝 앞 이 거리 안은 쏟은 더미라 직접 추정에서 뺌
TOL = 0.5


def jload(p):
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def find_run(root, scr=None):
    """scr_flatten 하나에 딸린 (쓸기 전, 쓸기, 쓴 뒤) 폴더. 없으면 None."""
    names = sorted(n for n in os.listdir(root) if os.path.isdir(os.path.join(root, n)) and n[:8].isdigit())
    scrs = [scr] if scr else [n for n in reversed(names) if n.endswith('_scr_flatten')]
    for s in scrs:
        s = os.path.basename(os.path.normpath(s))
        nxt = [n for n in names if n > s and n.endswith('_scr_flatten')]
        end = nxt[0] if nxt else '~'
        sub = [n for n in names if s < n < end]
        info = jload(os.path.join(root, s, 'run.json')) or {}
        cfg = info.get('config', {})
        surfs = [n for n in sub if n.endswith('_s04_surf')]
        drags = [n for n in sub if n.endswith('_s04_drag')]
        if not drags:
            continue
        before = cfg.get('flat_surf_dir') or next((os.path.join(root, n) for n in reversed(surfs) if n < drags[0]), None)
        after = next((os.path.join(root, n) for n in surfs if n > drags[0]), None)
        if before and after and usable(after):
            return dict(scr=os.path.join(root, s), before=before, drag=os.path.join(root, drags[0]), after=after, cfg=cfg,
                        plan=(info.get('flatten') or {}).get('plan') or {})
    return None


def usable(d):
    """닿은 높이가 3점 이상인 윗면 로그인가 (재측정이 힘 한계로 중간에 멈추면 1점뿐 — 실기 20261213_143720)."""
    pts = (jload(os.path.join(d, 'summary.json')) or {}).get('points', [])
    return sum(q.get('z_contact') is not None or q.get('stop_reason') == 'floor' for q in pts) >= 3


def surf(d):
    a = analyze(d)
    rows = sorted(a['rows'], key=lambda r: r['x'])
    return [r['x'] for r in rows], [r['z'] for r in rows], [r['empty'] for r in rows], a['T']


def strokes(drag_dir):
    """실제로 지나간 쓸기: [{k, x0, x1, z, label}] (phase=drag 줄)."""
    by = {}
    with open(os.path.join(drag_dir, 'samples.csv'), encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r.get('phase') == 'drag':
                by.setdefault(int(float(r['stroke'])), []).append((float(r['tcp_x']), float(r['tcp_z'])))
    labels = ((jload(os.path.join(drag_dir, 'run.json')) or {}).get('config', {}) or {}).get('labels', [])
    out = []
    for k in sorted(by):
        v = by[k]
        if len(v) < 5:
            continue
        out.append(dict(k=k, x0=round(v[0][0], 1), x1=round(v[-1][0], 1), z=round(st.median(z for _, z in v), 3),
                        label=labels[k - 1] if k - 1 < len(labels) else f'stroke{k}'))
    return out


def direct(xs, zb, za, emp_a, sw, T):
    rows = []
    for x, b, a, ea in zip(xs, zb, za, emp_a):
        cov = [s for s in sw if min(s['x0'], s['x1']) <= x <= max(s['x0'], s['x1'])]
        zmin = min((s['z'] for s in cov), default=None)
        pile = any(0 < (s['x1'] - x) * (1 if s['x0'] > s['x1'] else -1) <= PILE_MM for s in sw)
        use = zmin is not None and b - T > TOL and b > zmin and not pile and not ea
        why = ('사용' if use else 'x 가 쓸기 밖' if zmin is None else '쓰기 전 남는 곳 아님' if b - T <= TOL
               else '날보다 낮았음' if b <= zmin else '쓸기 끝 더미 구간' if pile else '쓴 뒤 빈 곳')
        rows.append(dict(x=x, before=round(b, 2), after=round(a, 2), blade_min=zmin, delta=round(zmin - a, 2) if zmin is not None else None,
                         use=use, why=why))
    ds = [r['delta'] for r in rows if r['use']]
    if not ds:
        return rows, None, None, 0
    q = st.quantiles(ds, n=4) if len(ds) >= 2 else [ds[0], ds[0], ds[0]]
    return rows, st.median(ds), (q[0], q[2]), len(ds)


def model_fit(xs, zb, za, sw, T, floor_z):
    res = []
    for i in range(17):
        dr = i * 0.25
        g = grid(xs, zb)
        simulate(g, [dict(s, cut=s['z'] - dr) for s in sw], T)
        pz = [max(floor_z + 1.0, g[int(round(x)) - WALL_X[0]]) for x in xs]
        rmse = (sum((p - a) ** 2 for p, a in zip(pz, za)) / len(xs)) ** 0.5
        res.append(dict(drag=dr, rmse=round(rmse, 3), pred=pz))
    return min(res, key=lambda r: r['rmse']), res


def repeat_sigma(a, b):
    xa, za, ea, _ = surf(a)
    xb, zb, eb, _ = surf(b)
    m = dict(zip(xb, zip(zb, eb)))
    d = [z - m[x][0] for x, z, e in zip(xa, za, ea) if x in m and not e and not m[x][1]]
    return (st.pstdev(d) / 2 ** 0.5) if len(d) >= 3 else None, len(d)


def wall_mean(xs, zs):
    """plan_robust 의 Tw 와 같은 값: 잰 점을 이은 1 mm 지도의 벽~벽 평균."""
    g = grid(xs, zs)
    return sum(g) / len(g)


def offset_setting(cfg, plan, run_cfg):
    """(계획 방식, T 종류, 바꿀 설정 이름, 지금 offset). robust 는 날 z = 깎는 높이 + flat_drag_mm 라 flat_drag_mm 하나.

    계획 방식: run.json flatten.plan.planner → 실행 때 바꾼 flat_planner(run_cfg, 기본값과 다른 값만 기록됨) → 없으면 ot
    (planner 를 기록하기 전 실행은 모두 ot·greedy. 지금 PARAMS 기본값 robust 를 옛 실행에 쓰면 안 됨)."""
    planner = plan.get('planner') or run_cfg.get('flat_planner') or 'ot'
    if planner == 'robust':
        return planner, 'Tw 벽~벽 평균', 'flat_drag_mm', float(cfg.get('flat_drag_mm', 2.0))
    return planner, '점 사다리꼴 평균', 'flat_plan_dz · flat_finish_dz · flat_drag_mm', float(cfg.get('flat_plan_dz', 2.0))


def r05(v):
    return round(v * 2) / 2


def sd(v):
    return st.pstdev(v) if len(v) > 1 else 0.0


def main(args=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=LOG_ROOT)
    ap.add_argument('--scr')
    ap.add_argument('--before')
    ap.add_argument('--drag')
    ap.add_argument('--after')
    ap.add_argument('--repeat', nargs=2)
    ap.add_argument('--no-history', action='store_true')
    a, _ = ap.parse_known_args(args)
    root = os.path.abspath(os.path.expanduser(a.root))
    if a.before and a.drag and a.after:
        info = (jload(os.path.join(a.scr, 'run.json')) or {}) if a.scr else {}
        run = dict(scr=a.scr, before=a.before, drag=a.drag, after=a.after, cfg=info.get('config', {}),
                   plan=(info.get('flatten') or {}).get('plan') or {})
    else:
        run = find_run(root, a.scr)
    if not run:
        print('[offset] 쓸기 전 측정 · 쓸기 · 쓴 뒤 측정이 모두 있는 scr_flatten 이 없음 (scraper_pick 을 측정 → 쓸기 → 재측정까지 한 번 돌려야 함)')
        return 1
    out = run['after']
    ev = open(os.path.join(out, 'offset_events.log'), 'a', buffering=1, encoding='utf-8')
    log = lambda lv, m: ev.write(f"{datetime.now().astimezone().isoformat(timespec='milliseconds')} {lv} {m}\n")  # noqa: E731
    log('INFO', f'offset_report start {json.dumps({k: v for k, v in run.items() if k not in ("cfg", "plan")}, ensure_ascii=False)}')
    try:
        try:
            from paving_flatten.params import PARAMS
            cfg = dict(PARAMS, **run['cfg'])
        except Exception:  # noqa: BLE001
            cfg = dict(run['cfg'])
        floor_z = float(cfg.get('floor_z', 6.2))
        xs, zb, eb, T = surf(run['before'])
        planner, T_kind, knob, now_off = offset_setting(cfg, run.get('plan') or {}, run['cfg'])
        if planner == 'robust':   # robust 는 벽~벽 평균 Tw 에 맞춰 깎았다
            T = float((run.get('plan') or {}).get('T') or wall_mean(xs, zb))
        xa, za, ea, _ = surf(run['after'])
        m = dict(zip(xa, zip(za, ea)))
        keep = [i for i, x in enumerate(xs) if x in m]
        xs, zb = [xs[i] for i in keep], [zb[i] for i in keep]
        za, ea = [m[x][0] for x in xs], [m[x][1] for x in xs]
        sw = strokes(run['drag'])
        if not sw:
            raise RuntimeError(f'쓸기 줄(phase=drag) 없음: {run["drag"]}')
        rows, d_dir, iqr, n_dir = direct(xs, zb, za, ea, sw, T)
        best, scan = model_fit(xs, zb, za, sw, T, floor_z)
        cur = [r for r in scan if abs(r['drag'] - float(cfg.get('flat_drag_mm', 2.0))) < 1e-9]
        rep, n_rep = repeat_sigma(*a.repeat) if a.repeat else (None, 0)
        reasons = []
        if d_dir is not None and n_dir >= 3:
            rec = r05(d_dir)
            reasons.append(f'직접 추정 δ_direct {d_dir:.2f} mm (깎인 점 {n_dir}개, 사분위 {iqr[0]:.2f}~{iqr[1]:.2f}) → 0.5 단위 {rec:.1f}')
        else:
            rec = r05(best['drag'])
            reasons.append(f'깎인 점 {n_dir}개 (< 3) → 직접 추정 대신 모델 추정 δ_model {best["drag"]:.2f} → {rec:.1f}')
        if d_dir is not None and abs(d_dir - best['drag']) > 0.5:
            reasons.append(f'경고: δ_direct {d_dir:.2f} 와 δ_model {best["drag"]:.2f} 차이 > 0.5 → 쓸기 끝 더미 모양 가정 (PILE_H·PILE_SLOPE) 재검토')
        res = max(0.5, 2 * rep) if rep is not None else 0.5
        keep_cur = abs(rec - now_off) < res
        reasons.append(f'지금 offset {now_off:.1f} 과 차이 {rec - now_off:+.1f} → '
                       + (f'분해능 {res:.2f} 안 → 지금 값 유지' if keep_cur else f'분해능 {res:.2f} 밖 → {rec:.1f} 로 바꿀 것 ({knob})'))
        if rep is None:
            reasons.append('반복성 미측정 → 분해능을 0.5 mm 로 가정 (--repeat 로 같은 면 두 번 잰 폴더를 주면 계산)')
        final = now_off if keep_cur else rec
        bsd, asd = sd(zb), sd(za)
        result = dict(time=datetime.now().isoformat(timespec='seconds'), run={k: v for k, v in run.items() if k not in ('cfg', 'plan')}, T=round(T, 3),
                      planner=planner, T_kind=T_kind, knob=knob, current=now_off,
                      config={k: cfg.get(k) for k in ('flat_planner', 'flat_plan_dz', 'flat_finish_dz', 'flat_finish_up', 'flat_drag_mm', 'flat_end_margin')},
                      strokes=sw, direct=dict(delta=d_dir, iqr=iqr, n=n_dir, rows=rows),
                      model=dict(best_drag=best['drag'], best_rmse=best['rmse'], current_rmse=cur[0]['rmse'] if cur else None,
                                 scan=[dict(drag=r['drag'], rmse=r['rmse']) for r in scan]),
                      repeat=dict(sigma=rep, n=n_rep, dirs=a.repeat), sd_before=round(bsd, 3), sd_after=round(asd, 3),
                      mean_before=round(st.mean(zb), 3), mean_after=round(st.mean(za), 3), recommend=rec, final=final, reasons=reasons)
        with open(os.path.join(out, 'offset_report.json'), 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
        write_md(out, result)
        try:
            plot(out, xs, zb, za, T, sw, best, cur[0] if cur else None)
        except Exception as e:  # noqa: BLE001
            log('WARN', f'그림 실패 {e!r}')
        if not a.no_history:
            hp = os.path.join(root, 'offset_history.csv')
            new = not os.path.exists(hp)
            with open(hp, 'a', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                if new:
                    w.writerow(['time', 'after_dir', 'T', 'flat_plan_dz', 'flat_finish_dz', 'flat_finish_up', 'flat_end_margin',
                                'sd_before', 'sd_after', 'mean_before', 'mean_after', 'delta_direct', 'n_direct', 'delta_model', 'rmse_model', 'recommend',
                                'planner', 'flat_drag_mm'])
                w.writerow([result['time'], os.path.basename(out), result['T'], cfg.get('flat_plan_dz'), cfg.get('flat_finish_dz'), cfg.get('flat_finish_up'),
                            cfg.get('flat_end_margin'), result['sd_before'], result['sd_after'], result['mean_before'], result['mean_after'],
                            None if d_dir is None else round(d_dir, 3), n_dir, best['drag'], best['rmse'], rec, planner, cfg.get('flat_drag_mm')])
        for r_ in reasons:
            print('[offset]', r_)
        print(f'[offset] 쓰기 전 σ {bsd:.2f} → 쓴 뒤 σ {asd:.2f}, 평균 {st.mean(zb):.2f} → {st.mean(za):.2f}. 보고서 {out}/offset_report.md')
        log('INFO', f'end recommend {rec} final {final}')
        return 0
    except Exception as e:  # noqa: BLE001
        log('ERROR', repr(e))
        print(f'[offset] 오류: {e}')
        return 1


def write_md(out, r):
    d, mo = r['direct'], r['model']
    L = [f"# 쓸기 날 높이 offset 분석 ({r['time']})", '',
         f"- 쓰기 전 `{os.path.basename(r['run']['before'])}` · 쓸기 `{os.path.basename(r['run']['drag'])}` · 쓴 뒤 `{os.path.basename(r['run']['after'])}`",
         f"- 계획 {r['planner']}, T {r['T']:.2f} ({r['T_kind']}), 바꿀 값 `{r['knob']}` 지금 {r['current']:.1f}, 이번 설정 {r['config']}",
         f"- 쓰기 전 σ {r['sd_before']:.2f} (평균 {r['mean_before']:.2f}) → 쓴 뒤 σ {r['sd_after']:.2f} (평균 {r['mean_after']:.2f})", '',
         '## 결정', '', f"**offset {r['final']:.1f} mm** (권장 계산값 {r['recommend']:.1f})", ''] + [f'- {x}' for x in r['reasons']] + [
         '', '## 왜 이 방법인가', '',
         '- 자갈은 없어지지 않고 옮겨지므로, 고른 면의 높이는 지금 평균 T 이다. 깎이는 높이가 T 여야 남는 양이 모자란 곳에 딱 맞게 간다.',
         '- 날 높이와 깎이는 높이의 차이 δ (판 휨으로 날이 더 들어감 + 돌 꼭대기로 잰 T 의 편향 + 로봇 높이 오차) 를 실측해 offset = δ 로 둔다.',
         '- 직접 추정은 깎인 점만 보므로 모델 가정이 없다. 모델 추정은 전체 지도를 쓰지만 쏟은 더미 모양 가정에 기댄다. 그래서 직접 추정을 우선하고 모델은 확인용.',
         '', '## 쓸기 (실제로 지나간 값)', '', '| # | 이름 | x | 날 z |', '|---|---|---|---|']
    L += [f"| {s['k']} | {s['label']} | {s['x0']}→{s['x1']} | {s['z']:.2f} |" for s in r['strokes']]
    L += ['', f"## 직접 추정 (δ = 그 점을 지난 가장 낮은 날 − 쓴 뒤 높이)", '', '| x | 쓰기 전 | 쓴 뒤 | 가장 낮은 날 | δ | 사용 |', '|---|---|---|---|---|---|']
    L += [f"| {w['x']:.0f} | {w['before']:.2f} | {w['after']:.2f} | {'-' if w['blade_min'] is None else f'{w['blade_min']:.2f}'} | "
          f"{'-' if w['delta'] is None else f'{w['delta']:+.2f}'} | {w['why']} |" for w in d['rows']]
    L += ['', '## 모델 추정 (깎이는 높이 = 날 − δ 로 시뮬레이션, 쓴 뒤 측정과 RMSE)', '',
          f"- 가장 맞는 δ {mo['best_drag']:.2f} (RMSE {mo['best_rmse']:.2f} mm), 지금 flat_drag_mm 로는 RMSE {mo['current_rmse']}", '',
          '| δ | ' + ' | '.join(f"{s['drag']:g}" for s in mo['scan']) + ' |', '|---|' + '---|' * len(mo['scan']),
          '| RMSE | ' + ' | '.join(f"{s['rmse']:.2f}" for s in mo['scan']) + ' |', '',
          '그림: `offset_report.png`. 누적 비교: `logs/flatten/offset_history.csv` (돌아오는 쓸기 +up 같은 설정 비교는 같은 조건 실행끼리 쓴 뒤 σ 로).']
    with open(os.path.join(out, 'offset_report.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')


def plot(out, xs, zb, za, T, sw, best, cur):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
    plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 10})
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(xs, zb, 'o-', color='#c9a46a', label='쓰기 전')
    ax.plot(xs, za, 's-', color='#127a3a', label='쓴 뒤')
    if cur:
        ax.plot(xs, cur['pred'], '--', color='#2f6fd6', label=f"예상 (지금 δ {cur['drag']:g})")
    ax.plot(xs, best['pred'], ':', color='#7a3ab0', lw=2, label=f"예상 (가장 맞는 δ {best['drag']:g})")
    ax.axhline(T, color='#b33', ls='--', lw=1, label=f'T {T:.2f}')
    for s in sw:
        ax.plot([s['x0'], s['x1']], [s['z'], s['z']], color='#444', lw=1, alpha=.6)
        ax.annotate('', xy=(s['x1'], s['z']), xytext=(s['x0'], s['z']), arrowprops=dict(arrowstyle='->', color='#444', alpha=.6))
    ax.invert_xaxis()
    ax.set_xlabel('x (mm, 왼쪽 = 먼 쪽 벽)')
    ax.set_ylabel('z (mm)')
    ax.set_title('쓸기 전·후 높이와 날 높이 (회색 화살표)')
    ax.legend(fontsize=8, ncol=3)
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'offset_report.png'), dpi=130)
    plt.close(fig)


if __name__ == '__main__':
    raise SystemExit(main())
