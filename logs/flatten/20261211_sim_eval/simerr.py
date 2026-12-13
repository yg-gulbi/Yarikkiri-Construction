import sys, copy, statistics
sys.path.insert(0, '.')
from paving_flatten import core, runner, sim
class L:
    def event(s,l,m): pass
    def add(s,r): pass
cfg = core.load_config('config/flatten.yaml')
for plen in (20.0, 40.0, 60.0):
  errs=[]; bias=[]
  for seed in range(10):
    c = copy.deepcopy(cfg); c['z']['probe_len']=plen
    r = sim.SimRobot(c, seed=seed)
    run = runner.Runner(r, c, L())
    run.floor_touch(*runner.touch_point(c), r.floor+40, r.floor-10)
    t0=r.truth()
    m=run.scan()
    for (row,side,h),t in zip(core.cells(m), t0):
        errs.append(abs(h-t['h'])); bias.append(h-t['h'])
    rowerr=[abs(rr['h']-(t0[2*i]['h']+t0[2*i+1]['h'])/2) for i,rr in enumerate(m['rows'])]
    errs_row = rowerr
  print('probe',plen,'cell |err| mean',round(statistics.mean(errs),2),'max',round(max(errs),2),'bias',round(statistics.mean(bias),2))
