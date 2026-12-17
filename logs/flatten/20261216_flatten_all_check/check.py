import sys,json,numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
W,O,PK=sys.argv[1:]; sys.path.insert(0,PK)
from paving_flatten import plan_roller as Q
from paving_flatten.params import PARAMS
P=Q.P; c=dict(PARAMS,start_y=-118.5); SL=c['roller_sleeve_mm']
f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; fm.fontManager.addfont(f)
plt.rcParams.update({'font.family':fm.FontProperties(fname=f).get_name(),'axes.unicode_minus':False})
R0,R1,S=W+'/20261216_071657_s05_roll',W+'/20261216_073142_s05_roll',W+'/20261216_072211_s04_surf'
fl=json.load(open(W+'/20261216_072134_scr_flatten/run.json'))['flatten']; pl=fl['plan']
L0,pts=Q.load(R0,S,c); H,surf0,ends,w=Q.make_map(L0,pts,SL); print('겹침 주의',w,'predict',pl['predict'])
G=P.ensemble(H); n=0
for s in pl['y_sweeps']+pl['sweeps']: P.apply(G,s,pl['T'],c)
L1,_=Q.load(R1,S,c); _,surf1,_,_=Q.make_map(L1,pts,SL)
xs=[x for x,_ in sorted(surf1.items())[1][1]]
g=lambda s:np.array([[dict(v).get(x,np.nan) for x in xs] for _,v in sorted(s.items())])
A,B=g(surf0),g(surf1); ys=sorted(surf1); C=np.array([[G[:,P.iy(y),P.ix(x)] for x in xs] for y in ys])  # y,x,E
print('롤러 구간 σ: 전 %.2f 후 %.2f 예상 %.2f(가정별 %.2f~%.2f)'%(np.nanstd(A),np.nanstd(B),C.mean(2).std(),C.std((0,1)).min(),C.std((0,1)).max()))
print('평균 전 %.2f 후 %.2f 예상 %.2f'%(np.nanmean(A),np.nanmean(B),C.mean()))
d=B-C.mean(2); print('후−예상: 평균 %+.2f RMS %.2f'%(np.nanmean(d),np.sqrt(np.nanmean(d**2))))
for x in (565,550,530,510,490,470,450,430,410,397):
    i=xs.index(x); print(x,'전 %.2f 후 %.2f 예상 %.2f'%(A[:,i].mean(),B[:,i].mean(),C[:,i].mean()))
m=B.mean(0); k=np.polyfit(xs,m,1); print('후 기울기: 로봇 쪽으로 100 mm 당 %+.2f mm, 기울기 뺀 σ %.2f'%(-k[0]*100,(B-np.polyval(k,xs)).std()))
for nm,r in(('전',R0),('후',R1)):
    s=pd.read_csv(r+'/samples.csv.gz'); 
    for l,q in s.groupby('lane'):
        dn=q[q.phase=='down']; dn=dn[(dn.t>dn.t.min()+1)&(dn.tcp_z>dn.tcp_z.min()+2.5)]; ro=q[q.phase=='roll']
        print(nm,'줄',l,'내려가는 중 %.2f 굴림 %.2f N'%(dn.ext_fz.mean(),ro.ext_fz.mean()))
fig,ax=plt.subplots(figsize=(11,5.6),layout='constrained')
ax.plot(xs,A.mean(0),color='#84b9f3',lw=2,label='쓸기 전 (롤러 3줄 평균)'); ax.plot(xs,B.mean(0),color='#1757ac',lw=2.5,label='쓸기 후 (롤러 3줄 평균)')
ax.fill_between(xs,B.min(0),B.max(0),color='#1757ac',alpha=.12,lw=0,label='쓸기 후 좌우 줄 차이')
xx=np.arange(361,653); E=G[:,P.iy(-22):P.iy(22)+1,P.ix(361):P.ix(652)+1].mean(1)
ax.plot(xx,E.mean(0),color='#f47230',lw=2,ls='--',label='쓸기 후 예상 (가정 12개 평균)')
ax.plot(*zip(*sorted(ends)),'o',color='#84b9f3',mec='#191919',ms=8,label='쓸기 전 스크래퍼 점'); 
for a,b in ((361,396),(570,652)): ax.axvspan(a,b,color='#b5b4ad',alpha=.18,lw=0)
ax.text(611,21.6,'쓸기 후 안 잼',ha='center',color='#666666'); ax.text(378,21.6,'안 잼',ha='center',color='#666666')
ax.set(xlabel='x (mm)   ← 로봇에서 먼 쪽          로봇 쪽 →',ylabel='모래 윗면 높이 z (mm)',ylim=(6,22.5),title='통합 평탄화 전후 (2026-12-16 07:16~07:36)'); ax.set_xlim(655,358)
ax.grid(alpha=.15); ax.spines[['top','right']].set_visible(False); ax.legend(frameon=False,ncol=2,loc='lower center')
fig.savefig(O+'/before_after.png',dpi=130)
