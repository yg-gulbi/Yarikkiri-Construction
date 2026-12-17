import json,sys,time,statistics as stat
from pathlib import Path
from paving_flatten import plan_sweep as p
from paving_flatten.params import PARAMS as c
from paving_flatten.surface_report import analyze
from paving_flatten.flatten_steps import make_plan
sample='../20261214_210255_s04_surf'
a=analyze(sample)
g0=p.grid([x["x"] for x in a['rows']],[x["z"] for x in a['rows']])
tw=sum(g0)/len(g0)
print('Input',sample,len(a['rows']),'T',a['T'],'Tw',tw,'params',c["flat_robust_seed"],c["flat_robust_iters"],c['flat_drag_mm'],'scenarios',p.ROBUST_ENS,'src',p.__file__,flush=True)
def cutplan(sw):
    return [[x['x0'],x['x1'],x['z']] for x in sw]
def stats(g):
    return stat.pstdev(g[10:296])
trace=[]
score=p.robust_score
def watch(g0,sw,t,c):
    j=score(g0,sw,t,c)
    f=sys._getframe(1).f_locals
    i=f.get('_', -1) if 'op' in f else -1
    best=f.get('cj',None)
    trace.append(dict(i=i+1,op=f.get('op'),J=j,prior=best,plan=cutplan(sw),accept=j<best if best is not None else None))
    return j
p.robust_score=watch
t0=time.monotonic()
plan=make_plan(sample,c)
p.robust_score=score
print('Search seconds',time.monotonic()-t0,'Score calls',len(trace))
rb=plan['info']['robust']
print(rb,cutplan(plan['sweeps']),plan['predict']['ens'])
print('First 6 calls',[(x['i'],x['op'],round(x['J'],5),x['accept']) for x in trace[:6]])
print('Initial',trace[list(rb['seed_J']).index(rb['start'])]['plan'])
sw=plan['sweeps']
time_est=sum(abs(s['x1']-s['x0']) for s in sw)/10+20*len(sw)
assert len(a['rows'])==30 and len(g0)==305 and sum(q['accept'] is True for q in trace)==rb['accepted']
assert min(q['J'] for q in trace)==score(g0,sw,tw,c)
def series(g): return [round(v,4) for v in g]
runs=[]
for d,e in p.ROBUST_ENS:
    g=g0[:]
    arr=[series(g)]
    dev=[stats(g)]
    loss=0
    for s in sw:
        cut=s['z']-d
        loss+=p.simulate(g,[dict(s,cut=cut,cap=p.load_cap(cut,c))],tw,fill_eff=e)
        arr.append(series(g))
        dev.append(stats(g))
    runs.append(dict(d=d,e=e,lost=loss,sd=dev,g=arr))
avg=stat.mean(r['sd'][-1] for r in runs)
loss=stat.mean(r['lost'] for r in runs)
j=avg+0.005*loss+0.0005*time_est
assert abs(j-score(g0,sw,tw,c))<1e-10
print('Grid sd before/after avg, lost, estimated s, J',stats(g0),avg,loss,time_est,j)
print('scenarios (delta,eta,sd,lost)',[(r['d'],r['e'],round(r['sd'][-1],4),round(r['lost'],3)) for r in runs])
Path(sys.argv[1]+'.json').write_text(json.dumps(dict(rows=a['rows'],T=a['T'],Tw=tw,sd0=stats(g0),sdf=avg,lost=loss,time=time_est,J=j,model=rb,plan=cutplan(sw),runs=runs,trace=trace),ensure_ascii=False))
