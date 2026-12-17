import sys,json,numpy as np,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
W,O=sys.argv[1:]; f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False})
J=lambda k:json.load(open(f'{W}/{k}/summary.json'))
fig,ax=plt.subplots(2,1,figsize=(11,9),layout='constrained')
for w,c,n in zip(J('20261216_093242_s05_roll')['rows'],('#257de0','#84b9f3','#0e3d7e'),('가운데','y +22','y −22')):
    ax[0].plot([p['x'] for p in w['profile']],[p['z']-1.0 for p in w['profile']],color=c,lw=2.2,label=f'롤러 {n} (고무 1 mm 뺌)')
for k,c,m,n in (('20261216_093900_s04_surf','#f47230','o','스크래퍼, 쓸기 전'),('20261216_094454_s04_surf','#008a17','s','스크래퍼, 쓸기 후 (3곳만)')):
    P=[(p['x'],p['z_contact']) for p in J(k)['points'] if p['z_contact']]; ax[0].plot(*zip(*P),m,color=c,ms=9,label=n)
ax[0].set(title='09:32 전체 실행: 잰 높이',xlabel='x (mm)   ← 로봇 쪽          먼 쪽 →',ylabel='z (mm)',ylim=(5,23)); ax[0].legend(frameon=False,ncol=2)
G=[('1.5 N, 5 mm/s',[1.7,1.8,1.7,1.6,1.6],[3.3,3.1,3.3,3.1,3.2]),('1.5 N, 2.5 mm/s',[1.6,1.5],[2.4,2.3]),('2.0 N, 2.5 mm/s',[2.1,2.1,2.0,2.1],[2.8,3.2,2.6,2.8])]
for i,(n,a,b) in enumerate(G):
    ax[1].bar(i-.18,np.mean(a),.32,color='#84b9f3',label='평평한 곳' if i==0 else None); ax[1].bar(i+.18,np.mean(b),.32,color='#257de0',label='7° 넘는 오르막' if i==0 else None)
    for x,v in((i-.18,a),(i+.18,b)): ax[1].annotate(f'{np.mean(v):.1f}',(x,np.mean(v)),xytext=(0,4),textcoords='offset points',ha='center')
ax[1].set_xticks(range(3),[g[0] for g in G]); ax[1].set(title='실제로 누른 힘 (읽힌 힘 − 가짜 힘 표, 줄 평균)',ylabel='힘 (N)',ylim=(0,4)); ax[1].legend(frameon=False)
for q in ax: q.grid(alpha=.15,axis='y'); q.spines[['top','right']].set_visible(False)
fig.savefig(O+'/check_2n.png',dpi=120)
