import datetime,json,sys
from paving_flatten import flatten_steps as fs
from paving_flatten.params import PARAMS
print('start',datetime.datetime.now())
for how in ('anneal','rl'):
    p=dict(PARAMS,flat_robust_search=how); d=sys.argv[1]; pl=fs.make_plan(d,p); rb=pl['info']['robust']
    print(how,'→',rb['search'],rb['search_error'],'J',rb['J']); print([(s['x0'],s['x1']) for s in pl['sweeps']]); print(pl['drag_args'][:900])
print('end',datetime.datetime.now())
