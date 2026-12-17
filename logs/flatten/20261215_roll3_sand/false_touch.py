"""2회차 닿음이 공중 거짓 닿음인지: 내려가는 중 힘 잡음, 닿은 뒤 z 하강 속도, 1회차 자갈 윗면과 간격"""
import pandas as pd,numpy as np,os
for d in ['20261215_182125_s05_roll','20261215_183109_s05_roll','20261215_172626_s05_roll']:
    f=d+'/samples.csv'; f=f if os.path.exists(f) else f+'.gz'
    D=pd.read_csv(f)
    for k in sorted(D['pass'].unique()):
        P=D[D['pass']==k]; w=P[P.phase=='down'].copy(); b=P[P.phase=='base']
        w['jb']=w.jw_fz-b.jw_fz.mean()
        print(f'== {d} pass {k} down {len(w)} z {w.tcp_z.iloc[0]:.2f}->{w.tcp_z.iloc[-1]:.2f}')
        w['zb']=(w.tcp_z//1.5*1.5)
        print(w.groupby('zb')[['dfz','jb']].agg(['mean','std','max']).round(2).iloc[::-1].to_string())
        print('마지막 12 dfz',w.dfz.tail(12).round(2).tolist(),'z',w.tcp_z.tail(3).round(2).tolist())
D=pd.read_csv('20261215_183109_s05_roll/samples.csv')
r1=D[(D['pass']==1)&(D.phase=='roll')]; r2=D[(D['pass']==2)&(D.phase=='roll')].copy()
p1=r1.groupby(r1.tcp_x.round()).tcp_z.median()
r2['s']=(r2.t-r2.t.iloc[0])//1; g=r2.groupby('s')[['tcp_x','tcp_z','ext_fx','dfz']].mean(); g['vz']=g.tcp_z.diff(); g['gap']=g.tcp_z-[p1.get(round(x),np.nan) for x in g.tcp_x]
print(g.round(2).to_string())
for k,r in((1,r1),(2,r2)):
    u=r[r.tcp_x<575]; tt=np.arange(u.t.min(),u.t.max(),.005)
    for c in('dfz','ext_fx'):
        y=np.interp(tt,u.t,u[c]); y-=np.polyval(np.polyfit(tt,y,3),tt); S=abs(np.fft.rfft(y*np.hanning(len(y))))*4/len(y);F=np.fft.rfftfreq(len(y),.005);m=F>3;print(k,c,'3Hz 이상 최대',round(F[m][S[m].argmax()],2),round(S[m].max(),2))
