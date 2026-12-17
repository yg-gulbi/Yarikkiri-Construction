"""실제 plan_robust 를 지도 8개(실측 4 + x 뒤집기 4) × seed 로 확인"""
import sys,time,datetime; from multiprocessing import Pool
sys.path.insert(0,'.'); sys.path.insert(0,'/tmp/claude-1000/s/501610592605/scratchpad')
from paving_flatten import plan_sweep as ps
from paving_flatten.params import PARAMS as P
from paving_flatten.surface_report import analyze
from paving_flatten.sweep_model import grid,simulate
S='/tmp/claude-1000/s/501610592605/scratchpad/'; W=P['flat_wall_top_z']
def ev(sw,g0,T):
    out=[]
    for d,e in ((.5,1),(1,1),(1.5,1),(1,.5)):
        g=list(g0); pk=0;ov=0
        for s in sw: simulate(g,[dict(x0=s['x0'],x1=s['x1'],cut=s['z']-d,cap=None)],T,fill_eff=e); pk=max(pk,max(g)); ov=max(ov,sum(max(0,v-W) for v in g))
        v=g[10:296]; m=sum(v)/len(v); out.append(((sum((x-m)**2 for x in v)/len(v))**.5,pk,ov,sum(g0)-sum(g)))
    return out
def job(a):
    m,fl,sd=a; r=analyze(S+f'20261214_{m}_s04_surf')['rows']; xs=[q['x'] for q in r]; zs=[q['z'] for q in r]
    if fl: xs=[1014-x for x in xs]
    t=time.process_time(); sw,i=ps.plan_robust(xs,zs,dict(P,flat_robust_seed=sd,flat_robust_lost=.04)); t=time.process_time()-t
    g0=grid(xs,zs); o=ev(sw,g0,i['T_plan'])
    return a,i['robust'],len(sw),max(x[0] for x in o),o[1][0],max(g0),max(x[1] for x in o),sum(max(0,v-W) for v in g0),max(x[2] for x in o),max(x[3] for x in o),t
if __name__=='__main__':
    print(datetime.datetime.now().isoformat()); n=int(sys.argv[1]); w=int(sys.argv[2])
    with Pool(w) as p: R=p.map(job,[(m,f,s) for m in ('205011','200037','203425','194440') for f in (0,1) for s in range(n)],chunksize=1)
    for a,rb,*v in R: print(a,rb['start'],rb['seed_J'],'J',rb['J'],'| n%2d σ최악 %.2f σ %.2f | 최고 처음 %.1f 중간 %.1f | 벽위 처음 %.0f 중간 %.0f | 끝벽 %.0f | %.0fs'%tuple(v))
    print('σ 최대 %.2f, σ최악 최대 %.2f, 벽위 늘어남 최대 %.0f, 끝벽 최대 %.0f'%(max(r[4] for r in R),max(r[3] for r in R),max(r[8]-r[7] for r in R),max(r[9] for r in R)))
    print(datetime.datetime.now().isoformat())
