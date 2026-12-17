import os, sys, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False,'font.size':10})
W,O=sys.argv[1:3]
def rd(k,ph):
    g=pd.read_csv(f'{W}/{k}_s05_roll/samples.csv'); g=g[(g.phase==ph)&g.tcp_x.between(397.5,567.5)]
    return g.groupby((g.tcp_x/5).round()*5)[['ext_fz','tcp_z']].agg(['mean','std'])
air=rd('20261215_195710','air_roll_fwd')
runs={1.0:('20261216_070443','#84b9f3'),1.5:('20261216_070649','#257de0'),2.0:('20261216_070903','#0e3d7e')}
R={n:rd(k,'roll') for n,(k,_) in runs.items()}
fig,ax=plt.subplots(2,1,figsize=(11,8.5),sharex=True,layout='constrained')
m,s=air.ext_fz['mean'],air.ext_fz['std']
ax[0].fill_between(m.index,m-s,m+s,color='#f47230',alpha=.15,lw=0)
ax[0].plot(m.index,m,color='#f47230',lw=2.5,ls='--',label='가짜 힘: 공중, 안 닿음 (어제 19:57, z 21.2, 띠는 ±1σ)')
for n,(k,c) in runs.items():
    ax[0].plot(R[n].index,R[n].ext_fz['mean'],color=c,lw=2,label=f'오늘 {n:g} N 지시로 굴림')
    ax[1].plot(R[n].index,R[n].tcp_z['mean'],color=c,lw=2,label=f'오늘 {n:g} N 지시')
    ax[0].axhline(n,color='#b5b4ad',lw=1,ls=':'); ax[0].text(1.005,n,f'지시 {n:g} N',color='#666666',fontsize=9,va='center',transform=ax[0].get_yaxis_transform())
    e=R[n].tcp_z['mean']; ax[1].annotate(f'{n:g} N'+('' if n==2 else ' 중단'),(e.index.min(),e.iloc[0]),xytext=(6,0),textcoords='offset points',fontsize=9,color='#191919',va='center')
ax[0].set(title='x 위치별 읽힌 힘 (로봇 쪽으로 이동 중)',ylabel='위로 미는 힘 (N)',ylim=(0,4.2)); ax[0].legend(loc='upper left',ncol=2,frameon=False,fontsize=9)
ax[1].set(title='x 위치별 롤러 바닥 높이',ylabel='z (mm)',xlabel='x (mm)   ← 로봇에서 먼 쪽          로봇 쪽 →'); ax[1].legend(loc='upper left',frameon=False,fontsize=9)
ax[0].set_xlim(570,395)
for a in ax: a.grid(alpha=.15); a.spines[['top','right']].set_visible(False)
fig.savefig(O+'/fake_force_x.png',dpi=130)
T=pd.DataFrame({'air':m,**{f'F{n:g}':R[n].ext_fz['mean'] for n in R},**{f'z{n:g}':R[n].tcp_z['mean'] for n in R}}).sort_index(ascending=False).round(2)
T.to_csv(O+'/fake_force_x.csv'); print(T[T.index%20==0].to_string())
