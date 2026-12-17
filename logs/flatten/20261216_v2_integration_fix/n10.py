import sys
from multiprocessing import Pool
S=sys.argv[1]
exec(open(S+'/load.py').read().split("p=dict(PARAMS)")[0])
D=('20261214_205011_s04_surf','20261214_200037_s04_surf','20261214_203425_s04_surf')
def job(a):
    (n,sd0),d=a; r=analyze(S+'/'+d); xs=[q['x'] for q in r['rows']]; zs=[q['z'] for q in r['rows']]
    sw,i=ps.build_sweeps(xs,zs,r['T'],dict(PARAMS,flat_robust_max=n,flat_robust_seed=sd0)); T=i['T_plan']; o=[]
    for dl,e in ((1.,1.),(.5,.5),(1.5,.5),(0.,.5)):
        g=grid(xs,zs); k=[];l=0
        for s in sw: k.append(peak(g,s,T,e,dl)); l+=simulate(g,[dict(s,cut=s['z']-dl,cap=None)],T,fill_eff=e)
        v=g[10:296]; m=sum(v)/len(v); o.append(((sum((b-m)**2 for b in v)/len(v))**.5,max(k)*.075,l*.075))
    return o,len(sw),sum(abs(s['x1']-s['x0'])/10+12 for s in sw)/60,[(s['x0'],s['x1'],round(s['z']-T,1)) for s in sw]
if __name__=='__main__':
    C=[(n,s) for n in (10,14,20) for s in (0,1,2)]
    with Pool() as P: R=P.map(job,[(c,d) for c in C for d in D],chunksize=1)
    for k,c in enumerate(C):
        q=R[3*k:3*k+3]; print(f'한도 {c[0]} seed {c[1]} | sd',[round(a[0][0][0],2) for a in q],'최악',[round(max(v[0] for v in a[0]),2) for a in q],'| 최대 실은 양',[round(a[0][0][1],1) for a in q],'최악',[round(max(v[1] for v in a[0]),1) for a in q],'| 끝벽',[round(a[0][0][2],1) for a in q],'최악',[round(max(v[2] for v in a[0]),1) for a in q],'| n',[a[1] for a in q],'분',[round(a[2],1) for a in q])
    for d,a in zip(D,R[:3]): print('한도 10 seed 0 계획',d[9:15],a[3])
