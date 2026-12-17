"""수정한 roller_map.Session.touchdown·follow(settle) 에 실제 로그를 그대로 흘려 본다. 로그가 끝나면 '끝까지 안 닿음'."""
import sys,glob,os,types,datetime,pandas as pd
sys.path.insert(0,'/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/ws_cobot1/src/paving_flatten')
from paving_flatten import roller_map as rm
print('start',datetime.datetime.now().isoformat())
class End(Exception): pass
class R:
    last_joint=None
    def __init__(s,D): s.rows=iter(D[['t','tcp_z','tcp_x','dfz']].itertuples(index=False)); s.z=None
    def read(s,timeout=None):
        try:t,s.z,x,f=next(s.rows)
        except StopIteration: raise End
        C[0]=t; return [x,0,s.z,0,0,0],[0,0,f,0,0,0]
    def move_line(s,*a,**k):pass
    def stop(s,m):return True
    def is_moving(s):return True
class Log:
    def add(s,r):pass
    def event(s,l,m): print('     ',m)
C=[0.0]; rm.time=types.SimpleNamespace(monotonic=lambda:C[0],sleep=lambda s:None)
c=dict(floor_z=0,floor_margin=1.0,vel_down=1.0,gap_s=.1,gap_abort_s=5,force_max_n=20,stop_n=1.5,n_stop=30,sink_mm=8,lift_mm=8,settle_mm=.05,settle_max_s=10.0,vel=5)
for f in sorted(glob.glob('20261215_*_s05_roll/samples.csv*')):
    D=pd.read_csv(f)
    for k in sorted(D['pass'].unique()):
        P=D[D['pass']==k]; w=P[P.phase=='down']
        if len(w)<100: continue
        C[0]=w.t.iloc[0]; r=R(w); print(f[9:15],k,'원래 닿음 z',round(w.tcp_z.iloc[-1],2),'내려간 시간',round(w.t.iloc[-1]-w.t.iloc[0],1))
        try: print('   새 판정: 닿음 z',round(rm.Session(r,Log(),c).touchdown(0,0,99,[0,0,0],[0]*6),2))
        except End: print('   새 판정: 기록 구간에서는 닿음 아님')
        h=P[P.phase=='hold']
        if len(h)>100:
            C[0]=h.t.iloc[0]; r=R(h)
            try:
                o,why=rm.Session(r,Log(),c).follow('settle',h.tcp_z.iloc[-1],[0]*6,settle=True); print('   출발 대기',why,round(C[0]-h.t.iloc[0],2),'s, 최종 높이와 차',round(o[-1][1]-h.tcp_z.tail(2000).mean(),3))
            except End: print('   출발 대기: 기록 안에 안 멈춤')
print('end',datetime.datetime.now().isoformat())
