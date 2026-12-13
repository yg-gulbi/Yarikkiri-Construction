import sys, time, copy, statistics, json
sys.path.insert(0, '.')
from paving_flatten import core, runner, sim
class L:
    def event(s,l,m): pass
    def add(s,r): pass
cfg = core.load_config('config/flatten.yaml')
push = sys.argv[2] == '1'
out=[]
for seed in range(int(sys.argv[1])):
    c = copy.deepcopy(cfg); c['plan']['allow_push']=push
    r = sim.SimRobot(c, seed=seed, amp_max=float(sys.argv[3]) if len(sys.argv)>3 else 6.0)
    run = runner.Runner(r, c, L())
    run.floor_touch(*runner.touch_point(c), r.floor+40, r.floor-10)
    t0=[t['h'] for t in r.truth()]; m0=statistics.mean(t0)
    try:
        res = run.auto(truth_fn=r.truth)
    except runner.SafetyStop as e:
        res = 'safety:'+str(e)
    t1=[t['h'] for t in r.truth()]; m1=statistics.mean(t1)
    est = [h for _,_,h in core.cells(run.history and run.map)]
    err = max(abs(e-t) for e,t in zip(est, t1)) if res in ('done','stuck','max_iter') else None
    out.append((seed,res,round(max(abs(h-m0) for h in t0),2),round(max(abs(h-m1) for h in t1),2), len(run.history), run.stroke_no))
    print(out[-1], 'last-map-err', err and round(err,2), flush=True)
