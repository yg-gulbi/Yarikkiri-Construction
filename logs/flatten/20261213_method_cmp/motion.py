"""local / local_강건 계획의 쓸기 움직임을 지도 12개에서 보여줌.

출력 (이 폴더):
  fig_motion_<방법>.png : 지도별 처음·끝 단면 + 쓸기 순서(화살표, 색 = 깎는 높이 - 벽T)
  anim_<방법>.gif       : 12개 지도에서 날이 움직이며 모래가 옮겨지는 모습
보여주기 모델: δ 1.5, η 0.5 (모델 묶음 12개의 가운데). 계획은 plans_robust.json 그대로.
실행: PYTHONPATH=../20261213_sim_study:.:$PYTHONPATH python3 motion.py
"""
import json
import os
import statistics as st
import time
from datetime import datetime

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import animation, cm, colors  # noqa: E402

import methods as M0  # noqa: E402
from paving_flatten.plan_sweep import WALL_X, load_cap, simulate  # noqa: E402

from matplotlib import font_manager  # noqa: E402
_F = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font_manager.fontManager.addfont(_F)
plt.rcParams['font.family'] = font_manager.FontProperties(fname=_F).get_name()
plt.rcParams['axes.unicode_minus'] = False
HERE = M0.HERE
D, ETA = 1.5, 0.5
GX = list(range(WALL_X[0], WALL_X[1] + 1))
METHODS = ['local_강건', 'local']
NORM = colors.Normalize(-0.5, 1.5)
CMAP = cm.viridis


def real(sw):
    return [dict(s, cut=s['z'] - D, cap=load_cap(s['z'] - D, M0.C)) for s in sw]


def state(g0, sw, Tw, upto=None):
    g = list(g0)
    rs = real(sw)
    lost = simulate(g, rs, Tw, upto=upto, fill_eff=ETA)
    return g, lost, rs


def sd(g):
    return st.pstdev(g[M0.LO:M0.HI + 1])


def overview(plans, maps, meth, log):
    fig, axs = plt.subplots(4, 3, figsize=(18, 17))
    for ax, (name, g0) in zip(axs.flat, maps.items()):
        Tw = st.mean(g0)
        sw = plans[name][meth]
        g1, lost, rs = state(g0, sw, Tw)
        ax.fill_between(GX, 6.2, g0, color='#d9c9a3', alpha=0.6, label=f'처음 σ{sd(g0):.2f}')
        ax.plot(GX, g1, color='#c0392b', lw=1.8, label=f'끝 σ{sd(g1):.2f} 잃음{lost:.0f}')
        ax.axhline(Tw, color='k', ls=':', lw=0.8)
        top = max(max(g0), max(g1)) + 1.0
        step = 1.1
        for k, (s, r) in enumerate(zip(sw, rs)):
            y = top + step * (len(sw) - k)
            c = CMAP(NORM(s['cut'] - Tw))
            x1 = r.get('x1', s['x1'])
            ax.annotate('', xy=(x1, y), xytext=(s['x0'], y), arrowprops=dict(arrowstyle='->', color=c, lw=2.2))
            ax.text(min(s['x0'], x1) - 4, y, str(k + 1), ha='right', va='center', fontsize=8)
            ax.plot([s['x0'], s['x0']], [y, s['cut']], color=c, lw=0.5, ls=':')
        ax.set_title(f'{name}  ({len(sw)}번)', fontsize=11)
        ax.set_xlim(345, 670)
        ax.set_ylim(6, top + step * (len(sw) + 1))
        ax.axvline(WALL_X[0], color='gray', lw=2)
        ax.axvline(WALL_X[1], color='gray', lw=2)
        ax.legend(loc='lower left', fontsize=8)
        log.write(f'  {meth} {name}: n {len(sw)} sd {sd(g0):.2f}->{sd(g1):.2f} lost {lost:.1f}\n')
    sm = cm.ScalarMappable(norm=NORM, cmap=CMAP)
    fig.colorbar(sm, ax=axs, shrink=0.4, label='깎는 높이 - 벽T (mm)')
    fig.suptitle(f'{meth} 쓸기 순서 (위 화살표: 1번부터 아래로, 점선 = 출발점의 깎는 높이) / 보여주기 모델 δ{D} η{ETA}', fontsize=14)
    out = os.path.join(HERE, f'fig_motion_{meth}.png')
    fig.savefig(out, dpi=90)
    plt.close(fig)
    return out


def anim(plans, maps, meth, log, per=10):
    frames = []
    nmax = max(len(plans[n][meth]) for n in maps)
    for k in range(nmax):
        for j in range(per + 1):
            frames.append((k, j / per))
    frames += [(nmax, 1.0)] * 8
    fig, axs = plt.subplots(4, 3, figsize=(15, 12))
    fig.subplots_adjust(hspace=0.45, top=0.92)

    def draw(f):
        k, t = f
        for ax, (name, g0) in zip(axs.flat, maps.items()):
            ax.clear()
            Tw = st.mean(g0)
            sw = plans[name][meth]
            ax.fill_between(GX, 6.2, g0, color='#d9c9a3', alpha=0.35)
            if k >= len(sw):
                g, lost, _ = state(g0, sw, Tw)
                lbl = '끝'
            else:
                s = sw[k]
                x = s['x0'] + (s['x1'] - s['x0']) * t
                g, lost, rs = state(g0, sw, Tw, upto=(k, x))
                xe = rs[k].get('x1', s['x1'])
                if (s['x1'] - s['x0']) * (x - xe) > 0:
                    x = xe
                c = CMAP(NORM(s['cut'] - Tw))
                ax.plot([x, x], [s['z'], s['z'] + 6], color=c, lw=4)
                ax.plot([x], [s['cut']], marker='v', color=c)
                ax.annotate('', xy=(s['x1'], 20.5), xytext=(s['x0'], 20.5), arrowprops=dict(arrowstyle='->', color=c, lw=1.5))
                lbl = f'{k + 1}/{len(sw)}번'
            ax.plot(GX, g, color='#8b5a2b', lw=1.6)
            ax.axhline(Tw, color='k', ls=':', lw=0.8)
            ax.set_xlim(350, 664)
            ax.set_ylim(6, 22)
            ax.set_title(f'{name}  {lbl}  σ{sd(g):.2f} 잃음{lost:.0f}', fontsize=10)

    a = animation.FuncAnimation(fig, draw, frames=frames)
    fig.suptitle(f'{meth}: 날(세로 막대)의 움직임, 위 화살표 = 이번 쓸기 방향, 색 = 깎는 높이 / 모델 δ{D} η{ETA}', fontsize=13)
    out = os.path.join(HERE, f'anim_{meth}.gif')
    a.save(out, writer=animation.PillowWriter(fps=8))
    plt.close(fig)
    log.write(f'  {meth} gif frames {len(frames)}\n')
    return out


def main():
    t0 = time.time()
    log = open(os.path.join(HERE, 'run.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} motion start, model d {D} eta {ETA}, methods {METHODS}\n")
    try:
        plans = json.load(open(os.path.join(HERE, 'plans_robust.json'), encoding='utf-8'))
        maps = M0.study.maps()
        for meth in METHODS:
            print(overview(plans, maps, meth, log))
            print(anim(plans, maps, meth, log))
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} motion end {time.time() - t0:.0f}s\n")
        log.close()


if __name__ == '__main__':
    main()
