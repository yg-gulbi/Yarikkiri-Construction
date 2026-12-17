import sys,datetime; code,M=sys.argv[1:3]; sys.path.insert(0,code)
from paving_flatten.params import PARAMS as P
from paving_flatten import flatten_steps as fs
from paving_flatten.surface_report import analyze
from paving_flatten.sweep_model import grid,simulate
P=dict(P); r=analyze(M)['rows']; xs=[q['x'] for q in r]; zs=[q['z'] for q in r]; pl=fs.make_plan(M,P); sw=pl['sweeps']
g0=grid(xs,zs); print(M[-18:-9],'새' if code.endswith('paving_flatten') else '옛','처음 최고',round(max(g0),1),'벽 위 양 mm2',round(sum(max(0,v-21.2) for v in g0)))
for d in (0.5,1.,1.5):
    g=list(g0); H=[]; V=[]; ln=[]
    for k,s in enumerate(sw,1):
        simulate(g,[dict(x0=s['x0'],x1=s['x1'],cut=s['z']-d,cap=None)],pl['T_plan'])
        H.append(max(g)); V.append(sum(max(0,v-21.2) for v in g)); ln.append((k,int(s['x0']),int(s['x1']),round(s['z'],1),round(max(g),1),355+g.index(max(g)),round(V[-1])))
    print(f'  δ{d}: 중간 최고 {max(H):.1f}, 벽 위 양 최대 {max(V):.0f} mm2', ln if d==1. else '')
