import pandas as pd,numpy as np,os,sys
W=sys.argv[1]
def rd(k):
    p=f'{W}/{k}_s05_roll/samples.csv'; return pd.read_csv(p if os.path.exists(p) else p+'.gz')
for k,c in [('20261216_081442',2.0),('20261216_082342',3.0),('20261216_070649',1.5),('20261216_070903',2.0)]:
    g=rd(k)
    for p in sorted(g['pass'].unique()):
        r=g[(g.phase=='roll')&(g['pass']==p)]; t=np.arange(r.t.min()+.5,r.t.max()-.5,.1)
        f=lambda c_:np.array([np.interp(t+d,r.t,r[c_]) for d in np.linspace(-.25,.25,21)]).mean(0)
        z,x,F=f('tcp_z'),f('tcp_x'),f('ext_fz'); vz=np.gradient(z,.1); vx=-np.gradient(x,.1); a=np.degrees(np.arctan2(vz,vx)); ok=vx>3
        s,b=np.polyfit(vz[ok],F[ok],1); print(k,p,'힘 = %.2f + %.2f x 위로 속도(mm/s), r %.2f'%(b,s,np.corrcoef(vz[ok],F[ok])[0,1]),'오르막 최대 %.1f° p95 %.1f° (그때 힘 %.1f N)'%(a[ok].max(),np.quantile(a[ok],.95),F[ok][a[ok].argmax()]))
