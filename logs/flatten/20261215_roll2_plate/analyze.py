"""ROLL-2 판 위 굴리기: 처음 15 mm 제외, 힘·높이 흔들림, 왕복 반복 차. python3 analyze.py <s05_roll 폴더>"""
import sys, gzip, os, datetime, numpy as np, pandas as pd
d=sys.argv[1]; f=d+'/samples.csv'; f=f if os.path.exists(f) else f+'.gz'
print('start',datetime.datetime.now().isoformat(),f)
D=pd.read_csv(f); print(D.groupby(['pass','phase']).size().to_string())
prof={}; fp={}
for k in sorted(D['pass'].unique()):
    P=D[D['pass']==k]; r=P[P.phase=='roll'].copy(); b=P[P.phase=='base']
    r['jb']=r.jw_fz-b.jw_fz.mean()
    r['bin']=(r.tcp_x//10*10).astype(int)
    g=r.groupby('bin').agg(n=('dfz','size'),A=('dfz','mean'),Asd=('dfz','std'),B=('jb','mean'),z=('tcp_z','mean'),zsd=('tcp_z','std'),q3=('q3','mean'),y=('tcp_y','mean'),rx=('tcp_rx','mean'),ry=('tcp_ry','mean'),fx=('ext_fx','mean'))
    print(f'-- pass {k}  dup={1-len(r.drop_duplicates(["ext_fz","tcp_z"]))/len(r):.2f} maxgap={r.t.diff().max():.3f}'); print(g.round(3).to_string())
    u=r[(r.tcp_x<=575)&(r.tcp_x>=431)]
    c=np.polyfit(u.tcp_x,u.tcp_z,1); res=u.tcp_z-np.polyval(c,u.tcp_x)
    c2=np.polyfit(u.tcp_x,u.tcp_z,2); res2=u.tcp_z-np.polyval(c2,u.tcp_x)
    print(f'x575~431: A mean {u.dfz.mean():.3f} sd {u.dfz.std():.3f} | B mean {u.jb.mean():.3f} sd {u.jb.std():.3f} | z sd {u.tcp_z.std():.3f} slope {c[0]*100:.3f} mm/100mm, detrend sd {res.std():.3f}, quad {res2.std():.3f}, range {res.min():.2f}~{res.max():.2f}')
    q=u.assign(b1=u.tcp_x.astype(int)).groupby('b1')
    prof[k]=q.tcp_z.median(); fp[k]=q.dfz.mean()
    R=prof[k]-np.polyval(c,prof[k].index+.5); print('1mm binned detrended sd',round(R.std(),3),' within-bin force sd',round(q.dfz.std().median(),3))
    rr=r.copy(); t=rr.t-rr.t.iloc[0]
    hz=1/np.median(np.diff(t[t.diff().fillna(1)>0])); s=res-res.mean(); tt=np.arange(0,u.t.iloc[-1]-u.t.iloc[0],.01)
    for nm,v in(('z',res),('A',u.dfz-u.dfz.mean())):
        y=np.interp(tt,u.t-u.t.iloc[0],v); S=abs(np.fft.rfft(y*np.hanning(len(y)))); F=np.fft.rfftfreq(len(y),.01); i=np.argsort(S)[::-1][:6]; print(nm,'주파수 Hz',[(round(F[j],2),round(S[j]*4/len(y),3)) for j in i])
if len(prof)==2:
    e=(prof[2]-prof[1]).dropna(); print(f'회2-회1 z: median {e.median():.3f}, |차| median {e.abs().median():.3f}, sd {e.std():.3f}, max {e.abs().max():.3f}; force corr {fp[1].corr(fp[2]):.2f} z corr {prof[1].corr(prof[2]):.2f}')
print('end',datetime.datetime.now().isoformat())
