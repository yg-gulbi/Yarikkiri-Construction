"""윗면 측정(surface_probe) 결과를 x 방향으로 보여 준다 (2026-12-13, 사용자: "높이 체크 결과를 먼저 보여 주는 것부터").

y 방향은 모른다(한 줄, y −121.5). x 방향으로 점마다 목표 높이 T 보다 얼마나 높은지·낮은지(e = z − T)와
남는 양·모자란 양(단면적, mm², 날 폭 1 mm 당)을 계산해 로그 폴더에 표(surface_report.md)와 그림(surface_report.png)으로 남긴다.

  T: 측정 구간의 사다리꼴 평균 (점 간격이 고르지 않아도 부피가 맞도록). 빈 곳(바닥까지 닿지 않음)은 floor_z + 1 로 넣는다.
  들어간 깊이: 닿은 z − 최저 z. 측정하면서 모래를 누른 깊이.

실행: ros2 run paving_flatten surface_report [로그 폴더]   (생략하면 가장 최근 *_s04_surf)
surface_probe 가 끝날 때도 자동으로 부른다.
"""
import glob
import json
import os
import sys

LOG_ROOT = os.path.expanduser('~/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten')
WALLS = (354.6, 659.4)   # 실제 벽 x (맵 −7.5 mm 어긋남, 사용자 실측 2026-12-13)
TOL = 0.5                # |e| 이 값 이하면 맞음


def trap_mean(xs, zs):
    pts = sorted(zip(xs, zs))
    area = sum((x2 - x1) * (z1 + z2) / 2 for (x1, z1), (x2, z2) in zip(pts, pts[1:]))
    return area / (pts[-1][0] - pts[0][0])


def signed_areas(xs, es):
    """e(x) 를 점 사이 직선으로 보고 양(+)·음(−) 넓이를 따로 적분. 부호가 바뀌는 칸은 0 지점에서 나눈다."""
    pts = sorted(zip(xs, es))
    pos = neg = 0.0
    for (x1, e1), (x2, e2) in zip(pts, pts[1:]):
        if e1 * e2 >= 0:
            a = (x2 - x1) * (e1 + e2) / 2
            pos, neg = (pos + a, neg) if a >= 0 else (pos, neg + a)
        else:
            xc = x1 + (x2 - x1) * e1 / (e1 - e2)
            a1, a2 = (xc - x1) * e1 / 2, (x2 - xc) * e2 / 2
            pos += max(a1, 0) + max(a2, 0)
            neg += min(a1, 0) + min(a2, 0)
    return pos, neg


def analyze(d):
    summ = json.load(open(os.path.join(d, 'summary.json')))
    cfg = json.load(open(os.path.join(d, 'run.json'))).get('config', {})
    floor_z = float(cfg.get('floor_z', 6.2))
    rows = []
    for p in summ['points']:
        zc = p.get('z_contact')
        if zc is None and p.get('stop_reason') not in (None, 'floor'):
            continue   # 힘으로 멈췄는데 닿은 높이를 못 정함 = 측정 실패 → 빈 곳(7.2)으로 넣지 않고 뺀다 (2026-12-13, E17 x 465)
        empty = zc is None
        z = floor_z + 1.0 if empty else zc
        pen = None if empty or p.get('z_min') is None else zc - p['z_min']
        rows.append(dict(x=p['x'], z=z, empty=empty, stop=p.get('stop_reason'), pen=pen))
    rows.sort(key=lambda r: -r['x'])
    xs, zs = [r['x'] for r in rows], [r['z'] for r in rows]
    T = trap_mean(xs, zs)
    for r in rows:
        r['e'] = r['z'] - T
    pos, neg = signed_areas(xs, [r['e'] for r in rows])
    return dict(dir=d, floor_z=floor_z, T=T, rows=rows, pos=pos, neg=neg, span=(min(xs), max(xs)))


def label(e):
    return '맞음' if abs(e) <= TOL else ('남음' if e > 0 else '모자람')


def write_md(a):
    L = [f"# 윗면 x 방향 결과 — {os.path.basename(a['dir'])}", '',
         f"- 목표 T (사다리꼴 평균, x {a['span'][0]:.0f}~{a['span'][1]:.0f}) = **{a['T']:.2f} mm** (스터드 위 {a['T'] - a['floor_z']:.1f} mm)",
         f"- 남는 양 {a['pos']:.0f} mm², 모자란 양 {-a['neg']:.0f} mm² (날 폭 1 mm 당 단면적. y 방향은 모름)",
         f"- ±{TOL} mm 안을 '맞음'으로 봄", '',
         '| x | 윗면 z | e = z − T | 판정 | 멈춘 이유 | 측정 중 들어간 깊이 |', '|---|---|---|---|---|---|']
    for r in a['rows']:
        z = f"≤ {r['z']:.2f} (빈 곳)" if r['empty'] else f"{r['z']:.2f}"
        pen = '-' if r['pen'] is None else f"{r['pen']:.2f}"
        L.append(f"| {r['x']:.0f} | {z} | {r['e']:+.2f} | {label(r['e'])} | {r['stop']} | {pen} |")
    pens = [r['pen'] for r in a['rows'] if r['pen'] is not None]
    if pens:
        L += ['', f"측정 중 들어간 깊이: 평균 {sum(pens) / len(pens):.2f}, 최대 {max(pens):.2f} mm. "
              f"이 값이 크면 측정이 모래를 눌러 윗면이 바뀐 것이다."]
    L += ['', '계산: surface_report.py (summary.json 의 z_contact, z_min). 그림: surface_report.png']
    open(os.path.join(a['dir'], 'surface_report.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    return '\n'.join(L)


def plot(a):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
    plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 10})
    rows = sorted(a['rows'], key=lambda r: r['x'])
    xs, zs, T = [r['x'] for r in rows], [r['z'] for r in rows], a['T']
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.fill_between(xs, zs, T, where=[z >= T for z in zs], interpolate=True, color='#f47230', alpha=0.25, lw=0, label='남음')
    ax.fill_between(xs, zs, T, where=[z < T for z in zs], interpolate=True, color='#257de0', alpha=0.25, lw=0, label='모자람')
    ax.axhline(T, color='#555', lw=1, ls='--')
    ax.annotate(f'T {T:.2f}', (xs[-1], T), xytext=(4, 3), textcoords='offset points', fontsize=8, color='#555')
    ax.plot(xs, zs, color='#333', lw=1.4, zorder=3)
    for r in rows:
        ax.plot(r['x'], r['z'], marker='s' if r['empty'] else 'o', ms=6, mfc='white' if r['empty'] else '#333',
                mec='#333', zorder=4)
        ax.annotate(f"{r['e']:+.1f}", (r['x'], r['z']), xytext=(0, 7 if r['e'] >= 0 else -13), textcoords='offset points',
                    ha='center', fontsize=8, color='#333')
    for w in WALLS:
        ax.axvline(w, color='#888', lw=1.5)
    ax.axhspan(a['floor_z'] - 1, a['floor_z'], color='#eee', zorder=0)
    ax.set_xlim(WALLS[1] + 8, WALLS[0] - 8)
    ax.set_xlabel('x (mm) — 왼쪽 먼 쪽 벽 659.4, 오른쪽 가까운 쪽 벽 354.6 (실측 기준)')
    ax.set_ylabel('윗면 z (mm)')
    ax.set_title(f"윗면 x 방향: 남는 양 {a['pos']:.0f} mm², 모자란 양 {-a['neg']:.0f} mm² (빈 곳 □ = 상한)", fontsize=10)
    ax.legend(loc='upper right', fontsize=8, frameon=False, ncol=2)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(a['dir'], 'surface_report.png'), dpi=150)
    plt.close(fig)


def report(d):
    a = analyze(d)
    text = write_md(a)
    try:
        plot(a)
    except Exception as ex:  # noqa: BLE001  그림 실패는 표에 영향 없음
        print(f'[report] 그림 실패: {ex}')
    return text


def main(args=None):
    argv = [v for v in sys.argv[1:] if not v.startswith('--ros-args')]
    d = argv[0] if argv else max(glob.glob(os.path.join(LOG_ROOT, '*_s04_surf')), default=None)
    if not d:
        print('[report] *_s04_surf 로그 없음')
        return 1
    print(report(d))
    return 0


if __name__ == '__main__':
    sys.exit(main())
