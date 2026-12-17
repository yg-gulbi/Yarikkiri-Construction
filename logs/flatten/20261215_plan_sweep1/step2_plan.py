"""플래너(v3-planner 9dde412)로 쓸기 계획. 높이는 스크래퍼 기준: 롤러 줄 − 1.0 (고무 두께), 끝점은 그대로. x 654 는 벽에 닿아 제외.
x 쓸기만 / y+x 를 2D 예상 지도(12가지 가정)로 비교하고, x 쓸기 명령 인자를 만든다."""
import sys,datetime,json,numpy as np
W='/home/yg-gulbi/ws_cobot_pjt/C_1_project/'
V=W+'ws_cobot_pjt/ws_cobot1/src/paving_flatten/paving_flatten/'
sys.path.insert(0,W+'flatten_v3_planner/ws_cobot1/src/paving_flatten')
import importlib.util
def v3(n):
    s=importlib.util.spec_from_file_location('v3_'+n,V+n+'.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
from paving_flatten import plan_y as P, plan_sweep as S, roller_plan as RP, flatten_steps as F
from paving_flatten.surface_report import trap_mean, analyze
c=dict(v3('params').PARAMS); c['flat_planner']='robust'
hm=v3('height_map'); L=W+'ws_cobot_pjt/logs/flatten/'
print('start',datetime.datetime.now().isoformat(),'far',c['flat_far_x'],'end',c['flat_end_x'],'ENS',S.ROBUST_ENS[0],S.ROBUST_ENS[-1],'z 하한',c['floor_z']+c['floor_margin'],'start_z',c['start_z'])
RUB=1.0
lanes={y:[(x,z-RUB) for x,z in q] for y,q in hm.load_lanes([L+'20261215_212649_s05_roll'],-118.5).items()}
pts=[(r['x'],r['z']) for r in analyze(L+'20261215_213312_s04_surf')['rows'] if r['x']!=654]
surf={y:RP.roller_surface(q) for y,q in lanes.items()}; mean=RP.lane_mean(surf); lo,hi=mean[0][0],mean[-1][0]
ends=[(x,z) for x,z in pts if not lo<=x<=hi]
for x,z in pts:
    if lo<=x<=hi: print('겹침',x,'스크래퍼',round(z,2),'줄(고무 뺌)',[round(dict(q)[x],2) for q in surf.values()])
xz=sorted(mean+ends); xs=[float(x) for x,_ in xz]; zs=[z for _,z in xz]
G0=P.ensemble(P.map_from_lanes(surf,ends)); T=float(G0[0].mean())
sw,info=S.build_sweeps(xs,zs,trap_mean(xs,zs),c); Tw=info['T_plan']
print('Tw',Tw,'robust',info['robust'])
def run(sws):
    G=G0.copy(); lost=np.zeros(len(P.D))
    for s in sws: lost+=P.apply(G,s,Tw,c)
    return G,lost
def rep(n,G,lost=None):
    f=P.flat2d(G); m=G[:,:,P.ix(365):P.ix(650)+1]; prof=m[:,P.iy(-37):P.iy(37)+1].mean(1).std(1)
    print(f'{n}: 면 σ 평균 {f.mean():.2f} 최악 {f.max():.2f} | 길이 방향 σ {prof.mean():.2f}~{prof.max():.2f}'+('' if lost is None else f' | 잃음 {lost.mean()/75:.0f} mm²'))
    return f
rep('지금',G0); G=G0.copy()
for k,s in enumerate(sw,1):
    P.apply(G,s,Tw,c); ext=G[:,P.iy(-37):P.iy(37)+1]
    print(f"  x쓸기 {k}: {s['x0']:.0f} → {s['x1']:.0f} 날 z {s['z']:.2f} (T{s['z']-Tw:+.1f}) 뒤 면 σ {P.flat2d(G).mean():.2f}")
G1,l1=run(sw); rep('x 쓸기만',G1,l1)
for x in (640,600,560,540,520,480,440,400,370): print('   x',x,'지금',[round(float(G0[0][P.iy(y),P.ix(x)]),1) for y in(-22,0,22)],'→ 예상 평균',[round(float(G1[:,P.iy(y),P.ix(x)].mean()),1) for y in(-22,0,22)])
ys,Gy,yi=P.plan_y(G0,T,c,P.cross); print('y 계획',yi,[(s['xc'],s['y0'],s['y1'],round(s['z'],1)) for s in ys])
full,fi=RP.build_plan_roller(lanes,ends,c); G2,l2=run([dict(s,cut=s['z']) for s in full]); rep(f'y {len(ys)}번 + x 쓸기',G2,l2)
json.dump(dict(Tw=Tw,sweeps=sw,info=info,ends=ends,xs=xs,zs=zs),open('plan.json','w'),ensure_ascii=False,default=float)
print('drag_args',F.to_drag_args(sw,c)); print('end',datetime.datetime.now().isoformat())
