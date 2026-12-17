import sys,types
S=sys.argv[1]
exec(open(S+'/load.py').read().split("p=dict(PARAMS)")[0])
src=open('paving_flatten/plan_sweep.py').read()
def mod(w,ens,endm):
    s=src.replace('0.005 * lost',f'{w} * lost')
    if ens=='old': s=s.replace('for d in (-0.5, 0.0, 0.5, 1.0)','for d in (1.0, 1.5, 2.0, 2.5)')
    if endm:  # 도착점만 벽에서 endm 더 띄움 (출발은 그대로)
        a='        j = robust_score(g0, sw, Tw, c)\n'; assert a in s
        s=s.replace(a,f"        if any((s['x1']>s['x0'] and s['x1']>xf-{endm}) or (s['x1']<s['x0'] and s['x1']<xn+{endm}) for s in sw):\n            continue\n"+a)
    m=types.ModuleType('m'); exec(compile(s,'m','exec'),m.__dict__); return m
p=dict(PARAMS); D=('20261214_205011_s04_surf','20261214_200037_s04_surf','20261214_203425_s04_surf')
def ev(xs,zs,sw,T,phys):
    r=[]
    for d in (0.,.5,1.):
        for e in (.5,.2):
            g=grid(xs,zs); l=simulate(g,[dict(s,cut=s['z']-d,cap=phys) for s in sw],T,fill_eff=e)
            v=g[10:296]; m=sum(v)/len(v); r.append((l*.075,(sum((a-m)**2 for a in v)/len(v))**.5))
    return max(a for a,_ in r), sum(a for a,_ in r)/6, sum(b for _,b in r)/6
print('phys = 옆벽을 넘기 시작하는 실제 양 가정. 값 = 측정 3개 평균 [잃는 양 최악, 평균 cm3, sigma 평균], 쓸기 수')
for name,w,ens,endm,ml,n in [('now',.005,'new',0,0.,10),('old ENS',.005,'old',0,0.,10),('cap80 n14',.005,'new',0,80.,14),('cap60 n14',.005,'new',0,60.,14),
   ('cap80 n14 loss x4',.02,'new',0,80.,14),('cap60 n14 loss x4',.02,'new',0,60.,14),('cap60 n14 loss x4 end10',.02,'new',10,60.,14),('now loss x4',.02,'new',0,0.,10)]:
    m=mod(w,ens,endm); A={126:[],80:[]}; ns=[]
    for d in D:
        a=analyze(S+'/'+d); xs=[r['x'] for r in a['rows']]; zs=[r['z'] for r in a['rows']]
        q=dict(p,flat_max_load=ml,flat_robust_max=n); sw,i=m.build_sweeps(xs,zs,a['T'],q); ns.append(len(sw))
        for ph in A: A[ph].append(ev(xs,zs,sw,i['T_plan'],ph))
    print(f'{name:26s}',*[f"phys {ph}: "+' / '.join(f'{sum(v[k] for v in A[ph])/3:.1f}' if k<2 else f'{sum(v[k] for v in A[ph])/3:.2f}' for k in range(3)) for ph in A],ns,flush=True)
