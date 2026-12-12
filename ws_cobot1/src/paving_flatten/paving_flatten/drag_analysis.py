"""drag_probe 로그 분석: 공중 기준선 빼기 + 두 힘 신호 비교 (4단계, 2026-12-12).

신호 A: 컨트롤러 external_tcp_force (ext_*). x≈565 를 경계로 추정 방식이 바뀌어 공중에서도 Fx 가 4 N 뛴다
        → 경계 칸(BOUNDARY)을 뺀다.
신호 B: 관절 외부 토크로 계산한 힘 (jw_*, 없으면 q·tq 로 core.joint_wrench 계산).

줄마다 출발 직전 정지 값(phase=base)을 빼고, 당기는 동안(phase=drag) 샘플을 x 칸(bin_mm)으로 평균한다.
시작 skip_mm 은 들어가는 구간, 끝 end_skip_mm 은 감속 구간이라 뺀다. 깊이 0 줄들의 칸 평균이 공중 기준선이고, 자갈 줄은 칸마다 이를 뺀다.

실행 (기존 로그 재분석): ros2 run paving_flatten drag_analyze <로그 폴더> [...]
  → 폴더마다 analysis.json 을 쓰고 요약을 출력한다.
"""
import csv
import json
import math
import os
import statistics as st
import sys

from paving_flatten import core

BOUNDARY = (555.0, 575.0)   # 신호 A 를 뺄 x 구간 (mm). 공중 6줄 모두 x 560~565 에서 계단
FT = ['fx', 'fy', 'fz', 'mx', 'my', 'mz']


def _f(v):
    return float(v) if v not in ('', None) else None


def _wrench_b(row, tcp_mm):
    if row.get('jw_fx') not in (None, ''):
        return [_f(row[f'jw_{a}']) for a in FT]
    if row.get('q1') not in (None, '') and row.get('tq1') not in (None, ''):
        return core.joint_wrench([_f(row[f'q{i}']) for i in range(1, 7)],
                                 [_f(row[f'tq{i}']) for i in range(1, 7)], tcp_mm)
    return None


def analyze_rows(rows, cfg, bin_mm=5.0, skip_mm=20.0, end_skip_mm=10.0, min_fx=0.2, tcp_mm=453.5, labels=None,
                 length_mm=None):
    """rows: samples.csv 의 dict 행. cfg: core.resistance 용 {'force':{'sign'}, 'plate':{'tcp_offset_y'}}.
    labels: 줄 순서대로 자갈 배치 이름표 (있으면 이름표별 y_c 를 묶는다, 5단계).
    min_fx: 줄 평균 R 이 이보다 작으면 y_c 를 내지 않는다. 0.2 N: 실측 a = 0.20 N/mm 에서 절반 배치 2 mm ≈ 0.35 N 이라 0.5 는 너무 높다."""
    sig = {'A': lambda r: [_f(r[f'ext_{a}']) for a in FT], 'B': lambda r: _wrench_b(r, tcp_mm)}
    strokes = {}
    for r in rows:
        strokes.setdefault(int(r['stroke']), []).append(r)
    prof = {}   # (stroke, signal) → {bin: [R, M] 평균}
    info = {}
    for k, rs in sorted(strokes.items()):
        base = [r for r in rs if r['phase'] == 'base']
        drag = [r for r in rs if r['phase'] == 'drag']
        if not base or len(drag) < 10:
            continue
        # 시작·끝은 실제 출발 위치(정지 기준값을 잡은 x)와 명령 길이로 정한다. 응답이 끊겨 첫·끝 샘플이 늦게/일찍
        # 찍히면 샘플 x 로는 진입 구간을 잘못 잡는다 (실기 174230: 공중 줄 샘플이 x 603~536 만 있음)
        x0 = st.mean(_f(r['tcp_x']) for r in base)
        x1 = x0 - length_mm if length_mm else _f(drag[-1]['tcp_x'])
        info[k] = {'x_first_sample': _f(drag[0]['tcp_x']), 'x_last_sample': _f(drag[-1]['tcp_x']),
                   'depth': _f(drag[0]['depth']), 'label': labels[k - 1] if labels and k <= len(labels) else '', 'z': st.mean(_f(r['tcp_z']) for r in drag),
                   'x_start': x0, 'x_end': _f(drag[-1]['tcp_x'])}
        for name, get in sig.items():
            bw = [get(r) for r in base]
            if any(w is None for w in bw):
                continue
            tare = [st.mean(w[i] for w in bw) for i in range(6)]
            bins = {}
            for r in drag:
                x = _f(r['tcp_x'])
                if abs(x - x0) < skip_mm or abs(x - x1) < end_skip_mm:
                    continue
                w = get(r)
                if w is None:
                    continue
                R, M = core.resistance(cfg, w, tare, -1)
                bins.setdefault(math.floor(x / bin_mm) * bin_mm, []).append((R, M))
            prof[(k, name)] = {b: (st.mean(v[0] for v in vs), st.mean(v[1] for v in vs)) for b, vs in bins.items()}
    air = [k for k in info if info[k]['depth'] == 0]
    out = {'bin_mm': bin_mm, 'skip_mm': skip_mm, 'end_skip_mm': end_skip_mm, 'boundary_excluded_A': list(BOUNDARY), 'strokes': info,
           'air_strokes': air, 'signals': {}}
    if not air:
        out['note'] = '깊이 0 (공중) 줄이 없어 기준선을 뺄 수 없음'
        return out
    for name in ('A', 'B'):
        if not any((k, name) in prof for k in air):
            continue
        keep = (lambda b: not (BOUNDARY[0] <= b < BOUNDARY[1])) if name == 'A' else (lambda b: True)
        airp = [prof[(k, name)] for k in air if (k, name) in prof]
        common = set.intersection(*[set(p) for p in airp])
        base_line = {b: (st.mean(p[b][0] for p in airp), st.mean(p[b][1] for p in airp)) for b in common}
        s_out = {}
        if len(airp) >= 2:
            d = [airp[0][b][0] - airp[1][b][0] for b in common if keep(b)]
            s_out['air_repeat_sd'] = st.pstdev(d) / math.sqrt(2) if len(d) > 1 else None
            for side, cond in (('x_lo', lambda b: b < BOUNDARY[0]), ('x_hi', lambda b: b >= BOUNDARY[1])):
                dd = [airp[0][b][0] - airp[1][b][0] for b in common if keep(b) and cond(b)]
                s_out[f'air_repeat_sd_{side}'] = st.pstdev(dd) / math.sqrt(2) if len(dd) > 1 else None
        per = {}
        for k in info:
            if k in air or (k, name) not in prof:
                continue
            bs = [b for b in prof[(k, name)] if b in base_line and keep(b)]
            if len(bs) < 3:
                continue
            R = [prof[(k, name)][b][0] - base_line[b][0] for b in bs]
            M = [prof[(k, name)][b][1] - base_line[b][1] for b in bs]
            rm, mm = st.mean(R), st.mean(M)
            per[k] = {'depth': info[k]['depth'], 'label': info[k]['label'], 'z': info[k]['z'], 'n_bins': len(bs), 'R_mean': rm,
                      'R_sd': st.pstdev(R), 'R_se': st.pstdev(R) / math.sqrt(len(R)),
                      'y_c': core.y_centroid(rm, mm, min_fx)}
        s_out['strokes'] = per
        by = {}
        for v in per.values():
            by.setdefault(v['depth'], []).append(v['R_mean'])
        s_out['by_depth'] = {d: {'n': len(v), 'R_mean': st.mean(v), 'R_sd': st.pstdev(v) if len(v) > 1 else None}
                             for d, v in sorted(by.items())}
        lab = {}
        for v in per.values():
            if v['label'] and v['y_c'] is not None:
                lab.setdefault(v['label'], []).append(v['y_c'])
        if lab:
            s_out['y_c_by_label'] = {n: {'n': len(v), 'mean': st.mean(v), 'sd': st.pstdev(v) if len(v) > 1 else None,
                                         'values': v} for n, v in lab.items()}
        if len(by) >= 2:
            xs = [v['depth'] for v in per.values()]
            ys = [v['R_mean'] for v in per.values()]
            mx, my = st.mean(xs), st.mean(ys)
            sxx = sum((x - mx) ** 2 for x in xs)
            if sxx > 0:
                a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
                res = [y - (my + a * (x - mx)) for x, y in zip(xs, ys)]
                se = math.sqrt(sum(e * e for e in res) / (len(xs) - 2) / sxx) if len(xs) > 2 else None
                s_out['gain_n_per_mm'] = a
                s_out['gain_se'] = se
                # 자갈을 다시 펼 때의 흩어짐이 잔차에 들어가려면 깊이 2개 이상에서 반복 줄이 있어야 한다
                rep_ok = sum(1 for v in by.values() if len(v) >= 2) >= 2
                s_out['gain_significant'] = (se is not None and se > 0 and abs(a) > 2 * se) if rep_ok else None
        out['signals'][name] = s_out
    return out


def analyze_dir(d, **kw):
    with open(os.path.join(d, 'samples.csv'), encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    conf = {}
    try:
        with open(os.path.join(d, 'run.json'), encoding='utf-8') as f:
            conf = json.load(f).get('config', {})
    except (OSError, ValueError):
        pass
    cfg = {'force': {'sign': conf.get('force_sign', 1)}, 'plate': {'tcp_offset_y': conf.get('tcp_offset_y', 0.0)}}
    res = analyze_rows(rows, cfg, skip_mm=conf.get('skip_mm', 20.0), labels=conf.get('labels') or None,
                       length_mm=conf.get('length_mm'), **kw)
    with open(os.path.join(d, 'analysis.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=2, default=str)
    return res


def summary_lines(res):
    lines = []
    for name, s in res.get('signals', {}).items():
        lab = 'A 컨트롤러' if name == 'A' else 'B 관절토크'
        rep = s.get('air_repeat_sd')
        if rep is None:
            lines.append(f"[{lab}] 공중 줄 1개 (반복 σ 없음)")
        else:
            lo, hi = s.get('air_repeat_sd_x_lo'), s.get('air_repeat_sd_x_hi')
            parts = [f"x<{BOUNDARY[0]:.0f}: {lo:.2f}" if lo is not None else f"x<{BOUNDARY[0]:.0f}: 칸 부족",
                     f"x≥{BOUNDARY[1]:.0f}: {hi:.2f}" if hi is not None else f"x≥{BOUNDARY[1]:.0f}: 칸 부족"]
            part = f" ({', '.join(parts)})"
            lines.append(f"[{lab}] 공중 반복 σ {rep:.2f} N{part}")
        for d, v in s.get('by_depth', {}).items():
            sd = f" ±{v['R_sd']:.2f}" if v['R_sd'] is not None else ''
            lines.append(f"  깊이 {d}: 저항 {v['R_mean']:+.2f}{sd} N (줄 {v['n']})")
        if 'gain_n_per_mm' in s:
            se = s.get('gain_se')
            sig = s.get('gain_significant')
            verdict = '반복 줄 부족, 판정 보류' if sig is None else ('유의' if sig else '유의하지 않음')
            lines.append(f"  기울기 {s['gain_n_per_mm']:+.2f} N/mm" + (f" (±{se:.2f}, {verdict})" if se else f" ({verdict})"))
        for n, v in s.get('y_c_by_label', {}).items():
            sd = f" σ {v['sd']:.1f}" if v['sd'] is not None else ''
            lines.append(f"  배치 {n}: y_c 평균 {v['mean']:+.1f} mm{sd} (줄 {v['n']}: {', '.join(f'{x:+.1f}' for x in v['values'])})")
    if res.get('note'):
        lines.append(res['note'])
    return lines


def main(args=None):
    dirs = [a for a in sys.argv[1:] if not a.startswith('-')]
    if not dirs:
        print('사용: drag_analyze <drag_probe 로그 폴더> [...]')
        sys.exit(2)
    for d in dirs:
        res = analyze_dir(d)
        print(f'== {d}')
        for ln in summary_lines(res):
            print(ln)


if __name__ == '__main__':
    main()
