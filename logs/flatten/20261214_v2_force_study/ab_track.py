"""A(컨트롤러 Fz) vs B(관절 토크→Fz, jw_fz) 비교 (2026-12-14): 공중 잡음, 평균하면 줄어드는지, 닿을 때 변화를 같이 따라가는지.
대상: 선별 A·B 등급 중 stop_n 정지 점. 실행: python3 ab_track.py >> run.log → ab_track.png"""
import csv, json, statistics as st, time
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager
fp = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; font_manager.fontManager.addfont(fp)
plt.rcParams['font.family'] = font_manager.FontProperties(fname=fp).get_name(); plt.rcParams['axes.unicode_minus'] = False
print('=== ab_track start', time.strftime('%F %T'))
S = {(s['run'], s['pt']): s['grade'] for s in json.load(open('screen.json'))}
O = {(o['run'], o['pt']): o for o in json.load(open('step2_points.json'))}
by = {}
for r in csv.DictReader(open('samples_all.csv')): by.setdefault((r['run'], int(r['pt'])), []).append(r)
def ma(v, n): return np.convolve(v, np.ones(n) / n, mode='valid')
sa, sb, sa20, sb20, dA, dB, slopes, rs, keep = [], [], [], [], [], [], [], [], []
for k, o in O.items():
    if S[k] not in 'AB' or o['why'] != 'stop_n': continue
    rs_ = by[k]; b = [r for r in rs_ if r['phase'] == 'base']; d = [r for r in rs_ if r['phase'] == 'down' and r['jw_fz'] != '']
    if len(d) < 100: continue
    zt = float(b[0]['z']); z = np.array([float(r['z']) for r in d]); A = np.array([float(r['fz']) for r in d]); B = np.array([float(r['jw_fz']) for r in d])
    w = (z > zt - 2.5) & (z <= zt - 0.5)
    if w.sum() < 30: continue
    a0, b0 = A[w].mean(), B[w].mean()
    sa.append(A[w].std()); sb.append(B[w].std())
    if w.sum() >= 40: sa20.append(ma(A[w], 20).std()); sb20.append(ma(B[w], 20).std())
    dA.append(A[-5:].mean() - a0); dB.append(B[-5:].mean() - b0)
    m = z <= z[-1] + 3.0   # 정지 3 mm 위부터 정지까지 (닿음 구간)
    if m.sum() >= 40:
        xa, xb = ma(A[m] - a0, 10), ma(B[m] - b0, 10)
        if xa.std() > 0.05:
            slopes.append(np.polyfit(xa, xb, 1)[0]); rs.append(np.corrcoef(xa, xb)[0, 1]); keep.append((k, z[m][9:], xa, xb))
q = lambda v: [round(float(np.percentile(v, p)), 3) for p in (10, 50, 90)]
print('점', len(sa))
print('공중 σ A', q(sa), ' B', q(sb), ' 비 B/A 중앙', round(float(np.median(np.array(sb) / np.array(sa))), 2))
print('20샘플 평균 뒤 σ A', q(sa20), ' B', q(sb20), ' 비', round(float(np.median(np.array(sb20) / np.array(sa20))), 2))
print('정지 시 변화 ΔA', q(dA), ' ΔB', q(dB), ' ΔB/ΔA 중앙', round(float(np.median(np.array(dB) / np.array(dA))), 2))
print('닿음 구간(정지 3 mm 위~정지, 10샘플 평균) B~A 기울기', q(slopes), ' 상관 r', q(rs), ' 점', len(rs))
fig, ax = plt.subplots(1, 3, figsize=(17, 4.6))
ax[0].bar(['A 원값', 'B 원값', 'A 20샘플 평균', 'B 20샘플 평균'], [np.median(sa), np.median(sb), np.median(sa20), np.median(sb20)], color=['#1f5fa8', '#e08a00', '#1f5fa8', '#e08a00'])
ax[0].set_ylabel('공중 σ 중앙값 (N)'); ax[0].set_title('① 공중 잡음 (A·B 등급 점)')
ax[1].scatter(dA, dB, s=10, color='#555'); lim = [min(dA + dB), max(dA + dB)]; ax[1].plot(lim, lim, 'r--', lw=1, label='B = A')
ax[1].set_xlabel('정지 순간 ΔA (N)'); ax[1].set_ylabel('정지 순간 ΔB (N)'); ax[1].set_title('② 닿아서 멈춘 순간의 힘 변화'); ax[1].legend(frameon=False)
k, zz, xa, xb = sorted(keep, key=lambda t: -float(np.ptp(t[2])))[len(keep) // 2]
ax[2].plot(zz, xa, color='#1f5fa8', label='A (컨트롤러)'); ax[2].plot(zz, xb, color='#e08a00', label='B (관절 토크 계산)')
ax[2].invert_xaxis(); ax[2].set_xlabel('z (mm)'); ax[2].set_ylabel('Δ힘, 10샘플 평균 (N)'); ax[2].set_title(f'③ 예: {k[0]} 점{k[1]} 닿음 구간'); ax[2].legend(frameon=False)
fig.tight_layout(); fig.savefig('ab_track.png', dpi=125)
print('saved ab_track.png === ab_track end', time.strftime('%F %T'))
