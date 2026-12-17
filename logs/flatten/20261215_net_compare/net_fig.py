import csv, datetime
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams['font.family'] = 'Noto Sans CJK JP'; plt.rcParams['axes.unicode_minus'] = False
d = '/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten/20261215_net_compare/'
print('start', datetime.datetime.now().isoformat())
rows = []
for r in csv.DictReader(open(d + 'per_run.csv')):
    try: r['min'] = float(r['min']); r['med_ms'] = float(r['med_ms']); r['max_s'] = float(r['max_s']); r['gt05'] = int(r['gt05'])
    except ValueError: continue
    if r['min'] < 0.05: continue
    rows.append(r)
C = {'laptop': '#d62728', 'server': '#1f77b4'}; L = {'laptop': '노트북 (Wi-Fi)', 'server': '서버 PC (드라이버와 같은 PC)'}
fig, ax = plt.subplots(1, 3, figsize=(15, 4.8))
for h in ['laptop', 'server']:
    x = [r for r in rows if r['host'] == h]
    ax[0].scatter([r['min'] for r in x], [r['med_ms'] for r in x], c=C[h], s=22, label=f"{L[h]} {len(x)}회")
    ax[1].scatter([r['min'] for r in x], [r['max_s'] for r in x], c=C[h], s=22, label=L[h])
    ax[2].scatter([r['min'] for r in x], [r['gt05'] / r['min'] for r in x], c=C[h], s=22, label=L[h])
ax[0].set_yscale('log'); ax[0].set_ylabel('샘플 간격 중앙값 [ms] (로그)'); ax[0].set_title('평소 기록 간격')
ax[1].set_ylabel('가장 긴 끊김 [s]'); ax[1].set_title('최대 끊김 (같은 구간 안)')
ax[1].axhline(0.1, color='gray', ls=':', lw=1); ax[1].text(0.05, 0.15, '하강 중 정지 기준 0.1 s', fontsize=8, color='gray')
ax[2].set_ylabel('0.5 s 넘는 끊김 [회/분]'); ax[2].set_title('긴 끊김 빈도')
for a in ax: a.set_xlabel('실행 길이 [분]'); a.grid(alpha=0.3); a.legend(fontsize=8)
fig.suptitle('노트북 vs 서버 PC: 실기 로그 samples.csv 샘플 간격 (2026-12-11~15, 실행 PC는 run.json 명령 경로로 구분)')
fig.tight_layout(); fig.savefig(d + 'net_compare.png', dpi=120)
print('end', datetime.datetime.now().isoformat(), 'rows', len(rows))
