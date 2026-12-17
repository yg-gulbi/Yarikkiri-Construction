"""통합 계획기로 12-15 21:26·21:33 지도를 다시 계획 (넘친 실기 계획과 같은 모델로 비교)"""
import sys,time,json,datetime,numpy as np
R='/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/'; sys.path.insert(0,R+'ws_cobot1/src/paving_flatten')
from paving_flatten import plan_roller as Q, plan_y as P; from paving_flatten.params import PARAMS
c=dict(PARAMS,roller_sleeve_mm=1.0); L=R+'logs/flatten/'; print(datetime.datetime.now().isoformat())
lanes,pts=Q.load(L+'20261215_212649_s05_roll',L+'20261215_213312_s04_surf',c); pts=[q for q in pts if q[0]!=654]
t=time.time(); pl=Q.plan(lanes,pts,c); print(f'{time.time()-t:.0f} s',pl['info']); print('\n'.join(Q.lines(pl))); Q.plot(pl,L+'20261216_integrate/replan.png')
old=json.load(open(L+'20261215_plan_sweep1/plan_yx.json'))['sweeps']; G=P.ensemble(pl['H']); lost=0
for s in old: lost=lost+P.apply(G,dict(s,cut=s['z']),pl['T'],c)
f=P.flat2d(G); print(f'넘친 계획을 같은 지도로: σ {f.mean():.2f} 최악 {f.max():.2f}, 잃음 {lost.mean()/1000:.1f} 최대 {lost.max()/1000:.1f} cm³')
