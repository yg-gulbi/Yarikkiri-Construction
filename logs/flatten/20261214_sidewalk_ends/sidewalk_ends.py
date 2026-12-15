"""작업맵(AI_절대좌표.json) 인도 2개의 양 끝면(가까운 끝·먼 끝) 중심 좌표 계산 + 그림. 2026-12-14"""
import json, sys, time, os
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
D = os.path.dirname(os.path.abspath(__file__))
log = open(os.path.join(D, 'run.log'), 'a')
def L(s): print(s); log.write(s + '\n')
L(f'start {time.strftime("%F %T")} map={sys.argv[1]}')
m = json.load(open(sys.argv[1])); W = {w['id']: w['bounds_mm'] for w in m['wall_regions']}
# 인도 안쪽 = 가까운 벽 x_max ~ 먼 벽 x_min, 바깥 긴 벽 ~ 도로쪽 긴 벽 사이
side = {
  'right(-Y)': dict(near='W07', far='W10', ymin=W['W09']['y_max'], ymax=W['W08']['y_min']),
  'left(+Y)':  dict(near='W03', far='W06', ymin=W['W05']['y_max'], ymax=W['W04']['y_min']),
}
rows = []
for k, s in side.items():
    xn, xf = W[s['near']]['x_max'], W[s['far']]['x_min']
    yc = (s['ymin'] + s['ymax']) / 2
    fw = W[s['far']]; ycw = (fw['y_min'] + fw['y_max']) / 2
    rows += [(k, 'near inner face', xn, yc), (k, 'far inner face', xf, yc), (k, 'far wall-only center', xf, ycw)]
    L(f'{k}: inner x {xn:.3f}~{xf:.3f} (len {xf-xn:.1f}), y {s["ymin"]:.3f}~{s["ymax"]:.3f} (w {s["ymax"]-s["ymin"]:.1f}), y_mid {yc:.3f}')
    L(f'  far wall {s["far"]} y {fw["y_min"]:.3f}~{fw["y_max"]:.3f} -> opening y {fw["y_max"] if fw["y_max"]<s["ymax"] else fw["y_min"]:.3f}~{s["ymax"] if fw["y_max"]<s["ymax"] else s["ymin"]:.3f}' if s['far']=='W10' else f'  far wall {s["far"]} y {fw["y_min"]:.3f}~{fw["y_max"]:.3f} -> opening y {s["ymin"]:.3f}~{fw["y_min"]:.3f}')
for r in rows: L(f'  {r[0]:10s} {r[1]:22s} x {r[2]:8.3f}  y {r[3]:9.3f}')
fig, ax = plt.subplots(figsize=(7, 8))
b = m['board']['bounds_mm']; ax.add_patch(Rectangle((b['y_min'], b['x_min']), b['y_max']-b['y_min'], b['x_max']-b['x_min'], fc='#f2efe6', ec='k'))
r = m['road']['bounds_mm']; ax.add_patch(Rectangle((r['y_min'], r['x_min']), r['y_max']-r['y_min'], r['x_max']-r['x_min'], fc='#d9d9d9', ec='none'))
for i, w in W.items():
    ax.add_patch(Rectangle((w['y_min'], w['x_min']), w['y_max']-w['y_min'], w['x_max']-w['x_min'], fc='#8c6d46', ec='k', lw=.5))
    ax.text((w['y_min']+w['y_max'])/2, (w['x_min']+w['x_max'])/2, i, ha='center', va='center', fontsize=7, color='w')
for k, n, x, y in rows:
    c = '#c0392b' if 'only' not in n else '#2471a3'
    ax.plot(y, x, 'o', color=c, ms=7, zorder=5)
    ax.annotate(f'({x:.1f}, {y:.1f})', (y, x), xytext=((-60, 8) if 'near' in n else ((-60, -16) if 'only' not in n else (-60, -30))), textcoords='offset points', fontsize=8, color=c)
ax.set_xlim(230, -200); ax.set_ylim(320, 725); ax.set_aspect('equal')
ax.set_xlabel('Y [mm] (+ = robot left)'); ax.set_ylabel('X [mm] (+ = away from robot)')
ax.set_title('Sidewalk end-face centers (inner face, map main 93def59)\nred: full-width mid / blue: far wall-only mid', fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(D, 'sidewalk_ends.png'), dpi=130)
json.dump([dict(sidewalk=a, face=b, x=round(x, 3), y=round(y, 3)) for a, b, x, y in rows], open(os.path.join(D, 'sidewalk_ends.json'), 'w'), indent=1)
L(f'end {time.strftime("%F %T")}')
