import csv,gzip,glob,json,os,statistics as st,itertools,datetime,bisect
print('start',datetime.datetime.now(),'설정: near 6/10, 위쪽 창 규칙 재생')
pairs=[]; cur=[]
for d in sorted(glob.glob('logs/flatten/2026121[456]_*_s04_surf')):
    fs=glob.glob(d+'/samples.csv*'); 
    if not fs: continue
    o=gzip.open(fs[0],'rt') if fs[0].endswith('gz') else open(fs[0])
    G={}
    for r in csv.DictReader(o):
        if r['phase'] in('down','base','near'): G.setdefault(int(r['point']),[]).append((r['phase'],float(r['tcp_z']),float(r['ext_fz']),float(r['x_cmd'])))
    cur.append((d[-24:],G))
def segs(g): return [(p,list(q)) for p,q in itertools.groupby(g,key=lambda r:r[0])]
def replay(z,f,z0,win=None,rise=.5):
    """지금 규칙으로 멈추는 z. win=(위,아래) 이면 바로 위 구간 중앙값보다 rise 커야 함도 추가"""
    air=[b for a,b in zip(z,f) if z0-2.5<a<=z0-.5]
    if len(air)<3: return None
    ref=st.mean(air); n=0
    for i,(a,b) in enumerate(zip(z,f)):
        if a>z0-2.5: continue
        ok=b-ref>=1
        if ok and win:
            w=[f[j] for j in range(max(0,i-6000),i) if a+win[0]<=z[j]<=a+win[1]]
            ok=len(w)>=3 and b-st.median(w)>=rise
        n=n+1 if ok else 0
        if n>=3: return a
    return 'floor'
ju=[];D=[]
for name,G in cur:
    prev=None
    for k in sorted(G):
        ds=[q for p,q in segs(G[k]) if p=='down']; z=[r[1] for r in ds[-1]]; x=ds[-1][0][3]; zc=min(z)
        if name.startswith('20261216_1842') : continue
        if prev is not None: ju.append((zc-prev[1],name,x))
        prev=(x,zc)
print('이웃 점 (이전 기록)',len(ju)); 
for nm in (6,8,10,12): print('near',nm,'다시 재기 예상',sum(j[0]>nm-2.5 for j in ju),'(앞 점보다 %.1f mm 넘게 높음)'%(nm-2.5))
print('10 mm 에서도 남는 곳',[(round(a,1),n,x) for a,n,x in ju if a>7.5])
G=dict(cur)['20261216_184257_s04_surf']
print('## 이번 측정 재생: 마지막 하강, 지금 규칙 / 위쪽 1~4 mm 창 0.4·0.5·0.6 N 추가')
for k in sorted(G):
    for i,(p,q) in enumerate(s for s in segs(G[k]) if s[0]=='down'):
        z=[r[1] for r in q]; f=[r[2] for r in q]; print(k,q[0][3],'회차',i+1,'z %.1f→%.2f'%(z[0],min(z)),replay(z,f,z[0]),[replay(z,f,z[0],(1,4),r) for r in(.4,.5,.6)])
print('## 이전 기록에서 창 규칙이 닿음을 늦추는가 (멈춘 뒤 기록이 없으므로 못 멈추면 floor)')
for r in (.4,.5,.6):
    n=late=0
    for name,G in cur:
        if name.startswith('20261216_1842'): continue
        for k in G:
            q=[q for p,q in segs(G[k]) if p=='down'][-1]; z=[a[1] for a in q]; f=[a[2] for a in q]; a=replay(z,f,z[0])
            if not isinstance(a,float): continue
            b=replay(z,f,z[0],(1,4),r); n+=1; late+= (not isinstance(b,float)) or a-b>.3
    print('rise',r,'닿은 점',n,'0.3 mm 넘게 늦거나 기록 안에서 못 멈춤',late)
print('end',datetime.datetime.now())
