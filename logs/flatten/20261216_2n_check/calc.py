import json,sys,os,numpy as np,pandas as pd
W=sys.argv[1]; sys.path.insert(0,sys.argv[2])
from paving_flatten.roller_plan import roller_surface
from paving_flatten import plan_roller as Q
from paving_flatten.params import PARAMS, ROLL_FAKE_FZ
T=np.array(ROLL_FAKE_FZ)[::-1]
def rd(k):
    p=f'{W}/{k}/samples.csv'; return pd.read_csv(p if os.path.exists(p) else p+'.gz')
for k in ['20261216_083601','20261216_083813','20261216_084143','20261216_084836','20261216_091240','20261216_091640','20261216_092425','20261216_093242']:
    k+='_s05_roll'; g=rd(k); c=json.load(open(f'{W}/{k}/run.json'))['config']; Z={}
    for (l,q),r in g[g.phase=='roll'].groupby(['lane','pass']):
        s=g[(g.lane==l)&(g['pass']==q)]; d=s[s.phase=='down']; st=s[s.phase=='settle']
        z=r.groupby(r.tcp_x.round())['tcp_z'].mean(); Z[l,q]=z
        t=np.arange(r.t.min()+.5,r.t.max()-.5,.1); f=lambda n:np.mean([np.interp(t+e,r.t,r[n]) for e in np.linspace(-.5,.5,21)],0)
        zz,x,F=f('tcp_z'),f('tcp_x'),f('ext_fz'); vz,vx=np.gradient(zz,.1),-np.gradient(x,.1); ok=vx>.6*c['vel']; a=np.degrees(np.arctan2(vz,vx))
        ex=F-np.interp(x,T[:,0],T[:,1]); up=ok&(a>7); fl=ok&(abs(a)<3)
        print(k[9:15],'press',c.get('press_n'),'v',c['vel'],l,q,'닿음 %.2f→안정 %.2f (%.2f)'%(d.tcp_z.min(),st.tcp_z.iloc[-1],st.tcp_z.iloc[-1]-d.tcp_z.min()),'끝x %.0f'%r.tcp_x.iloc[-1],'누름 평지 %.1f 오르막>7° %.1f 최대각 %.0f°'%(ex[fl].mean(),ex[up].mean() if up.any() else np.nan,a[ok].max()))
    if (1,2) in Z:
        e=(Z[1,2]-Z[1,1]).dropna(); print('    2회−1회: 중앙 %.2f 최대 %.2f, x %.0f~%.0f'%(e.median(),e.abs().max(),e.index.min(),e.index.max()),e.groupby((e.index//20)*20).mean().round(1).to_dict())
g=rd('20261216_092425_s05_roll'); print(g.groupby(['pass','phase'],sort=False).agg(t0=('t','min'),t1=('t','max'),x=('tcp_x','last'),z=('tcp_z','last')).round(1))
def pts(k): return {p['x']:p['z_contact'] for p in json.load(open(f'{W}/{k}/summary.json')).get('points',[])}
b,a=pts('20261216_093900_s04_surf'),pts('20261216_094454_s04_surf'); print('끝점',b,a)
L={}
for w in json.load(open(f'{W}/20261216_093242_s05_roll/summary.json'))['rows']:
    L[w['y']]=max(z-1.28 for x,z in roller_surface([(p['x'],p['z']) for p in w['profile']]) if abs(x-560)<=2)
print('겹침 560',L,'차이 %.2f'%(max(L.values())-b[560.0]),'(1.28 뺀 뒤)')
f=json.load(open(f'{W}/20261216_093838_scr_flatten/run.json'))['flatten']; print(f['plan']['predict'],f['plan']['sweeps'],f['plan']['warnings'],f['plan']['y_sweeps'])
print(open(f'{W}/20261216_092425_s05_roll/events.log').read()[-900:])
