import sys,datetime; code,M=sys.argv[1:3]; sys.path.insert(0,code)
from paving_flatten.params import PARAMS as P
from paving_flatten import flatten_steps as fs
from paving_flatten.surface_report import analyze
from paving_flatten.sweep_model import grid,simulate
P=dict(P); r=analyze(M)['rows']; xs=[q['x'] for q in r]; zs=[q['z'] for q in r]; pl=fs.make_plan(M,P); sw=pl['sweeps']
print(M[-18:-9],'새' if code.endswith('paving_flatten') else '옛','n',len(sw),'Tw %.2f'%pl['T_plan'],'날 z',min(s['z'] for s in sw),'~',max(s['z'] for s in sw),'계획 하한',P['floor_z']+P['floor_margin'])
for d in (0.,1.,1.5):
    g=grid(xs,zs); pl_=[];bite=[];top=[]
    for s in sw:
        z=s['z']; i0=int(round(s['x0']))-355; i1=int(round(s['x1']))-355
        loc=max(g[max(0,i0-3):i0+4]); pl_.append(loc-z); top.append(loc)
        a,b=sorted((i0,i1)); bite.append(max(g[a:b+1])-z)
        simulate(g,[dict(x0=s['x0'],x1=s['x1'],cut=z-d,cap=None)],pl['T_plan'])
    print(f'  δ{d}: 꽂는 깊이 최대 {max(pl_):.1f} 평균 {sum(max(0,v) for v in pl_)/len(pl_):.1f}, 깎는 깊이 최대 {max(bite):.1f}, 실제 파는 높이 최저 {min(s["z"] for s in sw)-d:.1f} (스터드 6.2), 출발점 모래>21.2 인 쓸기 {sum(t>21.2 for t in top)}, 끝 모래 최고 {max(g):.1f}, 벽옆 far {g[-3]:.1f} near {g[3]:.1f}')
