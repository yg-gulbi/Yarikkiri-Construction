"""x570 실행: 2회차 거짓 닿음 원인(0점 잡는 시점 힘 변화), 1회차 보정 힘·높이, 18:31 1회차와 높이 비교"""
import pandas as pd,numpy as np,datetime
print('start',datetime.datetime.now().isoformat())
D=pd.read_csv('20261215_195937_s05_roll/samples.csv')
for k in(1,2):
    P=D[D['pass']==k]; b=P[P.phase=='base'].copy(); w=P[P.phase=='down'].copy()
    b['s']=(b.t-b.t.iloc[0])//.1*.1; print(k,'base 0.1s: fz',b.groupby('s').ext_fz.mean().round(2).tolist()); print('   fx',b.groupby('s').ext_fx.mean().round(2).tolist()); print('   x',b.tcp_x.iloc[[0,-1]].round(2).tolist(),'q3',b.q3.iloc[[0,-1]].round(2).tolist())
    w['s']=(w.t-w.t.iloc[0])//.1*.1; g=w.groupby('s')[['tcp_z','q3','ext_fx','ext_fz','dfz','jw_fz']].mean().round(2); print(g.iloc[::max(1,len(g)//14)].to_string())
r1=D[(D['pass']==1)&(D.phase=='roll')]; r2=D[(D['pass']==2)&(D.phase=='roll')]
O=pd.read_csv('20261215_183109_s05_roll/samples.csv'); o=O[(O['pass']==1)&(O.phase=='roll')]
f=lambda r:r.groupby(np.floor(r.tcp_x)).tcp_z.median()
e=(f(r1)-f(o)).dropna(); 
for nm,q in(('전체',e),('15mm 뺌',e[e.index<555])): print('19:59 1회 − 18:31 1회 높이',nm,'중앙값',round(q.median(),3),'|차| 중앙값',round(q.abs().median(),3),'|차| 90%',round(q.abs().quantile(.9),3),'최대',round(q.abs().max(),3),'n',len(q))
print((e.groupby(e.index//10*10).mean()).iloc[::-1].round(2).to_dict())
print('r1 z',f(r1).groupby(lambda x:x//10*10).mean().iloc[::-1].round(2).to_dict())
for r,n in((r1,1),(r2,2)): print(n,'fx max jump check',r.ext_fx.rolling(50).median().diff(50).abs().max().round(2))
print('end',datetime.datetime.now().isoformat())
