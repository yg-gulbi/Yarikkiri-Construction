"""R4 시험 지도 예시 그림: x 단면 3개 × 좌우 변형 4종 (변형 크기 ×2, r4_check.py 와 같은 지도). 출력 show_maps.png, show_maps.log"""
import json
from datetime import datetime
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
from matplotlib import font_manager as fm
from matplotlib.colors import LinearSegmentedColormap
import mpl_toolkits, os
mpl_toolkits.__path__ = [os.path.join(os.path.dirname(os.path.dirname(matplotlib.__file__)), 'mpl_toolkits')]   # 시스템판 mplot3d 와 섞임 방지
from mpl_toolkits.mplot3d import Axes3D
from matplotlib import projections; projections.register_projection(Axes3D)
import r3_scale as S
log = open('show_maps.log', 'a'); log.write(f'start {datetime.now():%F %T}\n')
f = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams['font.family'] = fm.FontProperties(fname=f).get_name(); plt.rcParams['axes.unicode_minus'] = False
cm = LinearSegmentedColormap.from_list('b', ['#cde2fb', '#86b6ef', '#3987e5', '#1c5cab', '#0d366b'])
D = json.load(open('maps2d.json'))
B = [('무작위_05', '완만한 굴곡'), ('더미_05', '더미'), ('더미골_09', '더미와 골')]
K = [('flat', '좌우 차 없음'), ('tilt', '한쪽으로 기욺'), ('side', '벽 옆 더미'), ('ridge', '가운데 볼록/오목')]
X, Y = np.meshgrid(np.arange(355, 660), np.arange(-40, 41))
fig = plt.figure(figsize=(17, 11), facecolor='#fcfcfb')
for r, (b, bn) in enumerate(B):
    for q, (k, kn) in enumerate(K):
        H = np.array(D[f'{b}|{k}']); H = H if k == 'flat' else S.scaled(H, 2)
        w = H.mean(1); w = [w[0:15].mean(), w[33:48].mean(), w[-15:].mean()]
        a = fig.add_subplot(3, 4, r * 4 + q + 1, projection='3d', facecolor='#fcfcfb')
        s = a.plot_surface(X, Y, H, cmap=cm, vmin=6, vmax=18, rstride=2, cstride=3, linewidth=0, antialiased=True)
        a.set_box_aspect((3.0, 1.3, 1.0), zoom=1.25); a.view_init(32, -62); a.set_zlim(5, 18)
        a.set_xticks([400, 500, 600]); a.set_yticks([-40, 0, 40]); a.set_zticks([6, 12, 18]); a.tick_params(labelsize=8, colors='#52514e')
        a.set_xlabel('x (mm)', fontsize=8); a.set_ylabel('y (mm)', fontsize=8)
        a.set_title(f'{bn} · {kn}\n평균 높이 y− {w[0]:.1f} / 가운데 {w[1]:.1f} / y+ {w[2]:.1f} mm', fontsize=10.5, color='#0b0b0b')
        log.write(f'{b}|{k} {H.min():.1f}~{H.max():.1f} {w}\n')
fig.subplots_adjust(left=.02, right=.91, top=.9, bottom=.03, wspace=.06, hspace=.2)
fig.colorbar(s, cax=fig.add_axes([.94, .3, .01, .4])).set_label('모래 높이 (mm)')
fig.suptitle('가상 모래 지도 예시 (시뮬레이션, 좌우 변형 ×2) — 높이 방향은 크게 과장', fontsize=15, color='#0b0b0b')
fig.savefig('show_maps.png', dpi=110); log.write(f'end {datetime.now():%F %T}\n')
