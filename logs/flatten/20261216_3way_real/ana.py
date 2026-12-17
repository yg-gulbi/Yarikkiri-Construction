import csv,gzip,json,itertools,statistics as st,datetime,sys
print('start',datetime.datetime.now())
W=(355,659)
runs={'rl':('190305','190333','191109','191730'),'anneal':('192532','192553','193306','193828'),'local':('194614','194637','195320','195914')}
D=lambda t,s:f'20261216_{t}_{s}'
def rd(d): return list(csv.DictReader(gzip.open(d+'/samples.csv.gz','rt')))
for nm,(a,b,c,e) in runs.items():
    f=json.load(open(D(a,'scr_flatten')+'/run.json'))['flatten']
    print('#####',nm); sw=f['plan']['sweeps']
    print('계획', [(int(s['x0']),int(s['x1']),round(s['z'],1)) for s in sw])
    for t in (b,e):
        d=D(t,'s04_surf'); ev=open(d+'/events.log').read().split('\n'); print(d,'다시 잼:',[l[41:120] for l in ev if '다시 잼' in l], '시간',ev[0][11:19],ev[-2][11:19])
        R=rd(d); G=itertools.groupby(R,key=lambda r:(int(r['point']),r['phase']))
        for (k,ph),q in G:
            q=list(q)
            if ph!='down' or k not in (1,2,30): continue
            z=[float(r['tcp_z']) for r in q]; F=[float(r['ext_fz']) for r in q]; air=[v for zz,v in zip(z,F) if z[0]-2.5<zz<=z[0]-.5]
            if not air: continue
            ref=st.mean(air); zm=min(z)
            print('  점',k,q[0]['x_cmd'],'z %.1f→%.2f 공중σ %.2f'%(z[0],zm,st.pstdev(air)),' '.join('+%.1f:%.2f'%(o,st.mean(v)-ref) for o in (5,4,3,2,1.5,1,.7,.5,.3,.2,.1,0) if (v:=[ff for zz,ff in zip(z,F) if zm+o<=zz<zm+o+.1])))
    R=rd(D(c,'s04_drag')); print('쓸기 끝 힘:')
    for k,q in itertools.groupby(R,key=lambda r:r['stroke']):
        s=[r for r in q if r['phase']=='drag']
        if not s: continue
        X=[float(r['tcp_x']) for r in s]
        if min(X)<369 or max(X)>645:
            print('   쓸기',k,'x %.1f→%.1f 날 z %.2f R 최대 %.1f, 마지막 5 mm R 최대 %.1f'%(X[0],X[-1],st.median(float(r['tcp_z']) for r in s),max(float(r['R']) for r in s if r['R']),max([float(r['R']) for r in s if r['R'] and abs(float(r['tcp_x'])-X[-1])<5] or [0])))
print('end',datetime.datetime.now())
