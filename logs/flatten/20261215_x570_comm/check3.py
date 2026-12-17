"""계산 방식 전환(A: Mx·My 고정 → A=B)만 골라 통신 간격과 대조."""
import glob,json,sys,datetime,numpy as np,pandas as pd
print('start',datetime.datetime.now().isoformat())
pd.set_option('display.width',220); pd.set_option('display.max_rows',300)
out=[];st=[];gaps=[]
for f in sorted(glob.glob('logs/flatten/*/samples.csv*')):
    run=f.split('/')[2]; d=pd.read_csv(f)
    if len(d)<30 or 'q3' not in d or 'ext_mx' not in d or 'jw_fx' not in d: continue
    try: host='server' if '/home/ms-01' in json.load(open(f'logs/flatten/{run}/run.json')).get('command','') else 'laptop'
    except Exception: host='?'
    t=d.t.values; dt=np.diff(t,prepend=t[0])
    e=(d.ext_fx-d.jw_fx).abs().values           # A-B Fx 차이
    same=(d[['tcp_x','tcp_z','ext_fx','jw_fx']].diff().abs().sum(axis=1)==0).values
    i=np.where(~same)[0]
    if len(i)<30: continue
    dm=np.r_[9,np.hypot(np.diff(d.ext_mx.values[i]),np.diff(d.ext_my.values[i]))]
    froz=dm<.0016                                  # 모멘트 고정
    q=d.q3.values[i]; 
    st.append(pd.DataFrame(dict(run=run,host=host,q3=q,froz=froz,ab=e[i],x=d.tcp_x.values[i],ph=d.phase.values[i])))
    for k in range(8,len(i)-8):
        a,b=froz[k-7:k],froz[k+1:k+8]
        for dirn,p,n in (('고정→계산',a,b),('계산→고정',b,a)):
            if p.sum()>=6 and n.sum()<=2 and dm[k]>.1:
                w=(t>t[i[k]]-.5)&(t<t[i[k]]+.5)
                out.append(dict(run=run,host=host,ph=d.phase.values[i[k]],dir=dirn,x=d.tcp_x.values[i[k]],z=d.tcp_z.values[i[k]],q3=q[k],q6=d.q6.values[i[k]],dFx=d.ext_fx.values[i[k]]-d.ext_fx.values[i[k-1]],dFz=d.ext_fz.values[i[k]]-d.ext_fz.values[i[k-1]],dB=d.jw_fx.values[i[k]]-d.jw_fx.values[i[k-1]],dt_ms=1e3*(t[i[k]]-t[i[k-1]]),gap1s=1e3*dt[w].max()))
o=pd.DataFrame(out); o.to_csv(sys.argv[1]+'/switches.csv',index=False); print(o.round(2).to_string())
print(o.groupby('host').agg(n=('x','size'),runs=('run','nunique'),x0=('x','min'),x1=('x','max'),q0=('q3','min'),q1=('q3','max'),dFxmed=('dFx',lambda s:s.abs().median()),dBmed=('dB',lambda s:s.abs().median()),dBmax=('dB',lambda s:s.abs().max()),dtmed=('dt_ms','median'),dtmax=('dt_ms','max'),g100=('gap1s',lambda s:(s>100).sum()),g200=('gap1s',lambda s:(s>200).sum()),gmax=('gap1s','max')).T)
s=pd.concat(st); s['bin']=pd.cut(s.q3,[0,50,54,56,56.3,56.6,57.3,57.8,58.2,60,65,120])
print(s.groupby(['host','bin'],observed=True).agg(n=('ab','size'),frozen=('froz','mean'),AB_med=('ab','median'),AB_p95=('ab',lambda v:v.quantile(.95)),runs=('run','nunique')).round(3))
print('end',datetime.datetime.now().isoformat())
