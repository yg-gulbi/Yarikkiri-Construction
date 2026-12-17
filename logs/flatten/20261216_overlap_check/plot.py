import sys,os,numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
W,O=sys.argv[1:]; f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False})
fig,ax=plt.subplots(2,1,figsize=(11,10),layout='constrained')
for k,n,c in [('20261216_083601','08:36 1.5 N',"#777777"),('20261216_083813','08:38 1.0 N','#257de0'),('20261216_084143','08:41 1.5 N','#f47230')]:
    g=pd.read_csv(f'{W}/{k}_s05_roll/samples.csv.gz' if os.path.exists(f'{W}/{k}_s05_roll/samples.csv.gz') else f'{W}/{k}_s05_roll/samples.csv')
    for p,r in g[g.phase=='roll'].groupby('pass'):
        z=r.groupby(r.tcp_x.round())['tcp_z'].mean(); ax[0].plot(z.index,z,color=c,ls='-' if p==1 else '--',lw=2.2,label=f'{n}, {p}회')
ax[0].axhspan(5,5.6,color='#008a17',alpha=.2,label='빈 바닥에서 나온 높이 5~5.6'); ax[0].set(title='같은 줄을 두 번 굴린 롤러 높이 (TCP 값, 고무 1 mm 포함)',xlabel='x (mm)   ← 로봇에서 먼 쪽          로봇 쪽 →',ylabel='z (mm)',xlim=(572,395)); ax[0].legend(frameon=False,ncol=2)
P=[('어제 21:03\nx 565',-.83),('x 550',.23),('x 420',.61),('x 400',-.10),('어제 21:26\nx 560',.22),('x 410',.83),('오늘 07:16\nx 560',.70),('오늘 08:48\nx 560\n(힘 수정 후)',.28)]
for i,(n,v) in enumerate(P):
    c='#f47230' if i==7 else '#257de0'; ax[1].plot([i,i],[0,v],color=c,lw=2); ax[1].plot(i,v,'o',color=c,ms=10); ax[1].annotate(f'{v:+.2f}',(i,v),xytext=(0,11 if v>0 else -19),textcoords='offset points',ha='center')
ax[1].axhline(0,color='#555555',lw=1); ax[1].axhspan(-1,1,color='#999999',alpha=.1); ax[1].set_xticks(range(8),[n for n,_ in P]); ax[1].set(title='겹치는 자리: 롤러 − 스크래퍼 (회색 = 허용 ±1 mm)',ylabel='차이 (mm)',ylim=(-1.5,1.5))
for q in ax: q.grid(alpha=.15); q.spines[['top','right']].set_visible(False)
fig.savefig(O+'/overlap.png',dpi=120)
