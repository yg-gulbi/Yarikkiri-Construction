from pathlib import Path
from functools import lru_cache
import math,json
from paving_flatten import flatten_steps as fs,params,plan_sweep as ps
rec=json.loads(Path('replay.json').read_text())
pl=rec['plan']
p=dict(params.PARAMS, action='flatten')
data=fs.analyze(Path('/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten')/rec['ids'][1])
orig=fs.grid([r['x'] for r in data['rows']],[r['z'] for r in data['rows']])
sw=pl['sweeps']
n=len(sw)
ordered=tuple(range(n))
bounds=[[int(min(s['x0'],s['x1'])),int(max(s['x0'],s['x1']))] for s in sw]
def test(order,assumption,record=False):
    state=orig.copy()
    loss=0
    snapshots={}
    for i in order:
        s=sw[i].copy()
        before=state.copy()
        eff=1.
        if assumption:
            dz,eff,tan=assumption
            s['cut']=s['z']-dz
            s['cap']=fs.load_cap(s['cut'],dict(p,flat_repose_tan=tan))
        local=fs.simulate(state,[s],pl['T_plan'],fill_eff=eff)
        loss+=local
        if record:
            for j,(x,y) in enumerate(zip(before,state),start=fs.WALL_X[0]):
                if x!=y:
                    bounds[i][0]=min(bounds[i][0],j);bounds[i][1]=max(bounds[i][1],j)
        snapshots[i]=(local,[(x,y) for x,y in zip(before,state) if x!=y])
    return state,loss,snapshots
scenarios=[None]+ps.ROBUST_ENS
baseline=[test(ordered,case,True) for case in scenarios]
print('n, scenarios, map',n,len(scenarios),len(orig),'sweep footprints',bounds,flush=True)
def between(i,j):
    return abs(sw[i]['x1']-sw[j]['x0'])
def duration(d):
    return 2*math.sqrt(d/50.) if d<=50. else d/50.+1.
def cost(seq):
    ds=[between(i,j) for i,j in zip(seq,seq[1:])]
    return dict(order=[x+1 for x in seq],d=ds,mm=sum(ds),trapezoid_seconds=sum(map(duration,ds)),cruise_seconds=sum(ds)/50.)
def plan(margin):
    requires=[sum(1<<j for j in range(i) if not (bounds[j][1]+margin<left or right+margin<bounds[j][0])) for i,(left,right) in enumerate(bounds)]
    @lru_cache(None)
    def solve(mask,last):
        if mask==(1<<(n-1))-1:return (duration(between(last,n-1)), (n-1,)) if 8<=between(last,n-1)<=185 else (math.inf,())
        choices=[]
        for j in range(1,n-1):
            if mask&(1<<j) or requires[j]&~mask:continue
            if not 8<=between(last,j)<=185:continue
            value,tail=solve(mask|(1<<j),j)
            choices.append((duration(between(last,j))+value,(j,)+tail))
        return min(choices,default=(math.inf,()))
    seq=(0,)+solve(1,0)[1]
    assert sorted(seq)==list(ordered) and seq[0]==0 and seq[-1]==n-1
    grid_diff=loss_diff=0
    for case,(a,l,snap) in zip(scenarios,baseline):
        b,r,got=test(seq,case)
        grid_diff=max(grid_diff,max(abs(x-y) for x,y in zip(a,b)))
        loss_diff=max(loss_diff,abs(l-r))
        assert snap==got
    assert grid_diff<1e-8 and loss_diff<1e-8
    print('margin',margin,'DP',solve.cache_info(),'max grid diff',grid_diff,'max loss diff',loss_diff,'order',seq)
    return dict(**cost(seq),margin=margin,grid_diff=grid_diff,loss_diff=loss_diff)
print('Keep 8-185 mm gap envelope of original 19 gaps. First and last fixed, preserve overlapping order, 50 mm/s and 50 mm/s^2 ideal rest-to-rest, no change to Z or tare, no motion executed')
result=dict(before=cost(ordered),after=plan(10),sensitivity=[plan(0),plan(20)],bounds=bounds,count=len(scenarios),x_size=len(orig))
for k in ['before','after']:
    print(k,result[k])
Path('bounded.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
