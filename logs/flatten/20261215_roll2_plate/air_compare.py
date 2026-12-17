"""판 굴리기의 시간별 힘(Fx·Fz)과 공중 이동 때의 힘 치우침 비교"""
import pandas as pd,numpy as np,glob,os,json
D=pd.read_csv('20261215_182125_s05_roll/samples.csv.gz')
for k in (1,2):
    P=D[D['pass']==k]
    for ph in ('base','down','pre_rel'):
        q=P[P.phase==ph]; q=q if ph!='down' else q[q.tcp_z>32]
        print(k,ph,q[['ext_fx','ext_fy','ext_fz','jw_fx','jw_fz']].mean().round(2).to_dict())
    r=P[P.phase=='roll'].copy(); r['s']=(r.t-r.t.iloc[0])//.5*.5
    print(r.groupby('s')[['tcp_x','tcp_z','ext_fx','dfz','jw_fz','tcp_rx','tcp_ry']].mean().round(2).head(14).to_string()); print(r.groupby('s')[['tcp_x','tcp_z','ext_fx','dfz']].mean().round(2).tail(3).to_string())
for f in sorted(glob.glob('*_s05_roll/samples.csv*')):
    if '182125' in f: continue
    H=pd.read_csv(f)
    if not H.phase.astype(str).str.startswith('air_roll').any(): continue
    b=H[H.phase=='base'][['ext_fx','ext_fz','jw_fx','jw_fz']].mean(); print(f,'base',b.round(2).to_dict())
    A=H[H.phase.astype(str).str.startswith('air_roll')].copy(); A['b']=A.tcp_x//20*20
    g=A.groupby(['phase','b'])[['ext_fx','ext_fz','jw_fx','jw_fz']].mean()-b; print(g.round(2).to_string())
