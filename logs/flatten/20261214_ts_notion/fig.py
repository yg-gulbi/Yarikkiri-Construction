"""트러블슈팅 2건(센싱 지연, Fx 계단)용 그림. 저장소 루트에서: python3 logs/flatten/20261214_ts_notion/fig.py"""
import csv, glob, json, os, sys, time, statistics as st
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'docs/parts/flatten/evidence'))
import make_figures as m  # 글꼴·색·로더 재사용
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle
from paving_flatten import drag_analysis
L = os.path.join(ROOT, 'logs/flatten')
OUT = os.path.join(ROOT, 'docs/parts/flatten/troubleshooting/img')
HERE = os.path.dirname(os.path.abspath(__file__))
log = open(os.path.join(HERE, 'run.log'), 'a')
def say(s):
    log.write(f"{time.strftime('%H:%M:%S')} {s}\n"); log.flush(); print(s)
say('start')
C1, C2, C3, RED, GRAY = m.C1, m.C2, m.C3, '#d63031', '#9c9c9c'
res = {}
def save(fig, name):
    fig.savefig(os.path.join(OUT, name), bbox_inches='tight', dpi=150); plt.close(fig); say(f'saved {name}')
def rows_of(run):
    return list(csv.DictReader(open(os.path.join(L, run, 'samples.csv'))))
def box(ax, x, y, w, h, text, fc, ec='#555', fs=9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.03', fc=fc, ec=ec, lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs)
def arrow(ax, a, b, text='', color='#555', ls='-', fs=8, off=0.05):
    ax.annotate('', xy=b, xytext=a, arrowprops=dict(arrowstyle='->', color=color, lw=1.6, ls=ls))
    if text:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + off, text, ha='center', va='bottom', fontsize=fs, color=color)

# ================= 1. 센싱 지연 =================
# 1-1 원리 + 결과 지도
s155 = json.load(open(os.path.join(L, '20261213_155043_s04_surf/summary.json')))['points']
fig = plt.figure(figsize=(11, 3.9))
ax = fig.add_axes([0.0, 0.05, 0.36, 0.85]); ax.set_xlim(0, 10); ax.set_ylim(0, 7); ax.axis('off')
import random; random.seed(3)
ax.add_patch(Rectangle((0.3, 0.5), 9.4, 0.6, fc='#cfcfcf', ec='none')); ax.text(5, 0.75, '바닥 (레고 스터드)', ha='center', fontsize=8)
for i in range(30):
    cx = 0.5 + i * 0.31; h = 1.4 + 0.9 * abs(((i * 37) % 11) - 5) / 5
    ax.add_patch(Rectangle((cx - 0.15, 1.1), 0.3, h - 1.1 + 0.3, fc='#c9a26b', ec='#8b6b3e', lw=0.5))
ax.add_patch(Rectangle((4.6, 3.4), 0.4, 2.6, fc=C1, ec='none')); ax.text(3.0, 5.6, '스크래퍼 날', fontsize=8, color=C1)
arrow(ax, (4.8, 3.35), (4.8, 2.75), '', C1)
ax.text(5.6, 4.9, '① 1 mm/s로 내림', fontsize=8.5)
ax.text(5.6, 4.4, '② 위로 받는 힘이 1 N 오르면 멈춤', fontsize=8.5)
ax.text(5.6, 3.9, '③ 그 높이 = 이 점의 자갈 윗면', fontsize=8.5)
ax.text(0.3, 6.6, '높이 지도를 만드는 방법 (눈 없이 힘으로)', fontsize=10.5, weight='bold')
ax.text(0.3, 6.1, '인도를 따라 x 10 mm 간격 27점에서 반복', fontsize=8.5, color='#555')
ax2 = fig.add_axes([0.42, 0.33, 0.57, 0.55])
pts = [p for p in s155]
xs = [p['x'] for p in pts]; zs = [p['z_contact'] if p['z_contact'] is not None else 7.2 for p in pts]
ax2.plot(xs, zs, '-o', color=C1, ms=4)
for p, z in zip(pts, zs):
    if p['z_contact'] is None:
        ax2.plot(p['x'], z, 'o', mfc='white', mec=C1, ms=6)
ax2.axhline(st.mean(zs), color=GRAY, ls='--', lw=1); ax2.text(372, st.mean(zs) + 0.2, f'평균 {st.mean(zs):.1f} = 맞출 높이 T', fontsize=8, color='#555')
ax2.invert_xaxis(); ax2.set_ylabel('자갈 윗면 z (mm)'); ax2.set_xticklabels([])
ax2.set_title('결과 예: 27점 높이 지도 (실행 155043) · 빈 원 = 바닥까지 내려가도 안 닿은 빈 곳', fontsize=9.5)
ax3 = fig.add_axes([0.42, 0.12, 0.57, 0.13], sharex=ax2)
w = 10
im = ax3.imshow([zs], aspect='auto', cmap='YlOrBr', extent=[max(xs) + w / 2, min(xs) - w / 2, 0, 1])
ax3.set_yticks([]); ax3.set_xlabel('인도 x (mm) — 왼쪽이 먼 쪽'); ax3.grid(False)
cb = fig.colorbar(im, ax=[ax3], orientation='vertical', fraction=0.02, pad=0.01); cb.set_label('z', fontsize=8)
save(fig, 'ts1_1_height_map_method.png')

# 1-2 사건 장면: 143720 x650
r = [x for x in rows_of('20261213_143720_s04_surf') if x['point'] == '1']
t0 = float(r[0]['t']); t = [float(x['t']) - t0 for x in r]; z = [float(x['tcp_z']) for x in r]; f = [float(x['dfz']) for x in r]
gaps = [(t[i - 1], t[i]) for i in range(1, len(t)) if t[i] - t[i - 1] > 0.1]
big = max(gaps, key=lambda g: g[1] - g[0])
i0 = t.index(big[0]); i1 = t.index(big[1])
res['143720'] = {'gap_s': big[1] - big[0], 'z_before': z[i0], 'z_after': z[i1], 'f_before': f[i0], 'f_after': f[i1], 'f_max': max(f), 'z_min': min(z)}
fig, ax = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True)
for a in ax:
    for g in gaps:
        a.axvspan(g[0], g[1], color='#ffd6d6' if g == big else '#f1f1f1', zorder=0)
ax[0].plot(t, z, '.', color=C1, ms=2.5); ax[0].set_ylabel('날 높이 z (mm)')
ax[1].plot(t, f, '.', color=C2, ms=2.5); ax[1].set_ylabel('위로 받는 힘 변화 (N)'); ax[1].set_xlabel('시간 (s)')
ax[1].axhline(1.0, color=GRAY, ls='--', lw=1); ax[1].text(max(0, big[0] - 12) + 0.2, 1.3, '멈춤 기준 1 N', fontsize=8, color='#555')
ax[1].axhline(10.0, color=RED, ls='--', lw=1); ax[1].text(max(0, big[0] - 12) + 0.2, 10.3, '안전 한계 10 N (당시)', fontsize=8, color=RED)
ax[0].annotate(f"{big[1]-big[0]:.1f} s 동안 값이 안 옴\n그 사이 {z[i0]-z[i1]:.1f} mm 더 내려감", xy=(big[1], z[i1]), xytext=(big[0] - 6, z[i1] + 1.5),
               fontsize=9, color=RED, arrowprops=dict(arrowstyle='->', color=RED))
ax[1].annotate(f"끊긴 뒤 첫 값이 이미 {f[i1]:.1f} N\n→ 안전정지, 측정 중단", xy=(big[1], f[i1]), xytext=(big[0] - 6, 6),
               fontsize=9, color=RED, arrowprops=dict(arrowstyle='->', color=RED))
ax[0].set_title('문제 장면: 실행 143720 첫 점 (x 650) — 분홍 = 힘 값이 안 들어온 시간', fontsize=10.5)
xlim0 = max(0, big[0] - 12); ax[1].set_xlim(xlim0, t[-1] + 0.5)
save(fig, 'ts1_2_incident_143720.png')

# 1-3 원인: 연결 구조 + 응답 시간 직접 측정
lat = list(csv.DictReader(open(os.path.join(L, '20261213_gap_cause/rt_latency.csv'))))
fig = plt.figure(figsize=(11, 4.0))
ax = fig.add_axes([0.0, 0.0, 0.40, 0.95]); ax.set_xlim(0, 10); ax.set_ylim(0, 8); ax.axis('off')
ax.text(0.2, 7.5, '연결 구조', fontsize=10.5, weight='bold')
box(ax, 0.3, 5.0, 2.8, 1.4, '노트북\n(측정 코드)', '#e8f1fc')
box(ax, 3.8, 5.0, 2.8, 1.4, '서버 PC\n(로봇 드라이버)', '#eaf7f0')
box(ax, 7.2, 5.0, 2.5, 1.4, '로봇\nM0609', '#f3f3f3')
arrow(ax, (3.1, 5.9), (3.8, 5.9), 'Wi-Fi', RED, fs=8.5); arrow(ax, (3.8, 5.5), (3.1, 5.5))
arrow(ax, (6.6, 5.7), (7.2, 5.7), '유선', '#555', fs=8.5)
ax.text(0.3, 4.3, '전: 노트북이 Wi-Fi 너머로 힘 값을 계속 물어봄', fontsize=8.5, color=RED)
ax.text(0.3, 3.75, '   ping 평균 78 ms, 100 ms 초과 26%, 절전 켜짐', fontsize=8, color='#555')
box(ax, 3.8, 1.3, 2.8, 1.4, '서버 PC\n드라이버 + 측정 코드', '#eaf7f0', ec=C3)
box(ax, 7.2, 1.3, 2.5, 1.4, '로봇\nM0609', '#f3f3f3')
arrow(ax, (6.6, 2.0), (7.2, 2.0), '유선', '#555', fs=8.5)
ax.text(0.3, 2.2, '후: 측정 코드를\n서버 PC에서 실행', fontsize=8.5, color=C3)
ax2 = fig.add_axes([0.47, 0.14, 0.52, 0.72])
for srv, c, lab in (('rt', C1, '힘 값 읽기 (read_data_rt)'), ('cm', C2, '동작 확인 (check_motion)')):
    pts = [(float(x['t']), float(x['latency_s'])) for x in lat if x['srv'] == srv]
    ax2.plot([p[0] for p in pts], [p[1] for p in pts], '.', ms=2.5, color=c, label=lab)
ax2.axhline(0.5, color=GRAY, ls='--', lw=1); ax2.text(2, 0.55, '코드가 기다리던 시간 0.5 s', fontsize=8, color='#555')
ax2.axhline(1.0, color=GRAY, ls=':', lw=1); ax2.text(2, 1.05, '1.0 s', fontsize=8, color='#555')
n = len(lat); slow = sum(float(x['latency_s']) > 0.3 for x in lat); mx = max(float(x['latency_s']) for x in lat)
res['latency'] = {'calls': n, 'gt0.3': slow, 'max': mx, 'fail': sum(x['ok'] != '1' for x in lat)}
ax2.set_xlabel('시간 (s) — 로봇은 정지 상태'); ax2.set_ylabel('응답 시간 (s)')
ax2.set_title(f'원인 확인: 정지한 로봇에 {n}번 물어봄 → 응답은 다 왔지만 {slow}번은 0.3~{mx:.1f} s 늦음', fontsize=9.5)
ax2.legend(frameon=False, fontsize=8, loc='upper right')
save(fig, 'ts1_3_cause_wifi_latency.png')

# 1-4 조치 전후: 점별 끊김 히트맵 + 요약
runs = [('20261213_143720_s04_surf', '14:37 조치 전 · Wi-Fi'), ('20261213_151752_s04_surf', '15:17 조치 전 · Wi-Fi'),
        ('20261213_155043_s04_surf', '15:50 조치 후 · Wi-Fi'), ('20261213_161536_s04_surf', '16:15 조치 후 · Wi-Fi')]
grid_x = [650 - 10 * i for i in range(29)]
import numpy as np
M = np.full((len(runs), len(grid_x)), np.nan); end = {}
for k, (run, _) in enumerate(runs):
    rs = rows_of(run); by = {}
    for x in rs:
        by.setdefault(x['point'], []).append(x)
    for p, rr in by.items():
        xc = round(float(rr[0]['x_cmd']))
        tt = [float(a['t']) for a in rr]
        g = sum(1 for i in range(1, len(tt)) if tt[i] - tt[i - 1] > 0.1)
        if xc in grid_x:
            M[k, grid_x.index(xc)] = g
    end[run] = open(os.path.join(L, run, 'events.log')).read().strip().splitlines()[-1].split('result=')[-1][:40]
fig, ax = plt.subplots(figsize=(11, 3.3))
im = ax.imshow(M, aspect='auto', cmap='Reds', vmin=0, vmax=np.nanmax(M))
for k in range(len(runs)):
    for j in range(len(grid_x)):
        if np.isnan(M[k, j]):
            ax.add_patch(Rectangle((j - 0.5, k - 0.5), 1, 1, fc='#f4f4f4', ec='white', hatch='///', lw=0))
        else:
            ax.text(j, k, int(M[k, j]), ha='center', va='center', fontsize=7, color='white' if M[k, j] > np.nanmax(M) * 0.6 else '#333')
ax.set_yticks(range(len(runs))); ax.set_yticklabels([f"{lab}\n→ {('완료' if end[r]=='ok' else '중단')}" for r, lab in runs], fontsize=8)
ax.set_xticks(range(len(grid_x))); ax.set_xticklabels(grid_x, fontsize=7, rotation=90); ax.set_xlabel('측정점 x (mm)'); ax.grid(False)
cb = fig.colorbar(im, ax=ax, fraction=0.02, pad=0.01); cb.set_label('끊김 횟수 (>0.1 s)', fontsize=8)
ax.set_title('측정점마다 힘 값이 끊긴 횟수 — 빗금 = 중단돼 못 잰 점 (x 560·570은 계획상 제외). 조치 후에는 끊겨도 멈췄다 이어가서 27점을 끝까지 잼 (Wi-Fi에서는 끊김 자체는 남음)', fontsize=9.5)
save(fig, 'ts1_4_gap_heatmap.png')
res['heatmap_end'] = end
res['155043'] = {'gaps': sum(p.get('gaps', 0) for p in s155), 'gap_max_s': max(p.get('gap_max_s') or 0 for p in s155),
                 'gap_dz_max': max(p.get('gap_dz_max') or 0 for p in s155), 'gap_dz_median': st.median([p['gap_dz_max'] for p in s155 if p.get('gaps')])}

# ================= 2. Fx 계단 =================
rows = rows_of('20261212_123715_s04_drag')
fig = plt.figure(figsize=(11, 3.9))
ax = fig.add_axes([0.0, 0.0, 0.36, 0.95]); ax.set_xlim(0, 10); ax.set_ylim(0, 8); ax.axis('off')
ax.text(0.2, 7.5, '힘을 읽는 두 가지 방법', fontsize=10.5, weight='bold')
box(ax, 0.3, 5.3, 3.2, 1.3, '관절 6개의\n토크 센서', '#f3f3f3')
box(ax, 5.0, 5.8, 4.7, 1.2, 'A: 로봇 컨트롤러가 내부\n모델로 계산한 날 끝 힘', '#e8f1fc', ec=C1)
box(ax, 5.0, 4.0, 4.7, 1.2, 'B: 우리가 토크로 직접\n계산한 날 끝 힘', '#fdeee6', ec=C2)
arrow(ax, (3.5, 6.2), (5.0, 6.4), '', C1); arrow(ax, (3.5, 5.7), (5.0, 4.6), '', C2)
ax.text(0.3, 3.0, 'A: 잡음이 작아 평탄화에 사용', fontsize=8.5, color=C1)
ax.text(0.3, 2.45, 'B: 비교·검증용 (공중 잡음이 A의 약 5배)', fontsize=8.5, color=C2)
ax.text(0.3, 1.6, '컨트롤러 내부 계산은 공개되지 않음', fontsize=8.5, color='#555')
ax2 = fig.add_axes([0.42, 0.13, 0.57, 0.75])
s = [r for r in rows if r['stroke'] == '1']
base = [r for r in s if r['phase'] == 'base']; drag = [r for r in s if r['phase'] == 'drag']
a0 = st.mean(float(r['ext_fx']) for r in base); b0 = st.mean(drag_analysis._wrench_b(r, 453.5)[0] for r in base)
x = [float(r['tcp_x']) for r in drag]
ax2.plot(x, [float(r['ext_fx']) - a0 for r in drag], color=C1, lw=1.1, label='A 컨트롤러')
ax2.plot(x, [drag_analysis._wrench_b(r, 453.5)[0] - b0 for r in drag], color=C2, lw=1.0, alpha=0.8, label='B 직접 계산')
ax2.axvspan(555, 575, color='#f1f1f1', zorder=0); ax2.invert_xaxis(); ax2.axhline(0, color='#555', lw=0.8)
ax2.set_ylim(-4.5, 9); ax2.set_xlabel('날 위치 x (mm), 오른쪽으로 당김'); ax2.set_ylabel('당기는 방향 힘 Fx (N)')
ax2.annotate('아무것도 닿지 않았는데\nA만 갑자기 +4~5 N', xy=(567, 4.8), xytext=(620, 6.5), fontsize=9, color=RED, arrowprops=dict(arrowstyle='->', color=RED))
ax2.set_title('문제 장면: 공중에서 날을 당긴 실행 123715 — 자갈에 닿지 않는 높이 (z 15.9)', fontsize=9.5)
ax2.legend(frameon=False, fontsize=8, loc='lower left')
save(fig, 'ts2_1_step_air.png')

# 2-2 x가 아니라 관절3 각도
clean, gapd = [], []
for d in sorted(glob.glob(os.path.join(L, '2026121*_s04_drag'))):
    fpath = os.path.join(d, 'samples.csv')
    if not os.path.exists(fpath):
        continue
    rr = list(csv.DictReader(open(fpath)))
    if not rr or 'q3' not in rr[0]:
        continue
    for k in sorted({r['stroke'] for r in rr}, key=int):
        rs = [r for r in rr if r['stroke'] == k and r['phase'] == 'drag']
        if len(rs) < 40:
            continue
        i, ref = m._q3_step(rs)
        if i is None:
            continue
        tt = [float(r['t']) for r in rs[max(0, i - 15):i + 1]]
        g = max(tt[j] - tt[j - 1] for j in range(1, len(tt)))
        rec = dict(run=os.path.basename(d)[:15], stroke=k, z=float(rs[0]['tcp_z']), x=float(rs[i]['tcp_x']), q3=float(rs[i]['q3']),
                   q3_prev=float(rs[max(range(max(1,i-15),i+1), key=lambda j: float(rs[j]['t'])-float(rs[j-1]['t']))-1]['q3']), x_prev=float(rs[max(range(max(1,i-15),i+1), key=lambda j: float(rs[j]['t'])-float(rs[j-1]['t']))-1]['tcp_x']), gap=g)
        (gapd if g > 0.1 else clean).append(rec)
res['q3'] = {'clean_n': len(clean), 'gap_n': len(gapd), 'clean_q3': [min(p['q3'] for p in clean), max(p['q3'] for p in clean)],
             'clean_q3_sd': st.pstdev([p['q3'] for p in clean]), 'clean_x': [min(p['x'] for p in clean), max(p['x'] for p in clean)],
             'clean_x_sd': st.pstdev([p['x'] for p in clean]),
             'gap_intervals_contain_57_6': sum(p['q3_prev'] <= 57.6 <= p['q3'] for p in gapd), 'gap_list': gapd}
fig, ax = plt.subplots(1, 2, figsize=(11, 4.0), sharey=True)
for p in clean:
    ax[0].plot(p['x'], p['z'], 'o', color=C1, ms=5, alpha=0.8); ax[1].plot(p['q3'], p['z'], 'o', color=C1, ms=5, alpha=0.8)
for p in gapd:
    ax[0].plot([p['x_prev'], p['x']], [p['z'], p['z']], '-', color=GRAY, lw=2, alpha=0.7)
    ax[1].plot([p['q3_prev'], p['q3']], [p['z'], p['z']], '-', color=GRAY, lw=2, alpha=0.7)
ax[0].invert_xaxis()
cx = res['q3']['clean_x']; cq = res['q3']['clean_q3']
ax[0].set_title(f'날 위치 x로 보면: 계단이 {cx[0]:.0f}~{cx[1]:.0f} mm에 흩어짐\n(높이 z가 바뀌면 위치도 바뀜)', fontsize=9.5)
ax[1].set_title(f'관절3 각도로 보면: {cq[0]:.2f}~{cq[1]:.2f}°에 모임\n(높이와 상관없이 같은 각도)', fontsize=9.5)
ax[0].set_xlabel('계단이 생긴 날 위치 x (mm)'); ax[1].set_xlabel('계단이 생긴 관절3 각도 q3 (°)'); ax[0].set_ylabel('당긴 높이 z (mm)')
ax[1].axvspan(cq[0], cq[1], color='#e8f1fc', zorder=0); ax[1].set_xlim(55, 61)
ax[0].plot([], [], 'o', color=C1, label=f'끊김 없이 잡힌 줄 {len(clean)}개'); ax[0].plot([], [], '-', color=GRAY, lw=2, label=f'힘 값 끊김 중에 생긴 줄 {len(gapd)}개 (끊기기 전~후 범위)')
ax[0].legend(frameon=False, fontsize=8, loc='lower left')
fig.suptitle(f'원인 범위 좁히기: 12-12~13 당기기 {len(clean)+len(gapd)}줄에서 계단이 생긴 자리', fontsize=10.5)
fig.tight_layout()
save(fig, 'ts2_2_step_q3.png')

# 2-3 조치: 측정점 배치
fig, ax = plt.subplots(figsize=(11, 2.3))
xs = [650 - 10 * i for i in range(29)]
for xv in xs:
    ex = xv in (560, 570)
    ax.plot(xv, 0, 'x' if ex else 'o', color=RED if ex else C1, ms=9 if ex else 6, mew=2)
ax.axvspan(555, 575, color='#ffe3e3', zorder=0); ax.text(565, 0.55, '계단 구간 555~575\n(x 560·570 측정 안 함)', ha='center', fontsize=8.5, color=RED)
ax.set_ylim(-0.6, 1.1); ax.set_yticks([]); ax.invert_xaxis(); ax.set_xlabel('인도 x (mm)')
ax.set_title('조치: 높이 지도 측정점 x 650~370, 10 mm 간격 27점 — 계단이 생기는 두 점은 빼고 잼', fontsize=10)
save(fig, 'ts2_3_points_excluded.png')

json.dump(res, open(os.path.join(HERE, 'numbers.json'), 'w'), ensure_ascii=False, indent=1, default=float)
say('end ok')
