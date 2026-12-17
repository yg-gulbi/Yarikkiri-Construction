"""롤러 힘 근거 그림. 사용: python3 plot.py <로그 폴더> <출력 폴더>"""
import sys,os,numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
W,O=sys.argv[1:]; f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False,'font.size':10})
FAKE=[[560,1.62],[550,1.61],[540,1.58],[530,1.57],[520,1.43],[510,1.33],[500,1.28],[490,1.34],[480,1.36],[470,1.42],[460,1.45],[450,1.35],[440,1.34],[430,1.21],[420,1.21],[410,1.21],[400,1.26]]
T=np.array(FAKE,float)[::-1]; fk=lambda x:np.interp(x,T[:,0],T[:,1])
def rd(k):
    p=f'{W}/{k}_s05_roll/samples.csv'; return pd.read_csv(p if os.path.exists(p) else p+'.gz')
def b(g,c,w):
    t=g.groupby((g.tcp_x/w).round()*w)[c].agg(['mean','size']); return t[t['size']>30]['mean']
B1,B2,B3,OR,INK='#84b9f3','#257de0','#0e3d7e','#f47230','#555555'
def fin(fig,ax,n):
    for q in ax: q.grid(alpha=.15); q.spines[['top','right']].set_visible(False); q.legend(frameon=False,fontsize=9,ncol=2,loc='best')
    ax[-1].set_xlabel('x (mm)   ← 로봇에서 먼 쪽          로봇 쪽 →'); fig.savefig(f'{O}/{n}',dpi=130); plt.close(fig)
# 1. 근거
fig,ax=plt.subplots(3,1,figsize=(11,12),layout='constrained')
a=rd('20261215_195710'); c=rd('20261216_074944')
for g,l,s in [(a[a.phase=='air_roll_fwd'],'12-15 19:57','-'),(c[(c.phase=='air_roll_fwd')&(c['pass']==1)&(c.tcp_x>450)],'12-16 07:49 1회','--'),(c[(c.phase=='air_roll_fwd')&(c['pass']==2)&(c.tcp_x>450)],'12-16 07:49 2회',':')]:
    v=b(g[g.tcp_x<566],'ext_fz',5); ax[0].plot(v.index,v,color=INK,ls=s,lw=1.5,label=l)
    print('공중',l,'x450~565 평균 %.2f'%g[(g.tcp_x>450)&(g.tcp_x<565)].ext_fz.mean())
ax[0].plot(T[:,0],T[:,1],color=OR,lw=3,label='코드에 넣은 표'); ax[0].set(title='① 공중에서 로봇 쪽으로 움직일 때 읽힌 힘 = 가짜 힘',ylabel='힘 (N)',ylim=(0,2.5),xlim=(572,395))
for n,k,co in [(1.0,'20261216_070443',B1),(1.5,'20261216_070649',B2),(2.0,'20261216_070903',B3)]:
    g=rd(k); r=g[g.phase=='roll']; z=b(r,'tcp_z',2); ax[1].plot(z.index,z,color=co,lw=2.5,label=f'{n:g} N'+('' if n==2 else ' (너무 들려 자동 중단)'))
    if n<2: ax[1].plot(z.index[0],z.iloc[0],'x',color=co,ms=10,mew=3)
    print('모래',n,'z %.1f → %.1f'%(r.tcp_z.iloc[0],r.tcp_z.iloc[-1]),'끝 x %.0f'%r.tcp_x.iloc[-1])
ax[1].set(title='② 모래 위에서 힘을 바꿔 굴림 (모래 상태는 실행마다 조금 다름, X 표시 = 중단)',ylabel='롤러 높이 z (mm)',xlim=(572,395))
x=T[:,0]; ax[2].fill_between(x,0,T[:,1],color=OR,alpha=.35,lw=0,label='가짜 힘 (표)'); ax[2].fill_between(x,T[:,1],T[:,1]+1.5,color=B2,alpha=.35,lw=0,label='모래를 누를 힘 1.5 N')
ax[2].plot(x,T[:,1]+1.5,color=B3,lw=2.5,label='로봇에 지시하는 힘')
for q in (560,500,460,400): ax[2].annotate(f'{fk(q)+1.5:.2f}',(q,fk(q)+1.5),xytext=(0,6),textcoords='offset points',ha='center')
ax[2].set(title='③ 지시 힘 = 1.5 N + 그 위치의 가짜 힘',ylabel='힘 (N)',ylim=(0,4.2),xlim=(572,395)); fin(fig,ax,'force_basis.png')
# 2. 실기 확인
fig,ax=plt.subplots(2,1,figsize=(11,9),sharex=True,layout='constrained')
P=rd('20261216_082342'); R=rd('20261216_081442'); L=rd('20261216_075359'); Z={}
xs=np.linspace(451,570,200); ax[0].plot(xs,fk(xs)+1.5,color='black',lw=1.5,ls=(0,(1,1)),label='지시 힘 (1.5 N + 표)'); ax[0].plot(xs,fk(xs),color=INK,lw=1.2,label='가짜 힘 표')
for g,co,l in [(R,B2,'2.0 N 고정'),(P,OR,'위치별 힘')]:
    for p,s in ((1,'-'),(2,'--')):
        r=g[(g.phase=='roll')&(g['pass']==p)]; F=b(r,'ext_fz',5); z=b(r,'tcp_z',1); Z[l,p]=z
        ax[0].plot(F.index,F,color=co,ls=s,lw=2,label=f'{l} {p}회'); ax[1].plot(z.index,z,color=co,ls=s,lw=2,label=f'{l} {p}회')
        e=(r.ext_fz-fk(r.tcp_x)); print(l,p,'읽힌 %.2f, 가짜 힘 뺀 %.2f'%(r.ext_fz.mean(),e.mean()))
        dt=r.t.diff().values; i=np.where(dt>.05)[0]
        if len(i): d=r.tcp_z.values[i]-r.tcp_z.values[i-1]; dx=r.tcp_x.values[i-1]-r.tcp_x.values[i]; print('  명령 때 끊김 %d회 합 %.1f s / 줄 %.1f s, 이동 %.1f mm, 높이 변화 중앙 %.2f 최대 %.2f'%(len(i),dt[i].sum(),r.t.iloc[-1]-r.t.iloc[0],dx.mean(),np.median(abs(d)),abs(d).max()), np.round(d,2).tolist())
        zz=r.tcp_z.values; tt=r.t.values; j=np.searchsorted(tt,tt+.52); ok=j<len(tt); dd=abs(zz[j[ok]]-zz[ok]); print('  아무 0.52 s 사이 높이 변화 중앙 %.2f p95 %.2f 최대 %.2f'%(np.median(dd),np.quantile(dd,.95),dd.max()))
r=L[(L.phase=='roll')&(L.tcp_x>450)]; z=b(r,'tcp_z',1); ax[1].plot(z.index,z,color=B1,lw=2,label='1.5 N 고정 (07:53)')
ax[1].axhline(7.2,color='#008a17',lw=1.2,ls='--',label='스터드 윗면 예상 7.2')
for l in ('2.0 N 고정','위치별 힘'):
    d=(Z[l,1]-Z[l,2]).dropna(); print(l,'반복 차 중앙 %.2f p90 %.2f 최대 %.2f @x%.0f'%(d.abs().median(),d.abs().quantile(.9),d.abs().max(),d.abs().idxmax()))
m=lambda l:(Z[l,1]+Z[l,2])/2
d=(m('2.0 N 고정')-m('위치별 힘')).dropna(); print('2.0 − 위치별 높이 중앙 %.2f 평균 %.2f'%(d.median(),d.mean())); d=(z-m('위치별 힘')).dropna(); print('1.5 − 위치별 높이 중앙 %.2f 범위 %.2f~%.2f'%(d.median(),d.min(),d.max()))
ax[0].set(title='빈 바닥: 지시한 힘과 실제로 읽힌 힘',ylabel='힘 (N)',ylim=(0,6)); ax[1].set(title='빈 바닥: 롤러 높이',ylabel='z (mm)',ylim=(4.5,11.5),xlim=(572,450)); fin(fig,ax,'force_check.png')
