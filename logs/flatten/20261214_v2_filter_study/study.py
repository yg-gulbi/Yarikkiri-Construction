"""v2 surface_probe 하강 구간의 이상치·흐름 조사 (2026-12-14). 실행: python3 study.py > run.log"""
import csv, glob, json, statistics as st, time, os
t0=time.time(); print('start', time.strftime('%F %T'))
runs=sorted(glob.glob('../2026121[23]_*_s04_surf'))
rows_out=[]
for d in runs:
    try: rows=list(csv.DictReader(open(f'{d}/samples.csv')))
    except Exception as e: print(d,'skip',e); continue
    summ=json.load(open(f'{d}/summary.json')) if os.path.exists(f'{d}/summary.json') else {}
    pts={p['point']:p for p in summ.get('points',[])}
    by={}
    for r in rows: by.setdefault(int(r['point']),[]).append(r)
    for k,rs in by.items():
        base=[r for r in rs if r['phase']=='base']; dn=[r for r in rs if r['phase']=='down']
        if not base or len(dn)<20: continue
        ztop=float(base[0]['tcp_z']); z=[float(r['tcp_z']) for r in dn]; f=[float(r['ext_fz']) for r in dn]; t=[float(r['t']) for r in dn]
        air=[fi for zi,fi in zip(z,f) if ztop-2.5<zi<=ztop-0.5]
        if len(air)<5: continue
        ref=st.mean(air); sd=st.pstdev(air); med=st.median(air); mad=st.median(abs(a-med) for a in air)*1.4826
        zc=pts.get(k,{}).get('z_contact'); why=pts.get(k,{}).get('stop_reason','?')
        lim=(zc+1.0) if zc else min(z)
        pre=[(zi,fi-ref) for zi,fi in zip(z,f) if lim<zi<=ztop-2.5]
        # 1 N 넘는 덩어리(연속 길이)
        runs_p,runs_n,cur,sg=[],[],0,0
        for _,v in pre+[(0,0)]:
            s=1 if v>=1 else (-1 if v<=-1 else 0)
            if s==sg and s!=0: cur+=1
            else:
                if sg==1: runs_p.append(cur)
                if sg==-1: runs_n.append(cur)
                cur,sg=(1,s) if s else (0,0)
        dts=[b-a for a,b in zip(t,t[1:])]
        slope=None
        if len(pre)>10:
            zz=[p[0] for p in pre]; ff=[p[1] for p in pre]; mz=st.mean(zz); mf=st.mean(ff)
            den=sum((a-mz)**2 for a in zz); slope=-sum((a-mz)*(b-mf) for a,b in zip(zz,ff))/den if den else None
        o=dict(run=os.path.basename(d)[:15],pt=k,x=float(dn[0]['x_cmd']),why=why,n_air=len(air),air_sd=round(sd,3),air_mad=round(mad,3),
               air_out3=sum(abs(a-med)>3*max(mad,1e-3) for a in air),n_pre=len(pre),
               pre_max=round(max((v for _,v in pre),default=0),2),pre_min=round(min((v for _,v in pre),default=0),2),
               runs_pos=runs_p,runs_neg=runs_n,drift_N_per_mm=None if slope is None else round(slope,3),
               dt_med=round(st.median(dts),4),dz_per_sample=round(1.0*st.median(dts),4))
        rows_out.append(o)
json.dump(rows_out,open('points.json','w'),ensure_ascii=False,indent=1)
n=len(rows_out); print('points',n,'runs',len({o['run'] for o in rows_out}))
print('dt median s', st.median(o['dt_med'] for o in rows_out))
print('air sd median/max', st.median(o['air_sd'] for o in rows_out), max(o['air_sd'] for o in rows_out))
print('air mad median', st.median(o['air_mad'] for o in rows_out))
print('points with air outlier(>3MAD)', sum(o['air_out3']>0 for o in rows_out))
pp=[o for o in rows_out if o['runs_pos']]; pn=[o for o in rows_out if o['runs_neg']]
print('pre-contact +1N runs: points',len(pp),'lengths',sorted(l for o in pp for l in o['runs_pos']))
print('pre-contact -1N runs: points',len(pn),'lengths',sorted(l for o in pn for l in o['runs_neg']))
dr=[o['drift_N_per_mm'] for o in rows_out if o['drift_N_per_mm'] is not None]
print('drift N/mm median',st.median(dr),'p90',sorted(dr)[int(.9*len(dr))],'max',max(dr),'min',min(dr))
for o in pp+pn: print(' ',o['run'],o['pt'],o['x'],o['why'],'+',o['runs_pos'],'-',o['runs_neg'],'max',o['pre_max'],'min',o['pre_min'],'sd',o['air_sd'])
print('end', time.strftime('%F %T'), round(time.time()-t0,1),'s')
