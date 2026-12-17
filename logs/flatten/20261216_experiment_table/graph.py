import sys,os,numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
W,O=sys.argv[1:]; f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False})
B,R,G,K='#257de0','#f47230','#008a17','#555555'
runs=[('20261215_205641','어제 20:56','2.0 고정','5'),
('20261216_083813','08:38','1.0 +가짜','5'),('20261216_084143','08:41','1.5 +가짜','5'),('20261216_091240','09:12','1.5 +가짜','2.5'),('20261216_091640','09:16','0.5 +가짜','2.5'),
('20261216_081442','08:14 빈 바닥','2.0 고정','5'),('20261216_082342','08:23 빈 바닥','1.5 +가짜','5')]
Z={}
for k,*_ in runs:
    p=f'{W}/{k}_s05_roll/samples.csv'; g=pd.read_csv(p if os.path.exists(p) else p+'.gz'); r=g[g.phase=='roll']
    Z[k]=[q.groupby(q.tcp_x.round())['tcp_z'].mean() for _,q in r.groupby('pass')]
fig,ax=plt.subplots(2,4,figsize=(15,7.5),sharex=True,sharey=True,layout='constrained'); out=[]
ax[1,3].axis('off')
for q,(k,t,n,v) in zip(ax.flat,runs):
    a,b=Z[k]; d=(b-a).dropna(); m,w=d.median(),d[d.abs().idxmax()]; out.append((t,n,v,m,w)); print(k,t,n,v,'중앙 %.2f 최대 %.2f n %d x %.0f~%.0f'%(m,w,len(d),d.index.min(),d.index.max()))
    q.plot(a.index,a,color=B,lw=2.2,label='첫 번째'); q.plot(b.index,b,color=R,lw=2.2,label='두 번째'); good=abs(m)<=.5
    q.set_title(f'{t}\n{n}, {v} mm/s',fontsize=12); q.text(.04,.95,f'차이 {m:+.2f} mm',transform=q.transAxes,va='top',fontsize=11); q.grid(alpha=.15); q.spines[['top','right']].set_visible(False)
ax[0,0].legend(frameon=False,loc='lower left'); ax[0,0].set_xlim(572,395)
for q in ax[:,0]: q.set_ylabel('롤러 높이 z (mm)')
ax[0,3].tick_params(labelbottom=True)
for q in ax[1]: q.set_xlabel('x (mm)   로봇 쪽 →')
fig.suptitle('같은 줄을 두 번 굴린 높이 (두 선이 겹칠수록 좋음)',fontsize=15); fig.savefig(O+'/e24_repeat_lines.png',dpi=110); plt.close(fig)
fig,ax=plt.subplots(figsize=(11,6.5),layout='constrained'); ax.axvspan(-.5,.5,color=G,alpha=.12,label='합격 범위 ±0.5 mm'); 
for i,(t,n,v,m,w) in enumerate(out):
    ax.plot([0,m],[i,i],color=B,lw=7,solid_capstyle='butt',label='중앙값' if i==0 else None); ax.plot(w,i,'o',ms=8,mfc='white',mec=R,mew=2,label='가장 큰 차이' if i==0 else None)
    ax.text(2.5,i,f'{m:+.2f}',va='center',ha='right',fontsize=11)
ax.axvline(0,color=K,lw=1); ax.axhline(4.5,color='#bbbbbb',lw=1); ax.set_yticks(range(len(out)),[f'{t}   {n}, {v} mm/s' for t,n,v,*_ in out],fontsize=11); ax.invert_yaxis(); ax.text(2.5,-.75,'중앙값',ha='right',fontsize=10,color=K)
lo=min(w for *_,w in out); ax.set(xlim=(min(-7.5,lo-.5),2.6),xlabel='두 번째 − 첫 번째 높이 (mm)     ← 낮아짐     높아짐 →',title='같은 줄을 두 번 굴렸을 때 높이 차이'); ax.legend(frameon=False,loc='upper center',bbox_to_anchor=(.5,-.1),ncol=3); ax.spines[['top','right','left']].set_visible(False); ax.grid(axis='x',alpha=.15)
fig.savefig(O+'/e24_repeat_diff.png',dpi=110)
