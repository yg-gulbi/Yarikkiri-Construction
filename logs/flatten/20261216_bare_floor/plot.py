import sys,os,numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
W,O=sys.argv[1:]; f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False})
def rd(k):
    p=f'{W}/{k}_s05_roll/samples.csv'; return pd.read_csv(p if os.path.exists(p) else p+'.gz')
def b(g,c,w=5): 
    t=g.groupby((g.tcp_x/w).round()*w)[c].agg(['mean','std','size']); return t[t['size']>30]
A,F15,F30=rd('20261216_074944'),rd('20261216_075359'),rd('20261216_075602')
fig,ax=plt.subplots(2,1,figsize=(11,8.5),sharex=True,layout='constrained')
print('공중 앞으로: x별 fz (1회,2회), z')
P={}
for k,g in A[A.phase=='air_roll_fwd'].groupby('pass'):
    P[k]=b(g,'ext_fz')['mean']; ax[0].plot(P[k].index,P[k],color='#f47230',lw=2,ls=['--',':'][k-1],label=f'공중, 안 닿음 {k}회')
    print(k,'x>=450 평균 %.2f σ %.2f'%(g[g.tcp_x>=450].ext_fz.mean(),g[g.tcp_x>=450].ext_fz.std()))
t=pd.DataFrame(P).sort_index(ascending=False).round(2); print(t.T.to_string())
ba=A[A.phase=='air_roll_back']; print('뒤로 x>=450', ba[ba.tcp_x>=450].groupby('pass').ext_fz.mean().round(2).to_dict())
for g,n,c in((F15,1.5,'#257de0'),(F30,3.0,'#0e3d7e')):
    r=g[g.phase=='roll']; q=b(r,'ext_fz'); z=b(r,'tcp_z',2)
    ax[0].plot(q.index,q['mean'],color=c,lw=2,label=f'{n:g} N 지시로 굴림'); ax[1].plot(z.index,z['mean'],color=c,lw=2.5,label=f'{n:g} N 지시')
    print(n,'굴림 x>=450 fz %.2f'%r[r.tcp_x>=450].ext_fz.mean()); print('  z',{int(x):round(v,2) for x,v in z['mean'].sort_index(ascending=False).items() if n==3 or x%20==0})
    d=g[g.phase=='down']; print('  down z %.1f→%.1f, 마지막 3mm fz'%(d.tcp_z.iloc[0],d.tcp_z.iloc[-1]), d.groupby(d.tcp_z.round(0)).ext_fz.mean().round(2).to_dict()); s=g[g.phase=='settle']; print('  settle z %.2f→%.2f fz %.2f'%(s.tcp_z.iloc[0],s.tcp_z.iloc[-1],s.ext_fz.tail(500).mean()))
for a in ax: a.axvspan(392,445,color='#b5b4ad',alpha=.2,lw=0); a.grid(alpha=.15); a.spines[['top','right']].set_visible(False)
ax[1].axhline(7.2,color='#008a17',lw=1.5,ls='--',label='스터드 윗면에서 정상 값 7.2 mm'); ax[1].axhline(5.7,color='#666666',lw=1,ls=':',label='자동 정지 한계 5.7 mm')
ax[0].text(418,0.15,'몰아 둔 모래',ha='center',color='#666666'); ax[1].text(418,13.2,'몰아 둔 모래',ha='center',color='#666666')
ax[0].set(title='빈 바닥: x 위치별 읽힌 힘 (로봇 쪽으로 이동)',ylabel='위로 미는 힘 (N)',ylim=(0,5.6)); ax[1].set(title='빈 바닥: x 위치별 롤러 높이',ylabel='z (mm)',ylim=(5,14),xlabel='x (mm)   ← 로봇에서 먼 쪽          로봇 쪽 →'); ax[1].set_xlim(572,392)
ax[0].legend(frameon=False,ncol=2,loc='upper left',fontsize=9); ax[1].legend(frameon=False,ncol=2,loc='upper left',fontsize=9)
fig.savefig(O+'/bare_floor.png',dpi=130)
