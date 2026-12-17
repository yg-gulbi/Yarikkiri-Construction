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
P.Y_REACH=34
# 90° 쓸기 3번: step5 탐색 결과에서 시작점만 양쪽 벽(±34)에 붙임 (사용자 요청) → 그 뒤 예상 지도로 x 만 다시 계획
ys=[dict(axis='y',xc=xc,y0=a,y1=b,z=z) for xc,a,b,z in((559,34,-5,11.83),(571,34,-20,12.33),(559,-34,20,13.83))]
Gy=G0.copy()
for s in ys: P.apply(Gy,dict(s,cut=s['z']),T,c)
b=P.band(0.0); xs=[float(x) for x in range(P.WALL_X[0],P.WALL_X[1]+1)]; zs=[float(v) for v in Gy[:,P.iy(b[0]):P.iy(b[-1])+1].mean((0,1))]
sw,xi=S.build_sweeps(xs,zs,trap_mean(xs,zs),c); sw=[dict(s,axis='x') for s in sw]; full=ys+sw; fi=dict(input=dict(offset=0.0),y='고정',x=xi)
print('맞춤값',fi['input']['offset'],'y',fi['y'],'T',T)
G=G0.copy(); lost=np.zeros(len(P.D)); f0=P.flat2d(G).mean()
for s in full:
    lost+=P.apply(G,dict(s,cut=s['z']),T,c); print('  ',s['axis'],{k:round(s[k],2) for k in('xc','y0','y1','x0','x1','z') if k in s},'뒤 면 σ',round(P.flat2d(G).mean(),2))
f=P.flat2d(G); print(f'면 σ {f0:.2f} → 평균 {f.mean():.2f} 최악 {f.max():.2f}, 잃음 {lost.mean()/75:.0f} mm²')
L_=lambda v:'"['+', '.join(f'{a:.2f}' for a in v)+']"'
a=F.to_drag_args(sw,c).replace('pause_between:=false','pause_between:=true')+''.join(f' -p {k}:={L_([s[q]-(0.4 if q in ("y0","y1") else 0) for s in ys])}' for k,q in(('y_xc','xc'),('y_from','y0'),('y_to','y1'),('y_z','z')))
for n,extra in(('run_dry3.sh',' -p y_dry:=true'),('run_yx3.sh','')):
    open(n,'w').write("ros2 run paving_flatten scraper_pick --ros-args -p tool:=scraper -p action:=probe -p start_y:=-118.5 -p start_z:=21.2 \\\n  -p drag_args:='"+a+extra+"'\n")
json.dump(dict(T=T,sweeps=full,info=fi),open('plan_yx3.json','w'),ensure_ascii=False,default=float)
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.family']=['Noto Sans CJK KR','DejaVu Sans']; plt.rcParams['axes.unicode_minus']=False
XX=list(range(360,654)); YY=list(range(-37,38)); fg,ax=plt.subplots(2,1,figsize=(10,6),sharex=True,constrained_layout=True)
for q,A,t in((ax[0],G0[0],'지금 (잰 지도, 고무 1 mm 뺌)'),(ax[1],G.mean(0),f'90° {len(ys)}번 + 길이 방향 {len(sw)}번 뒤 예상 (모델, 실측 아님)')):
    im=q.pcolormesh(XX,YY,A[np.ix_([P.iy(y) for y in YY],[P.ix(x) for x in XX])]-T,cmap='RdBu_r',vmin=-6,vmax=6); q.set_title(t); q.set_ylabel('y 가운데 기준 mm (+ 왼쪽)')
ax[1].set_xlabel('x mm (오른쪽이 로봇에서 먼 쪽)'); fg.colorbar(im,ax=ax,label=f'목표 {T:.1f} mm 대비 높이 mm'); fg.savefig('plan_yx3.png',dpi=110)
