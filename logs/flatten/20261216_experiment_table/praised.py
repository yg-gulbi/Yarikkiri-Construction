import sys,glob,pandas as pd,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
W,O=sys.argv[1:]; f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False})
B,R,G='#257de0','#f47230','#008a17'
def load(k,n=1):
    g=pd.read_csv(glob.glob(f'{W}/roll[34]/logs/flatten/{k}_s05_roll/samples.csv*')[0]); g=g[(g.phase=='roll')&(g['pass']==n)]
    return g.groupby((g.tcp_x/3).round()*3)[['tcp_z','ext_fz']].mean()
P=[('① 어제 20:46, 모래, 2 N 고정\n"훨씬 좋은것 같아, 잘 돌고" · 자국 1~2 mm',[('20261215_204614','20:46 (2 N)',G,'-'),('20261215_204955','20:49 (2 N, 한 번 더)','#777777','--')]),
('② 오늘 07:06, 모래, 1.5 N 고정\n"1.5가 가장 좋은것 같아"',[('20261216_070649','07:06 (1.5 N)',R,'-'),('20261216_070903','07:09 (2 N)',G,'-')]),
('③ 오늘 07:53, 빈 바닥, 1.5 N 고정\n"잘 가는건 1.5N이었는데"',[('20261216_075359','07:53 (1.5 N)',R,'-'),('20261216_081442','08:14 (2 N)',G,'-'),('20261216_082342','08:23 (1.5 N + 가짜 힘)',B,'-')])]
fig,ax=plt.subplots(2,3,figsize=(16,8.5),sharex=True,sharey='row',layout='constrained')
for j,(t,rs) in enumerate(P):
    a,b=ax[:,j]; a.set_title(t,fontsize=12.5)
    for k,l,c,s in rs:
        g=load(k); g=g[g.index>=(445 if j==2 else 0)]; a.plot(g.index,g.tcp_z,s,color=c,lw=2.3,label=l); b.plot(g.index,g.ext_fz.rolling(5,center=True,min_periods=1).mean(),s,color=c,lw=2)
        print(k,l,'z %.2f~%.2f 처음 %.2f 끝 %.2f 힘중앙 %.2f 끝x %.0f'%(g.tcp_z.min(),g.tcp_z.max(),g.tcp_z.iloc[-1],g.tcp_z.iloc[0],g.ext_fz.median(),g.index.min()))
        if k=='20261216_070649': a.plot(g.index[0],g.tcp_z.iloc[0],'x',ms=10,mew=2.5,color=R); a.annotate('너무 들려서 중단',(g.index[0],g.tcp_z.iloc[0]),xytext=(-8,8),textcoords='offset points',ha='right',fontsize=11)
    a.legend(frameon=False,loc='upper left',fontsize=10.5); b.set_xlabel('x (mm)   로봇 쪽 →')
    for q in(a,b): q.grid(alpha=.15); q.spines[['top','right']].set_visible(False)
ax[0,0].set_ylim(4,26); ax[0,0].set_xlim(575,395); ax[0,0].set_ylabel('롤러 높이 z (mm)'); ax[1,0].set_ylabel('읽힌 힘 (N, 가짜 힘 포함)')
fig.suptitle('"잘 됐다"고 한 실험: ①은 닿아서 굴렀고, ②·③의 1.5 N은 떠 있었던 것으로 보임',fontsize=15)
fig.savefig(O+'/e24_praised_runs.png',dpi=110)
