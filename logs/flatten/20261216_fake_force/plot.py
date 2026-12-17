import os, sys, numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False,'font.size':10})
W,O=sys.argv[1:3]
def rd(k):
    d=f'{W}/{k}_s05_roll/samples.csv'
    return pd.read_csv(d if os.path.exists(d) else d+'.gz')
def binned(g,c,w):
    t=g.groupby((g[c]/w).round()*w).ext_fz.agg(['mean','size']); return t[t['size']>50]['mean']
today={1.0:'20261216_070443',1.5:'20261216_070649',2.0:'20261216_070903'}
yest=['20261215_211843','20261215_212649']
C={1.0:'#84b9f3',1.5:'#2a78d6',2.0:'#104281'}; AIR='#eb6834'
fig,ax=plt.subplots(1,2,figsize=(13,5.6),sharey=True,layout='constrained')
print('내려가는 중(안 닿음) ext_fz N')
for k,lab,col in [(v,'오늘 아침 3회',AIR) for v in today.values()]+[(v,'어제 21시 2회','#8a8984') for v in yest]:
    g=rd(k); g=g[(g.lane==1)&(g['pass']==1)&(g.phase=='down')]
    g=g[(g.t>g.t.min()+1)&(g.tcp_z>g.tcp_z.min()+2.5)]   # 출발 1 s, 닿기 전 2.5 mm 제외
    t=binned(g,'tcp_z',1.0); h,l=ax[0].get_legend_handles_labels()
    ax[0].plot(t.index,t,color=col,lw=2,label=None if lab in l else lab)
    print(k,'평균 %.2f'%t.mean(),'z30이상 %.2f z20이하 %.2f'%(t[t.index>=30].mean(),t[t.index<=20].mean()),'z %.0f~%.0f'%(t.index.min(),t.index.max()))
ax[0].invert_xaxis(); ax[0].set(title='높이별 가짜 힘 (x 570, 아무것도 안 닿고 내려가는 중)',xlabel='롤러 바닥 높이 z (mm)  → 내려감',ylabel='로봇이 읽은 위로 미는 힘 (N)')
g=rd('20261215_195710'); t=binned(g[g.phase=='air_roll_fwd'],'tcp_x',5)
t=t[(t.index<=565)&(t.index>=400)]
ax[1].plot(t.index,t,color=AIR,lw=2.5,ls='--',label='공중, 안 닿음 (어제 19:57, z 21.2)'); print('공중 x이동 평균 %.2f 범위 %.2f~%.2f'%(t.mean(),t.min(),t.max()))
for n,k in today.items():
    g=rd(k); r=g[g.phase=='roll']; t=binned(r,'tcp_x',5); t=t[(t.index<=565)&(t.index>=400)]
    ax[1].plot(t.index,t,color=C[n],lw=2,label=f'오늘 {n:g} N 지시로 굴림')
    dz=np.polyfit(r.tcp_x,r.tcp_z,1)[0]
    print(n,'굴림 평균 %.2f'%r.ext_fz.mean(),'지시 대비 %+.2f'%(r.ext_fz.mean()-n),'상승 %.3f mm/mm'%-dz)
ax[1].invert_xaxis(); ax[1].set(title='위치별로 읽힌 힘 (로봇 쪽으로 이동 중)',xlabel='x (mm)  → 로봇 쪽')
for a in ax:
    for n in (1.0,1.5,2.0):
        a.axhline(n,color='#b5b4ad',lw=1,ls=':')
    a.set_ylim(0,3.6); a.grid(axis='y',alpha=.15); a.spines[['top','right']].set_visible(False); a.legend(loc='upper left',frameon=False,fontsize=9,ncol=1 if a is ax[0] else 2)
for n in (1.0,1.5,2.0): ax[1].text(1.01,n,f'지시 {n:g} N',fontsize=9,color='#52514e',va='center',transform=ax[1].get_yaxis_transform())
fig.savefig(O+'/fake_force.png',dpi=130)
