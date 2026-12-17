"""쓸기 시뮬레이션 보기: 지도마다 X(x 만)·R4(y→x) 를 실제 계획 함수로 계획하고, 쓸기마다의 모래 지도를 담은 sim_view.html 을 만든다 (2026-12-15).
모래 거동은 12가지 가정 중 하나 (δ 0, 채움 0.5). 실행: python3 sim_view.py ['더미_13|tilt|2' ...]  로그 sim_view.log"""
import base64, json, os, sys, time
from datetime import datetime
from multiprocessing import Pool
import r3_scale as S, r3_yplan as R
import numpy as np
from paving_flatten import plan_y as P, sweep_model2d as M
from paving_flatten.plan_sweep import ROBUST_ENS
from paving_flatten.roller_plan import build_plan_roller, roller_to_xz
from paving_flatten.sweep_model import load_cap
HERE = R.HERE
E = ROBUST_ENS.index((0.0, 0.5))
KN = dict(flat='좌우 차 없음', tilt='한쪽으로 기욺', side='벽 옆 더미', ridge='가운데 볼록/오목')
MAPS = ['더미_05|tilt|3', '실측_161536_끝미측정|tilt|2', '더미_09|ridge|3', '더미골_09|side|3', '비탈계단_05|tilt|3', '무작위_05|flat|1', '무작위_05|side|3']
NOTE = {'더미_09|ridge|3': 'R4에서 가장 많이 좋아진 지도', '무작위_05|side|3': 'R4에서 가장 나빠진 지도', '무작위_05|flat|1': 'y 쓸기가 필요 없는 지도'}


def enc(G):
    return base64.b64encode(np.round(G[1::3, 1::3] * 100).astype('<i2').tobytes()).decode()


def carried(g, s, T):
    """날이 지나는 칸마다 날 앞에 실린 양 합 (mm³). plan_y.sim_lines 앞부분과 같은 식 (그림용)."""
    cut, cap, eta = s['z'], load_cap(s['z'], R.C), 0.5
    if s['axis'] == 'y':
        b = P.band(s['xc'], lo=M.WALL_X[0], hi=M.WALL_X[1]); L = g[:, M.ix(b[0]):M.ix(b[-1]) + 1].T; p0, p1 = M.iy(s['y0']), M.iy(s['y1'])
    else:
        b = P.band(0.0); L = g[M.iy(b[0]):M.iy(b[-1]) + 1]; p0, p1 = M.ix(s['x0']), M.ix(s['x1'])
    c, out = np.zeros(len(L)), []
    for i in range(p0, p1 + (1 if p1 >= p0 else -1), 1 if p1 >= p0 else -1):
        h = L[:, i]; hi = h > cut
        c = np.where(hi, np.minimum(c + h - cut, cap), c - np.where(h < min(T, cut), np.minimum(min(T, cut) - h, c) * eta, 0.0))
        out.append(round(float(c.sum())))
    return out


def one(name):
    b, k, q = name.split('|')
    H = np.array(json.load(open(os.path.join(HERE, 'maps2d.json')))[f'{b}|{k}']); H = H if k == 'flat' else S.scaled(H, int(q))
    m = M.measure(H.tolist()); T = float(H.mean())
    xs, zs, _ = roller_to_xz(m['lanes'], [(x, max(7.2, z)) for x, z in m['points']])
    out = dict(name=f"{b} · {KN[k]}" + ('' if k == 'flat' else f' ×{q}'), note=NOTE.get(name, ''), T=round(T, 2), lanes=sorted(m['lanes']), pts=[p[0] for p in m['points']], runs=[])
    for sw in (R.xplan(xs, zs), build_plan_roller(m['lanes'], m['points'], R.C)[0]):
        G, tot, L = P.ensemble(H), 0.0, []
        st, sd = [enc(H)], [round(float(P.flat2d(G)[E]), 3)]
        for s in sw:
            s = dict(s, axis=s.get('axis', 'x')); ca = carried(G[E].copy(), s, T)
            tot += float(P.apply(G, s, T, R.C)[E])
            st.append(enc(G[E])); sd.append(round(float(P.flat2d(G)[E]), 3))
            a, z = ('y0', 'y1') if s['axis'] == 'y' else ('x0', 'x1')
            L.append(dict(ax=s['axis'], a=s[a], b=s[z], xc=s.get('xc'), z=s['z'], carry=ca, lost=round(tot / 1000, 2)))
        out['runs'].append(dict(sw=L, st=st, sd=sd))
    return out


if __name__ == '__main__':
    t0 = time.time(); maps = sys.argv[1:] or MAPS
    with open(os.path.join(HERE, 'sim_view.log'), 'a', encoding='utf-8') as log:
        log.write(f'start {datetime.now():%F %T} maps {maps} 가정 {ROBUST_ENS[E]} drag {R.C["flat_drag_mm"]}\n'); log.flush()
        try:
            with Pool(min(len(maps), 8)) as p: D = p.map(one, maps, chunksize=1)
            t = open(os.path.join(HERE, 'sim_view_template.html'), encoding='utf-8').read()
            open(os.path.join(HERE, 'sim_view.html'), 'w', encoding='utf-8').write(t.replace('/*DATA*/null', json.dumps(D, ensure_ascii=False)))
            for d in D:
                l = f"{d['name']}: " + ' / '.join(f"{n} σ {r['sd'][0]}→{r['sd'][-1]} 쓸기 {len(r['sw'])} (y {sum(s['ax'] == 'y' for s in r['sw'])}) 잃음 {r['sw'][-1]['lost'] if r['sw'] else 0} cm3" for n, r in zip(('X', 'R4'), d['runs']))
                print(l); log.write(l + '\n')
        except Exception as e:
            log.write(f'ERROR {e!r}\n'); raise
        finally:
            log.write(f'end {datetime.now():%F %T} {time.time() - t0:.0f}s\n')
