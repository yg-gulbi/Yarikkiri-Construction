"""x~570 힘 계단과 통신 공백 대조 (오프라인, 로봇 호출 없음)."""
import glob,gzip,json,sys,datetime
import numpy as np, pandas as pd
sys.path.insert(0,'ws_cobot1/src/paving_flatten')
print('start',datetime.datetime.now().isoformat()); 
E=['ext_fx','ext_fy','ext_fz','ext_mx','ext_my','ext_mz']; P=['tcp_x','tcp_y','tcp_z','tcp_rx','tcp_ry','tcp_rz']
rows=[]; tot=dict(near_t=0,near_g=0,far_t=0,far_g=0); nfile=0; skipped=[]
for f in sorted(glob.glob('logs/flatten/*/samples.csv*')):
    run=f.split('/')[2]
    try: d=pd.read_csv(f)
    except Exception as e: skipped.append((run,str(e)[:50])); continue
    if 'ext_fx' not in d or 't' not in d or 'tcp_x' not in d: skipped.append((run,'열 다름')); continue
    if len(d)<30: skipped.append((run,'행 30 미만')); continue
    nfile+=1
    try: host='server' if '/home/ms-01' in json.load(open(f'logs/flatten/{run}/run.json')).get('command','') else 'laptop'
    except Exception: host='?'
    t=d.t.values; x=d.tcp_x.values; dt=np.diff(t,prepend=t[0])
    Fx=d.ext_fx.values
    # 데이터가 갱신된 행만 남김
    new=np.r_[True,(np.diff(d[E+P].values,axis=0)!=0).any(1)]
    i=np.where(new)[0]; 
    if len(i)<30: continue
    ti,xi,fi=t[i],x[i],Fx[i]
    # 경계: Mx,My 고정 상태(먼 쪽) <-> 변하는 상태. 연속 새 샘플 My 변화 + Fx 변화로 후보
    W=5
    for k in range(W,len(i)-W):
        if not(540<xi[k]<600): continue
        if abs(fi[k]-fi[k-1])<1.5: continue
        a=np.median(fi[k-W:k]); b=np.median(fi[k:k+W])
        if abs(b-a)<2: continue
        if ti[k+W-1]-ti[k-W]>3: pass
        if rows and rows[-1]['run']==run and abs(rows[-1]['t']-ti[k])<0.5:
            rows[-1]['n']+=1; continue
        g=dt[(t>ti[k]-.5)&(t<ti[k]+.5)]
        r=dict(run=run,host=host,phase=d.phase.values[i[k]],t=ti[k],n=1,x=xi[k],z=d.tcp_z.values[i[k]],dFx=b-a,dMy=d.ext_my.values[i[k]]-d.ext_my.values[i[k-1]],dFz=d.ext_fz.values[i[k]]-d.ext_fz.values[i[k-1]],dt_ms=1e3*(ti[k]-ti[k-1]),maxgap1s_ms=1e3*g.max(),dx=xi[k]-xi[k-1],tcp=0)
        if 'q3' in d:
            for j in range(1,7): r[f'q{j}']=d[f'q{j}'].values[i[k]]
        if 'jw_fx' in d: r['dB']=d.jw_fx.values[i[k]]-d.jw_fx.values[i[k-1]] if 'jw_fx' in d else np.nan
        if 'tq2' in d: r['dtq']=max(abs(d[f'tq{j}'].values[i[k]]-d[f'tq{j}'].values[i[k-1]]) for j in range(1,7))
        rows.append(r)
    ok=(dt>0)&(dt<5)
    mv=np.r_[False,np.abs(np.diff(x))>0]
    nr=ok&(x>545)&(x<595); fr=ok&~nr
    tot['near_t']+=dt[nr].sum();tot['near_g']+=(dt[nr]>.2).sum();tot['far_t']+=dt[fr].sum();tot['far_g']+=(dt[fr]>.2).sum()
r=pd.DataFrame(rows); r.to_csv(sys.argv[1]+'/jumps.csv',index=False)
pd.set_option('display.width',250,'display.max_rows',400,'display.max_columns',40)
print('파일',nfile,'제외',len(skipped),pd.Series([s[1] for s in skipped]).value_counts().to_dict()); print(tot)
print(r.groupby('host').agg(n=('x','size'),runs=('run','nunique'),x0=('x','min'),x1=('x','max'),dt50=('dt_ms','median'),dtmax=('dt_ms','max'),gapmax=('maxgap1s_ms','max'),gap200=('maxgap1s_ms',lambda s:(s>200).sum())))
print(r.groupby(['host','phase']).size())
print(r.round(2).drop(columns=['tcp']).to_string())
print('end',datetime.datetime.now().isoformat())
