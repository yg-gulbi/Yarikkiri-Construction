"""저장소의 surface_probe.rising 으로 지난 힘 기록 재생 (로봇 없음)"""
import csv,gzip,glob,itertools,statistics as st,datetime,sys
from paving_flatten.surface_probe import rising
print('start',datetime.datetime.now(),'rise 0.4')
def run(z,f,new):
    z0=z[0]; air=[b for a,b in zip(z,f) if z0-2.5<a<=z0-.5]
    if len(air)<3: return None
    ref=st.mean(air); n=0
    for i,a in enumerate(z):
        if a>z0-2.5: continue
        ok=f[i]-ref>=1
        if ok and new: ok=rising(z[:i+1],f[:i+1],ref,1.,.4)
        n=n+1 if ok else 0
        if n>=3: return a
n=late=0
for d in sorted(glob.glob(sys.argv[1]+'/2026121[456]_*_s04_surf')):
    g=glob.glob(d+'/samples.csv*')
    if not g: continue
    o=gzip.open(g[0],'rt') if g[0].endswith('gz') else open(g[0])
    for (k,ph),q in itertools.groupby(csv.DictReader(o),key=lambda r:(r['point'],r['phase'])):
        if ph!='down': continue
        q=list(q); z=[float(r['tcp_z']) for r in q]; f=[float(r['ext_fz']) for r in q]; a=run(z,f,0); b=run(z,f,1)
        if '184257' in d: print(k,q[0]['x_cmd'],'이전',a,'지금',b)
        elif a is not None: n+=1; late+= b is None or a-b>.3
print('닿은 점',n,'늦어짐',late,'end',datetime.datetime.now())
