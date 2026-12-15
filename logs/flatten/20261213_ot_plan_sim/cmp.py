"""계획 방식 비교: greedy(이전) vs ot(토량곡선 + 한 번 상한). 실행: python3 cmp.py (ROS 환경 source 후)."""
from datetime import datetime
from paving_flatten.scraper_pick import PARAMS
from paving_flatten.surface_report import analyze
from paving_flatten.plan_sweep import build_sweeps, grid, simulate, WALL_X
L = '/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/'
print(datetime.now().isoformat(), '계획 방식 비교 (비탈 더미 모델, 마무리 왕복 T+2/T+3)')


def run(d, show=False, **kw):
    a = analyze(L + d); xs = [r['x'] for r in a['rows']]; zs = [r['z'] for r in a['rows']]; T = a['T']
    c = dict(PARAMS, **kw); sw, info = build_sweeps(xs, zs, T, c); g = grid(xs, zs); sw = [dict(s) for s in sw]; lost = simulate(g, sw, T)
    pz = [max(7.2, g[int(x) - WALL_X[0]]) for x in xs]; m = sum(pz) / len(pz); sd = (sum((v - m) ** 2 for v in pz) / len(pz)) ** .5
    plan = [s for s in sw if not s['label'].startswith('finish')]
    travel = sum(abs(s['x1'] - s['x0']) for s in sw)
    print(f"  {kw} 상한 {info['load_cap']:.0f} mm² | 계획 {len(plan)}번 + 마무리 {len(sw) - len(plan)} | 날 이동 {travel:.0f} mm | σ {sd:.2f} 평균 {m:.2f} 잃음 {lost:.0f}"
          f" 넘침 {sum(s.get('overflow', 0) for s in sw):.0f} | ±0.5 밖", ' '.join(f'{x:.0f}:{v - T:+.1f}' for x, v in zip(xs, pz) if abs(v - T) > 0.5))
    if show:
        for s in sw:
            print('     ', s['label'], s['x0'], '→', s['x1'], 'cap', round(s['cap']), '넘침', s.get('overflow', 0))


for d in ['20261213_155043_s04_surf', '20261213_161536_s04_surf']:
    a = analyze(L + d); zs = [r['z'] for r in a['rows']]; m = sum(zs) / len(zs)
    print(d, f"T {a['T']:.2f} 처음 σ {(sum((v - m) ** 2 for v in zs) / len(zs)) ** .5:.2f}")
    run(d, flat_planner='greedy')
    run(d, show=True, flat_planner='ot')
    run(d, flat_planner='ot', flat_max_load=1e9)
    run(d, flat_planner='ot', flat_max_load=100)
    run(d, flat_planner='ot', flat_finish_n=0)
    run(d, flat_planner='greedy', flat_finish_n=0)
