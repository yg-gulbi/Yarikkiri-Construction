from paving_flatten import plan_sweep as ps, flatten_steps as fs
from paving_flatten.params import PARAMS as cfg
from paving_flatten.sweep_model import grid, simulate, load_cap, WALL_X
import json, os, statistics as st, math
D=os.environ['D']
path='logs/flatten/20261213_155043_s04_surf'
rows=fs.analyze(path)['rows']
xs,zs=zip(*[(int(r['x']),r['z']) for r in rows])
g=grid(xs,zs)
T=sum(g)/len(g)
lo,hi=ps.ROBUST_EVAL
def score(y): return st.pstdev(y[lo-WALL_X[0]:hi-WALL_X[0]+1])
print('Input',path,len(xs),'T',T,'wall grid',WALL_X,'eval',ps.ROBUST_EVAL,'ensemble',ps.ROBUST_ENS,flush=True)
print({k:cfg[k] for k in ['flat_robust_iters','flat_robust_seed','flat_planner','flat_drag_mm','flat_wall_top_z','flat_wall_margin','flat_repose_tan','flat_max_load','flat_far_x','flat_end_x']},flush=True)
assert len(xs)==27 and len(g)==305 and lo==365 and hi==650
metrics={'start':score(g),'T':T, 'cap12':load_cap(12,cfg)}
cases={}
def test(name,sw):
    results=[]
    for d,eta in ps.ROBUST_ENS:
        y=g[:]
        sweeps=[dict(x0=s['x0'],x1=s['x1'],cut=s['z']-d,cap=load_cap(s['z']-d,cfg)) for s in sw]
        lost=simulate(y,sweeps,T,fill_eff=eta)
        assert abs(sum(g)-sum(y)-lost)<0.011*len(sw)
        results.append(dict(delta=d,eta=eta,sd=score(y),lost=lost,y=y))
    sd=st.mean(r['sd'] for r in results)
    loss=st.mean(r['lost'] for r in results)
    J=ps.robust_score(g,sw,T,cfg)
    t=sum(abs(s['x1']-s['x0'])/10+20 for s in sw)
    assert math.isclose(J,sd+.005*loss+.0005*t,abs_tol=1e-9)
    metrics[name]=dict(sd=sd,loss=loss,J=J,t=t,minsd=min(r['sd'] for r in results),maxsd=max(r['sd'] for r in results))
    cases[name]=dict(results=results,sw=[[s['x0'],s['x1'],s['z']] for s in sw])
for passes in [4,8]:
    for dz in [2,3]:
        z=round(T+dz,3)
        test('fixed%d_%d'%(passes,dz),[dict(x0=x0,x1=x1,z=z) for x0,x1 in [(658,360),(360,658)]*(passes//2)])
plan,meta=ps.plan_robust(xs,zs,cfg)
test('robust',plan)
print('Actual plan',cases['robust']['sw'],meta['robust'])
assert len(plan)==8 and round(metrics['robust']['sd'],3)==0.410 and round(metrics['robust']['loss'],2)==25.35
for k in list(cases)[:-1]:
    metrics[k]['sd_better_robust']=sum(a['sd']<b['sd'] for a,b in zip(cases['robust']['results'],cases[k]['results']))
    metrics[k]['loss_better_robust']=sum(a['lost']<b['lost'] for a,b in zip(cases['robust']['results'],cases[k]['results']))
print(json.dumps(metrics,ensure_ascii=False))
json.dump(dict(xs=xs,zs=zs,g=g,metrics=metrics,cases=cases),open(D+'/compare.json','w'))
print('OK. 27 locations. Repeated scoring, mass balance and agreement with documented robust result checked. No robot action.')

