"""실행마다 같은 x 의 높이(10 mm 평균), 끄는 힘 Fx(0점 대비)·비율"""
import pandas as pd,numpy as np,os,glob,datetime
print('start',datetime.datetime.now().isoformat()); Z={};F={}
A=pd.read_csv('20261215_195710_s05_roll/samples.csv'); a=A[A.phase=='air_roll_fwd']; af=a.groupby(a.tcp_x//10*10).ext_fx.mean()-A[A.phase=='base'].ext_fx.mean()
for d in ['20261215_183109_s05_roll','20261215_195937_s05_roll',*sorted(glob.glob('20261215_2*_s05_roll'))]:
    f=d+'/samples.csv'; D=pd.read_csv(f if os.path.exists(f) else f+'.gz')
    P=D[D['pass']==1]; r=P[P.phase=='roll']; g=r.groupby(r.tcp_x//10*10); t=d[9:15]; Z[t]=g.tcp_z.mean(); F[t]=g.ext_fx.mean()-P[P.phase=='base'].ext_fx.mean()-af
print(pd.DataFrame(Z).iloc[::-1].round(2).to_string()); print('Fx 공중 뺌 (183109 는 튀기 전 0점이라 무시)'); print(pd.DataFrame(F).iloc[::-1].round(2).to_string())
print('end',datetime.datetime.now().isoformat())
