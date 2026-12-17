import sys,datetime,pandas as pd
print('start',datetime.datetime.now().isoformat())
o=pd.read_csv(sys.argv[1]+'/switches.csv'); o=o[(o.dir=='고정→계산')&(o.dFx.abs()>1.8)]
o=o.sort_values(['run']).reset_index(drop=True)
o['missed']=o.dt_ms>100
for h,g in o.groupby('host'):
    k=g[~g.missed]
    print(h,'전환',len(g),'실행',g.run.nunique(),'| 공백(>100ms)과 겹침',int(g.missed.sum()),'| 공백 없음',len(k),'| 앞뒤0.5s 공백>200ms',int((g.gap1s>200).sum()))
    print('  공백 없는 전환: x',k.x.min(),k.x.max(),'q3',k.q3.min(),k.q3.max(),'sd',round(k.q3.std(),3),'dFx 중앙',round(k.dFx.median(),2),k.dFx.min(),k.dFx.max(),'dB |중앙|',round(k.dB.abs().median(),2),'dt 중앙/최대',k.dt_ms.median(),k.dt_ms.max())
    print('  공백 겹침: x',sorted(g[g.missed].x.round(1)),'q3',sorted(g[g.missed].q3.round(2)))
print(o[o.host=='server'].round(2).to_string())
o['tool']=o.run.str[-4:]
k=o[~o.missed]; print(k.groupby([k.run.str[:8],'host','tool'])[['x','q3','z','dFx']].agg(['min','max','count']).round(2).to_string())
print('end',datetime.datetime.now().isoformat())
