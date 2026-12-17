"""닿음 판정 새 방식 재생. 0점 = 내려가는 중 0.5 s 평균이 앞 0.5 s 와 tol 안으로 같아질 때(최소 1 s, 최대 3 s)의 평균. 그 뒤 stop 이상이 n 샘플.
그리고 힘제어 켠 뒤 z 가 0.5 s 사이 ztol 안으로 멈추는 때."""
import glob,os,datetime,numpy as np,pandas as pd
print('start',datetime.datetime.now().isoformat())
for d in sorted(glob.glob('20261215_*_s05_roll')):
    f=d+'/samples.csv'; f=f if os.path.exists(f) else f+'.gz'
    if not os.path.exists(f): continue
    D=pd.read_csv(f,usecols=['t','pass','phase','tcp_x','tcp_z','dfz'])
    for k in sorted(D['pass'].unique()):
        P=D[D['pass']==k]; w=P[P.phase=='down']
        if len(w)<100: continue
        T=(w.t-w.t.iloc[0]).to_numpy(); F=w.dfz.to_numpy(); Z=w.tcp_z.to_numpy(); cs=np.r_[0,np.cumsum(F)]
        m=lambda a,b:(cs[np.searchsorted(T,b)]-cs[np.searchsorted(T,a)])/max(np.searchsorted(T,b)-np.searchsorted(T,a),1)
        res=[]
        for tol in(.05,.1):
            t0=None
            for t in np.arange(1.0,min(3.0,T[-1])+.01,.05):
                if t>=T[-1]: break
                if abs(m(t-.5,t)-m(t-1,t-.5))<tol: t0=t;break
            if t0 is None: t0=3.0 if T[-1]>3 else None
            if t0 is None: res.append((tol,'0점 전 끝'));continue
            zero=m(t0-.5,t0); s=(F-zero>=1.0)&(T>t0); c=0;h=None
            for i,o in enumerate(s):
                c=c+1 if o else 0
                if c>=30:h=round(Z[i-29],2);break
            air=F[(T>t0)&(Z>Z[-1]+.6)]-zero
            res.append((tol,round(t0,2),round(zero,2),'닿음',h,'공중최대',round(air.max(),2) if len(air) else None))
        r=P[P.phase.isin(['hold','roll'])]; tt=(r.t-r.t.iloc[0]).to_numpy() if len(r) else np.array([]); sett=None
        if len(r) and r.phase.iloc[0]=='hold':
            z=r.tcp_z.to_numpy(); sett=[]
            for zt in(.03,.05,.1):
                v=None
                for t in np.arange(1,tt[-1],.05):
                    a=z[(tt>=t-.5)&(tt<t)].mean();b=z[(tt>=t-1)&(tt<t-.5)].mean()
                    if abs(a-b)<zt: v=(round(t,2),round(a-z[-2000:].mean(),2));break
                sett.append((zt,v))
        print(d[9:15],k,'Hz',round(len(T)/T[-1]),'원래 닿음',round(Z[-1],2),res,'정지',sett)
print('end',datetime.datetime.now().isoformat())
