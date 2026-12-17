import sys,time
from multiprocessing import Pool
S=sys.argv[1]
exec(open(S+'/load.py').read().split("p=dict(PARAMS)")[0])
def job(d):
    r=analyze(S+'/'+d); xs=[q['x'] for q in r['rows']]; zs=[q['z'] for q in r['rows']]; t=time.time()
    sw,i=ps.build_sweeps(xs,zs,r['T'],dict(PARAMS)); t=time.time()-t; T=i['T_plan']; g=grid(xs,zs); pk=[];end=0
    for s in sw: pk.append(peak(g,s,T,1.,1.)); end+=simulate(g,[dict(s,cut=s['z']-1.,cap=None)],T)
    v=g[10:296]; m=sum(v)/len(v); pr=fs.predict_ens(xs,zs,sw,T,PARAMS)
    return d[9:15],f"sd {(sum((b-m)**2 for b in v)/len(v))**.5:.2f} 최대 실은 양 {max(pk)*.075:.1f} cm3, 7.4 초과 {sum(b>99 for b in pk)}, 끝벽 {end*.075:.1f} cm3, 쓸기 {len(sw)}, 계획 {t:.0f}s, 12가정 {pr}",f"620~652 최고 z {max(z for x,z in zip(xs,zs) if x>=610)}",[round(s['z']-T,1) for s in sw]
if __name__=='__main__':
    with Pool(3) as P:
        for r in P.imap(job,('20261214_205011_s04_surf','20261214_200037_s04_surf','20261214_203425_s04_surf')): print(*r,flush=True)
