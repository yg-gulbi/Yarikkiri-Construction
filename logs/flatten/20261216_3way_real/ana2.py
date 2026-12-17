import csv,gzip,itertools,statistics as st,datetime
print('start',datetime.datetime.now())
for n in ('rl 전 190333','rl 후 191730','anneal 전 192553','anneal 후 193828','local 전 194637','local 후 195914'):
    d=f'20261216_{n.split()[-1]}_s04_surf'
    R=list(csv.DictReader(gzip.open(d+'/samples.csv.gz','rt'))); low=[];n5=[]
    if n.startswith('rl 전'): print(R[0].keys())
    for (k,ph),q in itertools.groupby(R,key=lambda r:(r['point'],r['phase'])):
        if ph!='down': continue
        q=list(q); z=[float(r['tcp_z']) for r in q]; F=[float(r['ext_fz']) for r in q]
        air=[f for zz,f in zip(z,F) if z[0]-2.5<zz<=z[0]-.5]
        if not air: low.append((k,q[0]['x_cmd'],'짧은 하강',round(z[0],2),round(min(z),2)));continue
        ref=st.mean(air); last=[f-ref for zz,f in zip(z,F) if zz<min(z)+.1]
        if st.mean(last)<.4: low.append((k,q[0]['x_cmd'],'z %.2f→%.2f'%(z[0],min(z)),'끝 평균 %.2f 최대 %.2f'%(st.mean(last),max(last)),'마지막 12개',[round(f-ref,2) for f in F[-12:]],[round(v,2) for v in z[-12:]]))
        if abs(float(q[0]['x_cmd'])-570)<6: n5.append((q[0]['x_cmd'],round(min(z),2),round(st.mean(last),2)))
    print('##',n,'약한 점',len(low)); [print('  ',l) for l in low]; print('   570 부근',n5)
    ev=open(d+'/events.log').read().split('\n')
    for l in ev:
        if any(w in l for w in (' 652',' 362')): print('   ',l[:230])
print('end',datetime.datetime.now())
