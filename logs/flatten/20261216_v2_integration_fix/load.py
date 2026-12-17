import sys,json
S=sys.argv[1]; sys.path.insert(0,'.')
from paving_flatten.params import PARAMS
from paving_flatten import plan_sweep as ps, flatten_steps as fs
from paving_flatten.surface_report import analyze
from paving_flatten.sweep_model import *
def peak(g,s,T,eta,d):
    # 쓸기 하나의 최대 실은 양: simulate 와 같은 순서로 실어 감
    cut=s['z']-d; i0=int(round(s['x0']))-WALL_X[0]; i1=int(round(s['x1']))-WALL_X[0]; st=1 if i1>=i0 else -1
    c=m=0
    for i in range(i0,i1+st,st):
        if not 0<=i<len(g): continue
        if g[i]>cut: c+=g[i]-cut
        elif g[i]<min(T,cut): c-=min(min(T,cut)-g[i],c)*eta
        m=max(m,c)
    return m
def show(name,xs,zs,sw,T,p,d=0.,eta=.5):
    g=grid(xs,zs); pk=[];lost=0
    for s in sw:
        pk.append(peak(g,s,T,eta,d)); lost+=simulate(g,[dict(s,cut=s['z']-d,cap=load_cap(s['z']-d,p))],T,fill_eff=eta)
    v=g[10:296]; m=sum(v)/len(v); sd=(sum((a-m)**2 for a in v)/len(v))**.5
    print(f"{name}: T {T:.2f} n {len(sw)} sd {sd:.2f} lost {lost:.0f} peak mm2 {[round(a) for a in pk]} = cm3 max {max(pk)*75/1000:.1f}; z-T {[round(s['z']-T,1) for s in sw]} cap {load_cap(T,p):.0f}")
p=dict(PARAMS)
j=json.load(open(S+'/run2048.json'))['flatten']['plan']
for d in ('20261214_205011_s04_surf','20261214_200037_s04_surf','20261214_203425_s04_surf'):
    a=analyze(S+'/'+d); xs=[r['x'] for r in a['rows']]; zs=[r['z'] for r in a['rows']]
    print('##',d)
    if '205011' in d: show('actual 12-14',xs,zs,j['sweeps'],j['T'],p)
    for ml in (0.,300.,200.,150.,100.):
        q=dict(p,flat_max_load=ml); sw,info=ps.build_sweeps(xs,zs,a['T'],q); show(f'new max_load {ml:g}',xs,zs,sw,info['T_plan'],q)
