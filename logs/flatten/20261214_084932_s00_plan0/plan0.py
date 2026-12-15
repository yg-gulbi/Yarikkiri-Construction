import sys, json
from paving_flatten.params import PARAMS
from paving_flatten import flatten_steps as fs
d = sys.argv[1]
p = dict(PARAMS)
before = fs.summarize_surface(d, p["floor_z"])
print(f"before n {before['n']} mean {before['mean']:.2f} sd {before['sd']:.2f} range {before['min']:.2f}~{before['max']:.2f}")
pl = fs.make_plan(d, p)
for l in fs.plan_lines(pl, before, p): print(l)
for l in fs.approval_lines(pl, d): print(l)
print("drag_args", pl["drag_args"])
