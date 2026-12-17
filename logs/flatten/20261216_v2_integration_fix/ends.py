import sys
exec(open(sys.argv[1]+'/load.py').read().split("p=dict(PARAMS)")[0])
p=dict(PARAMS)
def rep(name,xs,zs,sw,T):
    print(name)
    for d,eta in ((0.,1.),(0.,.5),(1.,.2)):
        g=grid(xs,zs); out=[]; tot=0
        for s in sw:
            pk=peak(g,s,T,eta,d); l=simulate(g,[dict(s,cut=s['z']-d,cap=load_cap(s['z']-d,p))],T,fill_eff=eta); tot+=l
            e='far' if s['x1']>s['x0'] and s['x1']>644 else 'near' if s['x1']<s['x0'] and s['x1']<370 else ''
            if e: out.append(f"{e}@{s['x1']:.0f} peak{pk:.0f} lost{l:.0f}")
        print(f'  d{d:g} eta{eta:g}: lost total {tot:.0f} mm2 = {tot*.075:.1f} cm3 | end pushes {len(out)}/{len(sw)}:',out)
j=json.load(open(S+'/run2048.json'))['flatten']['plan']
for d in ('20261214_205011_s04_surf','20261214_200037_s04_surf','20261214_203425_s04_surf'):
    a=analyze(S+'/'+d); xs=[r['x'] for r in a['rows']]; zs=[r['z'] for r in a['rows']]; print('##',d)
    if '205011' in d: rep('actual 12-14 20:48',xs,zs,j['sweeps'],j['T'])
    sw,i=ps.build_sweeps(xs,zs,a['T'],p); rep('now (fix)',xs,zs,sw,i['T_plan'])
