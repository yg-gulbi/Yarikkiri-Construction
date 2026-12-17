"""R1: 2D 시험 지도 생성 (2026-12-15). x 단면 112개(연구 12 + 시나리오 100) × y 변형 4종 = 448개.

y 변형 (인도 폭 방향, y = 인도 가운데 기준 −40~+40):
  flat   : y 로 같음 (x 단면 그대로) — 1차원 결과와 비교용
  tilt   : 한쪽이 높은 기울기, 좌우 차 1~3 mm (x 를 따라 크기가 천천히 바뀜)
  side   : 한쪽 벽 옆 더미 (높이 1.5~3, x 폭 40~100, y 폭 15~30)
  ridge  : 가운데 볼록(+) 또는 오목(−) 1~2 mm
모든 지도에 잔요철 N(0, 0.2) (y·x 3 mm 평균). 부피(평균 높이)는 x 단면과 같게 맞춤 → 목표 높이 비교 가능.
실행: python3 maps2d.py → maps2d.json (이름: [x단면, 변형, H]), maps2d.png, maps2d.log
"""
import json
import math
import os
import random
import sys
import time
from datetime import datetime

O = '/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten'
sys.path[:0] = [f'{O}/20261213_sim_study', f'{O}/20261213_method_cmp']
import study   # noqa: E402
from paving_flatten import sweep_model2d as M   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = ('flat', 'tilt', 'side', 'ridge')


def smooth(H, k=1):
    out = [list(r) for r in H]
    for i in range(M.NY):
        for j in range(M.NX):
            v = [H[a][b] for a in range(max(0, i - k), min(M.NY, i + k + 1)) for b in range(max(0, j - k), min(M.NX, j + k + 1))]
            out[i][j] = sum(v) / len(v)
    return out


def make(g1, kind, rnd):
    H = [list(g1) for _ in range(M.NY)]
    ys = range(M.WALL_Y[0], M.WALL_Y[1] + 1)
    if kind == 'tilt':
        a, ph, sg = rnd.uniform(1.0, 3.0), rnd.uniform(0, 6.28), rnd.choice((-1, 1))
        for y in ys:
            for j in range(M.NX):
                amp = a * (0.6 + 0.4 * math.sin(j / 60.0 + ph))
                H[M.iy(y)][j] += sg * amp * y / 80.0
    elif kind == 'side':
        h, xc, wx, wy = rnd.uniform(1.5, 3.0), rnd.uniform(400, 620), rnd.uniform(40, 100), rnd.uniform(15, 30)
        yw = rnd.choice((-40, 40))
        for y in ys:
            for j in range(M.NX):
                x = j + M.WALL_X[0]
                H[M.iy(y)][j] += h * math.exp(-((x - xc) / (wx / 2)) ** 2) * math.exp(-((y - yw) / wy) ** 2)
    elif kind == 'ridge':
        a = rnd.choice((-1, 1)) * rnd.uniform(1.0, 2.0)
        for y in ys:
            for j in range(M.NX):
                H[M.iy(y)][j] += a * (1 - (y / 40.0) ** 2) - a * 2 / 3
    noise = [[rnd.gauss(0, 0.2 * 3) for _ in range(M.NX)] for _ in range(M.NY)]   # 3×3 평균 → σ ≈ 0.2
    noise = smooth(noise)
    for i in range(M.NY):
        for j in range(M.NX):
            H[i][j] += noise[i][j]
    d = sum(g1) / len(g1) - M.volume(H) / (M.NX * M.NY)
    return [[round(v + d, 4) for v in r] for r in H]


def main():
    t0 = time.time()
    log = open(os.path.join(HERE, 'maps2d.log'), 'a', encoding='utf-8')
    log.write(f"{datetime.now().isoformat(timespec='seconds')} maps2d start, kinds {KINDS}, seed 2026\n")
    try:
        prof = dict(study.maps())
        prof.update(json.load(open(f'{O}/20261213_method_cmp/scen100_maps.json', encoding='utf-8')))
        rnd = random.Random(2026)
        out = {}
        for name, g1 in prof.items():
            for k in KINDS:
                out[f'{name}|{k}'] = make(g1, k, rnd)
        json.dump(out, open(os.path.join(HERE, 'maps2d.json'), 'w', encoding='utf-8'))
        lines = []
        for k in KINDS:
            sds = [M.stats(H)['sd'] for n, H in out.items() if n.endswith('|' + k)]
            lr = []
            for n, H in out.items():
                if n.endswith('|' + k):
                    m = M.measure(H)
                    a, b = dict(m['lanes'][-25.0]), dict(m['lanes'][25.0])
                    lr.append(sum(abs(a[x] - b[x]) for x in a) / len(a))
            lines.append(f"  {k}: {len(sds)}개, 처음 σ 평균 {sum(sds) / len(sds):.2f}, 롤러 좌우 줄 차 평균 {sum(lr) / len(lr):.2f} mm")
        log.write('\n'.join(lines) + '\n')
        print('\n'.join(lines))
        figure(out)
    except Exception as e:
        log.write(f'  ERROR {e!r}\n')
        raise
    finally:
        log.write(f"{datetime.now().isoformat(timespec='seconds')} maps2d end {time.time() - t0:.0f}s\n")
        log.close()


def figure(out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = ['Noto Sans CJK KR', 'DejaVu Sans']
    name = '실측_155043'
    fig, ax = plt.subplots(len(KINDS), 2, figsize=(13, 2.6 * len(KINDS)), gridspec_kw=dict(width_ratios=[3, 2]))
    for r, k in enumerate(KINDS):
        H = out[f'{name}|{k}']
        im = ax[r][0].imshow(H, origin='lower', aspect='auto', extent=[M.WALL_X[0], M.WALL_X[1], M.WALL_Y[0], M.WALL_Y[1]], cmap='terrain')
        for y in M.LANES:
            ax[r][0].axhline(y, color='k', lw=0.6, ls='--')
        ax[r][0].set_title(f'{name} | {k} (점선 = 롤러 줄)')
        ax[r][0].set_ylabel('y (mm)')
        fig.colorbar(im, ax=ax[r][0])
        m = M.measure(H)
        for y, c in m['lanes'].items():
            ax[r][1].plot([p[0] for p in c], [p[1] for p in c], label=f'롤러 y {y:+.0f}')
        ax[r][1].plot([p[0] for p in m['points']], [p[1] for p in m['points']], 'ko', ms=3, label='스크래퍼 점')
        ax[r][1].legend(fontsize=7)
        ax[r][1].set_ylabel('z (mm)')
    ax[-1][0].set_xlabel('x (mm)')
    ax[-1][1].set_xlabel('x (mm)')
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, 'maps2d.png'), dpi=110)


if __name__ == '__main__':
    main()
