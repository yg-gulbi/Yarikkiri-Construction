import json,sys,os
import numpy as np,pandas as pd
sys.path.insert(0,sys.argv[2]); from paving_flatten.roller_plan import roller_surface
W=sys.argv[1]
def J(k): return json.load(open(f'{W}/{k}/summary.json'))
def pts(k): return {p['x']:p['z_contact'] for p in J(k)['points']}
b,a=pts('20261216_085308_s04_surf'),pts('20261216_085915_s04_surf')
for x in b: print('스크래퍼 x',x,b[x],a.get(x))
for w in J('20261216_084836_s05_roll')['rows']:
    c=[(p['x'],p['z']) for p in w['profile']]; q=[z-1 for x,z in roller_surface(c) if abs(x-560)<=2]
    print('롤러 y',w['y'],w['stop'],'x560 %.2f'%max(q),w.get('force_cmd')); 
    print('   차이 %.2f'%(max(q)-b[560.0]))
def rd(k):
    p=f'{W}/{k}/samples.csv'; return pd.read_csv(p if os.path.exists(p) else p+'.gz')
for k in sorted(os.listdir(W)):
    if k.endswith('s05_roll') and '20261216_083'<=k<'20261216_09':
        g=rd(k); Z={}
        for (l,p),r in g[g.phase=='roll'].groupby(['lane','pass']):
            z=r.groupby(r.tcp_x.round())['tcp_z'].mean(); Z[l,p]=z; dt=r.t.diff()
            mv=r.tcp_x.rolling(200).apply(lambda v:v[0]-v[-1],raw=True)
            print(k,l,p,'힘 %.2f 최대 %.2f z %.1f→%.1f 끝x %.0f 끊김 %d회 %.1fs 줄 %.1fs'%(r.ext_fz.mean(),r.ext_fz.max(),r.tcp_z.iloc[0],r.tcp_z.iloc[-1],r.tcp_x.iloc[-1],(dt>.05).sum(),dt[dt>.05].sum(),r.t.iloc[-1]-r.t.iloc[0]))
            i=np.where(dt.values>.05)[0]; t,x,zz=r.t.values,r.tcp_x.values,r.tcp_z.values
            print('   멈춤: x이동',[round(x[j-1]-x[j],2) for j in i],'끊김 중 dz',[round(zz[j]-zz[j-1],2) for j in i],'전후 2s dz',[round(np.interp(t[j]+1,t,zz)-np.interp(t[j-1]-1,t,zz),2) for j in i])
        if (1,2) in Z:
            d=(Z[1,2]-Z[1,1]).dropna(); print('   2회−1회 중앙 %.2f 평균 %.2f |중앙| %.2f 최대 %.2f'%(d.median(),d.mean(),d.abs().median(),d.abs().max()),d.groupby((d.index//20)*20).mean().round(2).to_dict())
