import json,datetime as dt,sys,time,hashlib
from pathlib import Path
from paving_flatten import flatten_steps as fs,params,plan_sweep as ps
root=Path('/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/logs/flatten')
def load(dirname):
    return json.loads((root/dirname/'run.json').read_text())
ids=['20261214_204853_scr_flatten','20261214_205011_s04_surf','20261214_205925_s04_drag','20261214_210255_s04_surf']
runs=[load(name) for name in ids]
def seconds(a,b):
    return (dt.datetime.fromisoformat(b)-dt.datetime.fromisoformat(a)).total_seconds()
t=[seconds(r['start'],r['end']) for r in runs]
print('Offline only. No ROS node, real-time robot connection or new samples. archived run clocks',dict(zip(ids,t)),flush=True)
for i,r in enumerate(runs):
    assert r['result']=='ok' and r['run_id']==ids[i]
    if i>0: assert r['start']>runs[i-1]['start'] and r['end']<=runs[0]['end']
    if i>1: assert r['start']>=runs[i-1]['end']
for i,tag in [(1,'before'),(3,'after')]:
    pp=json.loads((root/ids[i]/'summary.json').read_text())['points']
    assert [p['z_contact'] for p in pp]==runs[0]['flatten'][tag]['z'] and len(pp)==30
    print(tag,'measured',len(pp),'sd',runs[0]['flatten'][tag]['sd'],'first and last',pp[0]['x'],pp[-1]['x'])
hist=runs[0]['flatten']['plan']['sweeps']
assert [s['x0'] for s in hist]==runs[2]['config']['starts_x']
print('historical strokes',len(hist),'surface %',100*(t[1]+t[3])/t[0],'other',t[0]-sum(t[1:]))
p=dict(params.PARAMS,action='flatten')
data=root/ids[1]
print('5991c98 input original points from',data,'sha256',hashlib.sha256((data/'summary.json').read_bytes()).hexdigest(),flush=True)
print({k:v for k,v in p.items() if k.startswith('flat_robust') or k in ('flat_far_x','flat_end_x','flat_wall_top_z','flat_planner','floor_z','start_x')},flush=True)
st=time.monotonic()
pl=fs.make_plan(data,p)
print('Offline make_plan seconds',time.monotonic()-st,'sweeps',len(pl['sweeps']),'predicted',pl['predict']['sd'],'x_pairs',[(q['x0'],q['x1']) for q in pl['sweeps']])
assert all(362<=s[k]<=652 for s in pl['sweeps'] for k in ('x0','x1'))
Path('replay.json').write_text(json.dumps(dict(ids=ids,t=t,hist=hist,plan=pl,pre=runs[0]['flatten']['before']['sd'],post=runs[0]['flatten']['after']['sd']),ensure_ascii=False,indent=2))
