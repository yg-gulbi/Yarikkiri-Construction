"""관절3 계단 뒤 A 힘(Fx,Fz)이 x 에 따라 줄어드는지. 공중(z 변화<0.3, z>=17.5) 당기기 + 롤러 굴리기.
x 는 로봇 쪽(감소 방향). 기울기 = 로봇 쪽으로 10 mm 갈 때 변화 N."""
import glob,os,numpy as np,pandas as pd,datetime
print('start',datetime.datetime.now().isoformat())
rows=[];prof={}
def fit(x,v,name):
    d=x.max()-x; c=np.polyfit(d,v,1); r=v-np.polyval(c,d); ss=((v-v.mean())**2).sum()
    bins=pd.Series(np.asarray(v)).groupby(np.asarray(x)//10*10).mean().iloc[::-1]
    half=d.max()/2; s1=np.polyfit(d[d<half],v[d<half],1)[0]; s2=np.polyfit(d[d>=half],v[d>=half],1)[0]
    return {name+'/10mm':c[0]*10,name+'_전반':s1*10,name+'_후반':s2*10,name+'_r2_10mm평균':np.corrcoef(bins.index,bins)[0,1]**2 if len(bins)>2 else np.nan}
def one(tag,kind,r):
    r=r[r.ext_fx.notna()].reset_index(drop=True)
    if len(r)<50 or 'q3' not in r: return
    pre=r[(r.q3<56)]; hi=r.q3.max()
    m=r.ext_fx.rolling(max(3,len(r)//400),center=True).median()
    w=r[(r.q3>55.5)&(r.q3<58.5)]
    if len(w)<3 or hi<62 or len(pre)<3: return
    # 계단: 좁은 구간에서 최대 상승
    n=max(3,len(w)//12); fx=w.ext_fx.to_numpy(); j=[np.median(fx[i:i+n])-np.median(fx[i-n:i]) for i in range(n,len(fx)-n)]
    if not j: return
    i=int(np.argmax(j))+n; q=w.q3.iloc[i]; xs=w.tcp_x.iloc[i]; jf=max(j); fz=w.ext_fz.to_numpy(); jz=np.median(fz[i:i+n])-np.median(fz[i-n:i])
    if jf<2: return
    a=r[(r.tcp_x<xs-8)&(r.tcp_x>r.tcp_x.min()+3)]
    if a.tcp_x.max()-a.tcp_x.min()<25 or len(a)<20: return
    o=dict(tag=tag,kind=kind,n=len(a),z=a.tcp_z.mean(),q3=q,x_step=xs,x_end=a.tcp_x.min(),jump_fx=jf,jump_fz=jz)
    for c,nm in(('ext_fx','Fx'),('ext_fz','Fz'),('jw_fx','BFx'),('jw_fz','BFz')):
        if c in a: 
            b=a.dropna(subset=[c]); o.update({k:v for k,v in fit(b.tcp_x.reset_index(drop=True),b[c].reset_index(drop=True),nm).items() if nm in('Fx','Fz') or '/10' in k})
    rows.append(o); prof[tag]=a.groupby(a.tcp_x//10*10)[['ext_fx','ext_fz']].mean()
for f in sorted(glob.glob('*_s04_drag/samples.csv*')):
    try:D=pd.read_csv(f)
    except Exception:continue
    if 'q3' not in D: continue
    for s,P in D.groupby('stroke'):
        for ph in ('pull','drag','sweep'):
            r=P[P.phase.astype(str).str.contains(ph)]
            if len(r)>50: break
        else: continue
        rng=r.tcp_z.quantile(.98)-r.tcp_z.quantile(.02); z=r.tcp_z.median()
        if rng<.5 and z>=17.5: one(f[:15]+f'#{s}','공중',r)
for f in ['20261215_182125_s05_roll/samples.csv.gz','20261215_183109_s05_roll/samples.csv']:
    D=pd.read_csv(f)
    for k,P in D.groupby('pass'): one(f[:15]+f'#{k}','판' if '182125' in f else ('모래' if k==1 else '공중(하강)'),P[P.phase=='roll'])
R=pd.DataFrame(rows); pd.set_option('display.width',260,'display.max_columns',40); print(R.round(2).to_string())
R.to_csv('20261215_step_decay/decay.csv',index=False)
print(R.groupby('kind')[[c for c in R if '/10' in c or 'jump' in c]].agg(['mean','std']).round(3).T.to_string())
for t,p in prof.items(): print(t,'Fx',p.ext_fx.iloc[::-1].round(2).to_dict()); print('   Fz',p.ext_fz.iloc[::-1].round(2).to_dict())
D=pd.read_csv(sorted(glob.glob('20261214*_s04_drag/samples.csv*'))[0]); print(D.phase.value_counts().to_dict())
print('end',datetime.datetime.now().isoformat())
