"""(1) 스크래퍼 점별 마지막 힘 변화 (x 595 거짓 닿음 여부) (2) 595 포함·제외 지도 합치기와 겹침점별 차이"""
import sys,datetime,json,os,numpy as np,pandas as pd
from paving_flatten import height_map as hm
L='../../../logs/flatten/'; print('start',datetime.datetime.now().isoformat())
D=pd.read_csv(L+'20261215_210931_s04_surf/samples.csv'); print(list(D.columns)[:12], D.phase.unique() if 'phase' in D else '')
key=[c for c in('point','i','x_target','idx','n') if c in D.columns]
D['xt']=D.tcp_x.round(); 
jc=[c for c in('jw_fz','q3') if c in D]
for x in(610,595,580,565,400,361):
    P=D[(abs(D.tcp_x-x)<.6)]; 
    if 'phase' in D: P=P[P.phase.astype(str).str.contains('down|desc')]
    if len(P)<5: print(x,'없음'); continue
    e=P.t.iloc[-1]; g=P[P.t>e-1.2]; s=((g.t-e)//.1*.1).round(1); print('x',x,'n',len(P),'z',P.tcp_z.iloc[0].round(1),'->',P.tcp_z.iloc[-1].round(2)); print(g.groupby(s)[['tcp_z','ext_fz','ext_fx',*jc]].mean().round(2).T.to_string())
lanes=hm.load_lanes([L+'20261215_210323_s05_roll'],hm.PARAMS['start_y']); rows=hm.analyze(L+'20261215_210931_s04_surf')['rows']
mean=lambda x:[round(dict(c).get(x,float('nan')),2) for c in lanes.values()]
print('줄',list(lanes))
for x in(565,550,420,400):
    z=[r['z'] for r in rows if r['x']==x][0]; m=mean(x); print('겹침',x,'스크래퍼',round(z,2),'롤러 줄별',m,'평균과 차',round(z-np.mean(m),2),'최고 줄과 차',round(z-max(m),2))
for nm,skip in(('전체',()),('595 제외',(595,))):
    R=[r for r in rows if r['x'] not in skip]; m=hm.build(lanes,[(r['x'],r['z']) for r in R],{r['x'] for r in R if r['empty']})
    print(nm,'T',m['T'],'info',m['info'],'경고',m['warnings'],'x',m['xs'][0],m['xs'][-1]); t=dict(zip(m['xs'],m['zs'])); print('  ',{int(x):t[x] for x in m['xs'] if int(x)%20==0})
    n='map_all' if not skip else 'map_no595'; json.dump(m,open(L+f'20261215_three_lanes/{n}.json','w'),ensure_ascii=False); hm.plot(m,L+f'20261215_three_lanes/{n}.png')
    z=np.array(m['zs']); print('   평탄도 σ',z.std().round(2),'범위',z.min(),z.max())
print('end',datetime.datetime.now().isoformat())
