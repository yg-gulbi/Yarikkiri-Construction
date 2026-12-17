import sys
src=open(sys.argv[1]+'/load.py').read().split("p=dict(PARAMS)")[0]; exec(src)
p=dict(PARAMS)
for d in ('20261214_205011_s04_surf','20261214_200037_s04_surf','20261214_203425_s04_surf'):
    a=analyze(S+'/'+d); xs=[r['x'] for r in a['rows']]; zs=[r['z'] for r in a['rows']]; print('##',d)
    for ml,n in ((0.,10),(100.,10),(80.,10),(80.,14),(60.,14)):
        q=dict(p,flat_max_load=ml,flat_robust_max=n); sw,i=ps.build_sweeps(xs,zs,a['T'],q); T=i['T_plan']
        show(f'limit {ml:g} max_n {n}',xs,zs,sw,T,q)
        if ml==0: show('  same plan, blade +1 mm',xs,zs,[dict(s,z=s['z']+1) for s in sw],T,q)
