import csv,statistics as st,itertools,datetime
print('start',datetime.datetime.now())
R=list(csv.DictReader(open('samples.csv')))
print('행',len(R),'마지막 점',R[-1]['point'],R[-1]['x_cmd'],'주기',round(len(R)/float(R[-1]['t'])))
for x in (610,600,590,580,570,560,550):
    q=[r for r in R if float(r['x_cmd'])==x]
    print('## x',x)
    for ph,g in itertools.groupby(q,key=lambda r:r['phase']):
        g=list(g); z=[float(r['tcp_z']) for r in g]; f=[float(r['ext_fz']) for r in g]; t=[float(r['t']) for r in g]
        print('  ',ph,'t %.2f~%.2f'%(t[0],t[-1]),'n',len(g),'z %.2f→%.2f'%(z[0],z[-1]),'Fz 평균 %.2f 최소 %.2f 최대 %.2f'%(st.mean(f),min(f),max(f)),'fx %.2f→%.2f'%(float(g[0]['ext_fx']),float(g[-1]['ext_fx'])))
        if ph in('down','near'):
            a=[v for zz,v in zip(z,f) if z[0]-2.5<zz<=z[0]-.5]; ref=st.mean(a) if a else f[0]
            step=.5 if x in(570,580,560) and ph=='down' else 1; out=[]; k=z[0]
            while k>min(z):
                v=[vv-ref for zz,vv in zip(z,f) if k-step<=zz<k]
                if v: out.append('%.1f:%+.2f'%(k-step,st.mean(v)))
                k-=step
            print('     ',' '.join(out))
print('end',datetime.datetime.now())
