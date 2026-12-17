import sys,types,time
from multiprocessing import Pool
S=sys.argv[1]
exec(open(S+'/load.py').read().split("p=dict(PARAMS)")[0])
src=open('paving_flatten/plan_sweep.py').read()
def rp(s,a,b):
    assert s.count(a)>=1,a; return s.replace(a,b)
def mod(ens,layers,w):
    s=rp(src,'0.005 * lost',f'{w} * lost')
    if ens=='old': s=rp(s,'for d in (-0.5, 0.0, 0.5, 1.0)','for d in (1.0, 1.5, 2.0, 2.5)')
    if layers:
        s=rp(s,'Tw if s["cut"] > Tw + 0.5 else Tw + 1.0',f'Tw + rnd.choice({layers})')
        s=rp(s,'Tw + rnd.choice((0.0, 1.0))',f'Tw + rnd.choice({layers})')
    m=types.ModuleType('m'); exec(compile(s,'m','exec'),m.__dict__); return m
D=('20261214_205011_s04_surf','20261214_200037_s04_surf','20261214_203425_s04_surf')
WT=21.2
def ev(xs,zs,sw,T):
    r=[]
    for d in (0.,.5,1.):
        for e in (1.,.5,.2):
            g=grid(xs,zs); l=simulate(g,[dict(s,cut=s['z']-d,cap=max(0.,WT-(s['z']-d))**2/1.4) for s in sw],T,fill_eff=e)
            v=g[10:296]; m=sum(v)/len(v); r.append((l*.075,(sum((a-m)**2 for a in v)/len(v))**.5))
    n=len(r); return max(a for a,_ in r),sum(a for a,_ in r)/n,sum(b for _,b in r)/n
L=(0.,1.,2.,3.,4.5)
CF=[('12-14 설정(옛 ENS, 벽 31.2)','old',None,.005,31.2,3.,10,1500),('수정본(새 ENS, 벽 31.2)','new',None,.005,31.2,3.,10,1500),
 ('새 ENS, 벽 21.2','new',None,.005,21.2,0.,10,1500),('새 ENS, 벽 21.2, 층층이 n20','new',L,.005,21.2,0.,20,4000),
 ('위 + 넘침 감점 x4','new',L,.02,21.2,0.,20,4000),('위 n30','new',L,.02,21.2,0.,30,6000)]
def job(a):
    cf,d=a; name,ens,lay,w,wt,mg,n,it=cf
    r=analyze(S+'/'+d); xs=[q['x'] for q in r['rows']]; zs=[q['z'] for q in r['rows']]
    q=dict(PARAMS,flat_wall_top_z=wt,flat_wall_margin=mg,flat_robust_max=n,flat_robust_iters=it); t=time.time()
    sw,i=mod(ens,lay,w).build_sweeps(xs,zs,r['T'],q); T=i['T_plan']
    return name,d[9:15],*ev(xs,zs,sw,T),len(sw),round(T,1),round(max(zs),1),[round(s['z']-T,1) for s in sw],round(time.time()-t)
if __name__=='__main__':
    print('T 14.9: cap margin0',round((WT-14.9)**2/1.4),'margin3',round((WT-3-14.9)**2/1.4))
    with Pool() as P:
        for r in P.imap(job,[(c,d) for c in CF for d in D]): print(f'{r[0]} | {r[1]} 넘침 최악 {r[2]:.1f} 평균 {r[3]:.1f} cm3 | sd {r[4]:.2f} | n {r[5]} T {r[6]} max {r[7]} | {r[8]} {r[9]}s',flush=True)
