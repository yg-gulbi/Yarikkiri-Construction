import json,glob,re,csv,statistics as st
from collections import defaultdict
h=defaultdict(lambda:[0,0,0,0.0,[]])
for p in sorted(glob.glob('2026121[34]_*_s04_surf')):
    r=json.load(open(p+'/run.json')); host='server' if '/ms-01/' in r['command'] else 'laptop'
    try: P=json.load(open(p+'/summary.json'))['points']
    except Exception: continue
    has=[q for q in P if 'gaps' in q]
    ts=[]
    try: ts=[float(q['t']) for q in csv.DictReader(open(p+'/samples.csv')) if q.get('phase')=='down']
    except Exception: pass
    g=[b-a for a,b in zip(ts,ts[1:]) if 0.1<b-a<10]
    n=sum(q['gaps'] or 0 for q in has); mx=max([q['gap_max_s'] or 0 for q in has] or [0])
    print(p,host,'pts',len(P),'gapstops',n,'max',round(mx,2),'| csv down gaps>0.1:',len(g),'max',round(max(g or [0]),2), '| x654:',[ (round(q['z_contact'],2) if q['z_contact'] else None) for q in P if q['x']==654],'x361:',[ (round(q['z_contact'],2) if q['z_contact'] else None) for q in P if q['x']==361], r['result'][:40])
    if has: a=h[host];a[0]+=1;a[1]+=len(has);a[2]+=n;a[3]=max(a[3],mx)
print({k:v[:4] for k,v in h.items()})
