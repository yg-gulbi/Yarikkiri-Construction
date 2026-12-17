import sys,os,numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
W,O=sys.argv[1:]; f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False})
def rd(k):
    p=f'{W}/{k}_s05_roll/samples.csv'; return pd.read_csv(p if os.path.exists(p) else p+'.gz')
def b(g,c,w):
    t=g.groupby((g.tcp_x/w).round()*w)[c].agg(['mean','size']); return t[t['size']>30]['mean']
A=rd('20261216_074944'); a=b(A[A.phase=='air_roll_fwd'],'ext_fz',5)
R={1.5:('20261216_075359','#84b9f3'),2.0:('20261216_080529','#257de0'),3.0:('20261216_075602','#0e3d7e')}
fig,ax=plt.subplots(2,1,figsize=(11,8),sharex=True,layout='constrained'); Z={};F={}
ax[0].plot(a.index,a,color='#f47230',lw=2,ls='--',label='공중, 안 닿음 (2회 평균)')
for n,(k,c) in R.items():
    g=rd(k); r=g[g.phase=='roll']; Z[n]=b(r,'tcp_z',2); F[n]=b(r,'ext_fz',5)
    ax[0].plot(F[n].index,F[n],color=c,lw=2,label=f'{n:g} N 지시'); ax[1].plot(Z[n].index,Z[n],color=c,lw=2.5,label=f'{n:g} N 지시')
    d=g[g.phase=='down']; d=d[(d.t>d.t.min()+1.5)&(d.tcp_z>d.tcp_z.min()+2.5)]; print(n,'내려갈 때 가짜 힘 %.2f'%d.ext_fz.mean(),'굴림 %.2f'%r.ext_fz.mean())
t=pd.DataFrame({f'z{n:g}':v for n,v in Z.items()}).sort_index(ascending=False).round(2); print(t[t.index>=520].T.to_string())
print(pd.DataFrame({'air':a,**{f'F{n:g}':v for n,v in F.items()}}).sort_index(ascending=False).round(2).loc[570:520].T.to_string())
ax[1].axhline(7.2,color='#008a17',lw=1.5,ls='--',label='스터드 윗면 예상 7.2 mm'); ax[1].axhline(5.7,color='#666666',lw=1,ls=':',label='자동 정지 한계 5.7 mm')
for q in ax: q.grid(alpha=.15); q.spines[['top','right']].set_visible(False); q.legend(frameon=False,ncol=2,fontsize=9,loc='upper right')
ax[0].set(title='빈 바닥: x 위치별 읽힌 힘',ylabel='위로 미는 힘 (N)',ylim=(0,5)); ax[1].set(title='빈 바닥: x 위치별 롤러 높이',ylabel='z (mm)',ylim=(5,12),xlabel='x (mm)   ← 로봇에서 먼 쪽          로봇 쪽 →'); ax[1].set_xlim(572,450)
fig.savefig(O+'/bare_floor_2N.png',dpi=130)
