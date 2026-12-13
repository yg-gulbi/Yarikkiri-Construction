"""평탄화 단위시험용 초기 자갈 배치 시나리오 10종 → 등고선 그림 + 요약 JSON

python3 docs/parts/flatten/scenarios/make_scenarios.py   (저장소 루트에서)
출력: docs/parts/flatten/scenarios/img/overview.png, img/S01~S10.png, scenarios.json
실행 기록: logs/flatten/<시각>_scen_fig/run.log
좌표: 작업맵(main fa1ed6b) 오른쪽 인도 안쪽 X 362.1~666.9, Y -159.0~-78.8
높이: t = 스터드 윗면(z 6.2) 위 자갈 두께 [mm], z = 6.2 + t
"""
import datetime as dt
import json
import os

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, 'img')
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
LOG = os.path.join(ROOT, 'logs', 'flatten', dt.datetime.now().strftime('%Y%m%d_%H%M%S') + '_scen_fig')
os.makedirs(IMG, exist_ok=True)
os.makedirs(LOG, exist_ok=True)
log_path = os.path.join(LOG, 'run.log')
logf = open(log_path, 'w', encoding='utf-8')


def log(msg):
    line = f'{dt.datetime.now().isoformat(timespec="seconds")} {msg}'
    print(line)
    logf.write(line + '\n')
    logf.flush()


f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
if os.path.exists(f):
    font_manager.fontManager.addfont(f)
    plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
plt.rcParams.update({'font.size': 9, 'axes.titlesize': 10, 'figure.dpi': 150,
                     'axes.edgecolor': '#9c9c9c', 'xtick.color': '#555', 'ytick.color': '#555'})

X0, X1, Y0, Y1 = 362.1, 666.9, -159.0, -78.8
STUD_Z, EMPTY_T = 6.2, 1.0            # 두께 1 mm 미만은 "빈 곳"으로 본다 (E17: 하한까지 닿지 않음)
Y_LINE, HALF_BLADE = -121.5, 37.5     # 쓸기 줄과 날 반폭
PROBE_X = [645, 615, 585, 545, 505, 465, 425, 385]
PITCH = 16.0                          # 스터드 칸 (X 19칸, Y 5칸)
GRID = 1.0
xs = np.arange(X0, X1 + 1e-6, GRID)
ys = np.arange(Y0, Y1 + 1e-6, GRID)
X, Y = np.meshgrid(xs, ys)
AREA = (X1 - X0) * (Y1 - Y0)          # mm²


def blob(x0, y0, amp, sx, sy=None):
    sy = sx if sy is None else sy
    return amp * np.exp(-0.5 * (((X - x0) / sx) ** 2 + ((Y - y0) / sy) ** 2))


def band(xa, xb):
    return ((X >= xa) & (X <= xb)).astype(float)


YC = (Y0 + Y1) / 2
rng = np.random.default_rng(7)
rand_blobs = [(rng.uniform(390, 640), rng.uniform(-150, -88), rng.uniform(4, 9), rng.uniform(15, 30))
              for _ in range(6)]

SCEN = [
    ('S01', '균일 (대조군)', lambda: 5.0 + 0 * X,
     '쓸어도 거의 변하지 않아야 한다. 동작·기록 기준선, 15 N 정지 없음 확인'),
    ('S02', '가운데 더미 하나', lambda: 2.0 + blob(515, YC, 10, 22),
     '양쪽에서 가운데로 모으는 방식이라 더미가 그대로 남는지(한계) 확인'),
    ('S03', '먼 쪽 더미', lambda: 2.0 + blob(630, YC, 10, 22),
     '당기기(658→505)가 더미를 가운데로 옮기는지'),
    ('S04', '가까운 쪽 더미', lambda: 2.0 + blob(400, YC, 10, 22),
     '밀기(365→525)에서 날이 휘지 않고 더미를 옮기는지, 15 N 이하인지'),
    ('S05', 'X 기울기 (먼 쪽 두꺼움)', lambda: 1.0 + 8.0 * (X - X0) / (X1 - X0),
     '평균 높이로 깎았을 때 먼 쪽 남는 양이 가까운 쪽 빈 곳으로 넘어가는지'),
    ('S06', '두 더미 + 사이 빈 곳 (E17 재현)',
     lambda: (3.0 + blob(645, YC, 7, 18, 40) + blob(505, YC, 7, 18, 40)) * (1 - band(540, 595)),
     'E17 처음 상태와 비교. 빈 곳(545~585) 채움 정도'),
    ('S07', '가운데 구덩이', lambda: np.clip(6.0 - 6.0 * np.exp(-0.5 * (np.hypot(X - 470, Y - YC) / 22) ** 4), 0, None),
     '높은 곳이 없을 때 낮은 곳이 얼마나 채워지는지(지나가며 떨어뜨리는 양만)'),
    ('S08', '좌우 쏠림 (+Y 두꺼움)', lambda: 1.0 + 6.0 * (Y - Y0) / (Y1 - Y0),
     'X 방향 쓸기로는 좌우 차이가 줄지 않는지. y_c 부호(+) 확인용'),
    ('S09', '큰 더미 (정지 확인)', lambda: 2.0 + blob(600, YC, 16, 25),
     '첫 높이에서 15 N 정지가 걸리는지, 정지 후 기록·복귀가 맞는지'),
    ('S10', '무작위 덩어리 6개', lambda: 1.5 + sum(blob(a, b, c, d) for a, b, c, d in rand_blobs),
     '실제에 가까운 배치. 전후 σ·범위 감소 폭을 다른 시나리오와 비교'),
]

LEVELS = np.arange(0, 18.1, 1.0)
CMAP = 'YlOrBr'


def stats(t):
    probe = []
    for px in PROBE_X:
        i = int(round((Y_LINE - Y0) / GRID))
        j = int(round((px - X0) / GRID))
        v = float(t[i, j])
        probe.append(None if v < EMPTY_T else round(STUD_Z + v, 2))
    return {
        'volume_ml': round(float(t.sum() * GRID * GRID / 1000), 1),
        'mean_t': round(float(t.mean()), 2),
        'sigma_t': round(float(t.std()), 2),
        'range_t': round(float(t.max() - t.min()), 2),
        'max_t': round(float(t.max()), 2),
        'empty_pct': round(float((t < EMPTY_T).mean() * 100), 1),
        'probe_z': dict(zip(map(str, PROBE_X), probe)),   # None = 빈 곳
    }


RAND_BLOBS = [[round(v, 1) for v in b] for b in rand_blobs]


def deco(ax, small=False):
    ax.set_xlim(X0, X1)
    ax.set_ylim(Y0, Y1)
    ax.set_aspect('equal')
    for gx in np.arange(X0, X1 + 1e-6, PITCH):
        ax.axvline(gx, color='#000', lw=0.25, alpha=0.12)
    for gy in np.arange(Y0, Y1 + 1e-6, PITCH):
        ax.axhline(gy, color='#000', lw=0.25, alpha=0.12)
    ax.axvspan(505, 525, color='#257de0', alpha=0.10, lw=0)            # 가운데 겹침
    ax.axhline(Y_LINE + HALF_BLADE, color='#257de0', lw=0.6, ls=':')
    ax.axhline(Y_LINE - HALF_BLADE, color='#257de0', lw=0.6, ls=':')
    ax.plot(PROBE_X, [Y_LINE] * len(PROBE_X), 'o', ms=3 if small else 4,
            mfc='white', mec='#222', mew=0.8)
    ax.tick_params(labelsize=7)


t0 = dt.datetime.now()
log(f'start grid={GRID}mm area={AREA:.0f}mm2 stud_z={STUD_Z} probe_x={PROBE_X} y_line={Y_LINE} seed=7')
results = {}
fields = {}
for sid, name, fn, purpose in SCEN:
    t = np.clip(fn(), 0, None)
    fields[sid] = t
    s = stats(t)
    results[sid] = {'name': name, 'purpose': purpose, **s}
    log(f'{sid} {name}: {s}')

# 전체 한 장
fig, axes = plt.subplots(5, 2, figsize=(12, 10.5))
for ax, (sid, name, _, _) in zip(axes.T.flat, SCEN):
    cf = ax.contourf(X, Y, fields[sid], levels=LEVELS, cmap=CMAP, extend='max')
    ax.contour(X, Y, fields[sid], levels=LEVELS[::2], colors='#5a3a10', linewidths=0.4, alpha=0.6)
    deco(ax, small=True)
    r = results[sid]
    ax.set_title(f'{sid} {name}  ·  {r["volume_ml"]} mL, 평균 {r["mean_t"]} mm, σ {r["sigma_t"]}', loc='left')
fig.subplots_adjust(left=0.05, right=0.9, top=0.93, bottom=0.05, hspace=0.45, wspace=0.12)
cax = fig.add_axes([0.92, 0.2, 0.012, 0.6])
fig.colorbar(cf, cax=cax, label='자갈 두께 t [mm] (z = 6.2 + t)')
fig.suptitle('평탄화 단위시험 초기 자갈 배치 10종 (위에서 본 모습, X: 왼쪽 가까운 벽 → 오른쪽 먼 벽, Y: 위 +Y)\n'
             '흰 점: 윗면 재기 8점(y −121.5) · 파란 띠: 가운데 겹침 505~525 · 점선: 날 폭 · 격자: 16 mm 스터드 칸',
             fontsize=10)
fig.savefig(os.path.join(IMG, 'overview.png'), bbox_inches='tight')
plt.close(fig)
log('saved img/overview.png')

# 시나리오별: 등고선 + 쓸기 줄 단면
for sid, name, _, purpose in SCEN:
    t = fields[sid]
    r = results[sid]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 5.2), gridspec_kw={'height_ratios': [1.15, 1]}, sharex=True)
    cf = a1.contourf(X, Y, t, levels=LEVELS, cmap=CMAP, extend='max')
    cs = a1.contour(X, Y, t, levels=LEVELS[::2], colors='#5a3a10', linewidths=0.5)
    a1.clabel(cs, fmt='%d', fontsize=6)
    deco(a1)
    a1.set_ylabel('Y [mm]')
    a1.set_title(f'{sid} {name} — {purpose}', loc='left')
    fig.colorbar(cf, ax=a1, label='t [mm]', fraction=0.025, pad=0.01)
    i = int(round((Y_LINE - Y0) / GRID))
    a2.fill_between(xs, STUD_Z, STUD_Z + t[i], color='#e0b070', alpha=0.7, lw=0)
    a2.plot(xs, STUD_Z + t[i], color='#7a4a10', lw=1.2, label='윗면 (y −121.5)')
    a2.axhline(STUD_Z + r['mean_t'], color='#257de0', lw=1, ls='--', label=f'전체 평균 z {STUD_Z + r["mean_t"]:.1f}')
    a2.axhline(8.2, color='#9c9c9c', lw=0.8, ls=':', label='쓸기 하한 z 8.2')
    pz = [STUD_Z + float(t[i, int(round((px - X0) / GRID))]) for px in PROBE_X]
    a2.plot(PROBE_X, pz, 'o', mfc='white', mec='#222', ms=4)
    a2.axvspan(505, 525, color='#257de0', alpha=0.10, lw=0)
    a2.set_ylim(STUD_Z - 0.5, STUD_Z + max(LEVELS[-1], t.max()) + 1)
    a2.set_xlabel('X [mm] (가까운 벽 → 먼 벽)')
    a2.set_ylabel('z [mm]')
    a2.legend(fontsize=7, loc='upper left', ncol=3, frameon=False)
    a2.grid(color='#eee')
    a2.text(0.995, 0.95, f'{r["volume_ml"]} mL · σ {r["sigma_t"]} · 범위 {r["range_t"]} · 빈 곳 {r["empty_pct"]}%',
            transform=a2.transAxes, ha='right', va='top', fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, f'{sid}.png'), bbox_inches='tight')
    plt.close(fig)
log('saved img/S01..S10.png')

json.dump({'frame': {'x': [X0, X1], 'y': [Y0, Y1], 'stud_z': STUD_Z, 'y_line': Y_LINE,
                     'probe_x': PROBE_X, 'empty_t': EMPTY_T, 'grid_mm': GRID, 's10_blobs_x_y_amp_sigma': RAND_BLOBS},
           'scenarios': results}, open(os.path.join(HERE, 'scenarios.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
log(f'saved scenarios.json; end elapsed={(dt.datetime.now() - t0).total_seconds():.1f}s')
logf.close()
