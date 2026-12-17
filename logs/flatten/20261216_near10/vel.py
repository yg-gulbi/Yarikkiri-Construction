import csv,gzip,glob,json,itertools,statistics as st,datetime
print('start',datetime.datetime.now())
from collections import defaultdict
V=defaultdict(list); P=defaultdict(list)
for d in sorted(glob.glob('logs/flatten/*_surf')):
    try: c=json.load(open(d+'/run.json'))['config']
    except Exception: continue
    v=c.get('vel'); V[v].append(d[-24:])
for v in V: print('vel',v,len(V[v]),V[v][:4])
for d in sorted(glob.glob('logs/flatten/2026121[46]_*_surf')):
    g=glob.glob(d+'/samples.csv*')
    if not g: continue
    o=gzip.open(g[0],'rt') if g[0].endswith('gz') else open(g[0])
    for (k,ph),q in itertools.groupby(csv.DictReader(o),key=lambda r:(r['point'],r['phase'])):
        if ph not in('down','near'): continue
        q=list(q)
        if len(q)<60: continue
        t=[float(r['t']) for r in q]; z=[float(r['tcp_z']) for r in q]; f=[float(r['ext_fz']) for r in q]
        if ph=='near':
            if z[0]-z[-1]<6: continue
            a=[(zz,ff) for zz,ff in zip(z,f) if z[-1]+1<zz<z[0]-1]
        else: a=[(zz,ff) for zz,ff in zip(z,f) if z[0]-2.5<zz<=z[0]-.5]
        if len(a)>10:
            m=[b for _,b in a]; P[ph].append((st.pstdev(m),max(m)-min(m)))
        if ph=='down' and len(q)>500:
            dt=[b-a for a,b in zip(t,t[1:])]; P['dt'].append((st.median(dt)*1000,sorted(dt)[int(.99*len(dt))]*1000,max(dt)*1000))
for k in P: print(k,len(P[k]),'중앙값',[round(st.median(x),3) for x in zip(*P[k])],'최대',[round(max(x),3) for x in zip(*P[k])])
for d in ('20261216_115334_s04_surf','20261214_205011_s04_surf'):
    s=json.load(open('logs/flatten/'+d+'/summary.json')); p=[q for q in s['points'] if q['stop_reason']=='stop_n' and q['z_contact']]
    w=[q['z_contact']-q['z_min'] for q in p]; print(d,'닿은 뒤 더 들어간 깊이 중앙값 %.2f 최대 %.2f'%(st.median(w),max(w)))
R=list(csv.DictReader(open('logs/flatten/20261216_184257_s04_surf/samples.csv'))); S=0
for k,q in itertools.groupby(R,key=lambda r:(r['point'],r['phase'])):
    q=list(q); P2=float(q[-1]['t'])-float(q[0]['t']); S+=P2 if k[1]=='down' else 0
print('184257 전체 %.0f s 중 천천히 하강 %.0f s'%(float(R[-1]['t'])-float(R[0]['t']),S))
print('end',datetime.datetime.now())
