"""지도 확인: v3 height_map 으로 롤러 3줄·스크래퍼 점 읽기"""
import sys,datetime
R='/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/'
sys.path.insert(0,R+'ws_cobot1/src/paving_flatten')
from paving_flatten import height_map as hm
print(datetime.datetime.now().isoformat())
L=R+'logs/flatten/'
for t in('20261215_211843_s05_roll','20261215_212649_s05_roll'):
    l=hm.load_lanes([L+t],-118.5); print(t,list(l))
    for x in range(570,395,-10): print(x,[round(dict(c).get(x,float('nan')),2) for c in l.values()])
for r in hm.analyze(L+'20261215_213312_s04_surf')['rows']: print(r)
m=hm.build(l,[(r['x'],r['z']) for r in hm.analyze(L+'20261215_213312_s04_surf')['rows'] if r['x']!=654]); print(m['T'],m['info'],m['warnings']); hm.plot(m,L+'20261215_plan_sweep1/map.png')
