"""중간 더미 벌점 비교: 벌점 무게 w(벽 위로 쏟은 양), 여유 tol, 순서 바꾸기(swap), 반복, seed"""
import sys,random,time,datetime; from multiprocessing import Pool
sys.path.insert(0,'.')
from paving_flatten import plan_sweep as ps
from paving_flatten.params import PARAMS as P
from paving_flatten.surface_report import analyze,trap_mean
from paving_flatten.sweep_model import grid,simulate,load_cap,WALL_X
S='/tmp/claude-1000/s/501610592605/scratchpad/'; W=P['flat_wall_top_z']
def score(g0,sw,T,c,w,tol):
    t=sum(abs(s['x1']-s['x0']) for s in sw)/10+20*len(sw); tot=0
    for d,e,tan in ps.ROBUST_ENS:
        ct=dict(c,flat_repose_tan=tan); g=list(g0); r=[dict(s,cut=s['z']-d,cap=load_cap(s['z']-d,ct)) for s in sw]
        g2=list(g0); r2=[dict(s) for s in r]
        a=simulate(g,r,T,fill_eff=e,wall_top=W+tol); 
        lost=sum(s.get('overflow',0) for s in r)
        v=g[10:296]; m=sum(v)/len(v)
        # a = 잃음 + 벽 위로 쏟음. 잃음은 지도 총량 차로 구함
        real=sum(g0)-sum(g); over=a-real
        tot+=(sum((x-m)**2 for x in v)/len(v))**.5+.02*real+w*over+.0005*t
    return tot/len(ps.ROBUST_ENS)
def plan(xs,zs,c,w,tol,swap,iters,seed):
    xn,xf=c['flat_end_x'],c['flat_far_x']; g0=grid(xs,zs); Tw=sum(g0)/len(g0)
    pos=[xn]+[float(x) for x in range(370,652,10)]+[xf]
    def sweep(a,b,cut): z=min(max(round(cut,3),8.2),20.2); return dict(x0=a,x1=b,z=z,cut=z,cap=load_cap(z,c))
    seeds=[]
    for pl,T in (('greedy',trap_mean(xs,zs)),('ot',trap_mean(xs,zs)),('ot',Tw)):
        s,_=ps.build_sweeps(xs,zs,T,dict(c,flat_planner=pl)); seeds.append([{k:q[k] for k in('x0','x1','z','cut','cap')} for q in s])
    cj,cur=min(((score(g0,s,Tw,c,w,tol),s) for s in seeds),key=lambda q:q[0]); c0=(cj,cur)
    def run(cj,cur,rnd,n):
        import math; bj,best=cj,cur
        for it in range(n):
            sw=[dict(s) for s in cur]; op=rnd.random()
            if swap==1 and op<.12 and len(sw)>1:
                s=sw.pop(rnd.randrange(len(sw))); sw.insert(rnd.randrange(len(sw)+1),s)
            else:
                op=rnd.random()
                if op<.5:
                    s=rnd.choice(sw); k=rnd.choice(('x0','x1')); s[k]=float(min(max(s[k]+rnd.choice((-20,-10,-5,5,10,20)),xn),xf))
                    if abs(s['x1']-s['x0'])<20: continue
                elif op<.65: s=rnd.choice(sw); s.update(sweep(s['x0'],s['x1'],Tw+rnd.choice(ps.ROBUST_CUTS)))
                elif op<.8 and len(sw)>1: sw.pop(rnd.randrange(len(sw)))
                elif len(sw)<c['flat_robust_max']:
                    a,b=rnd.sample(pos,2)
                    if abs(a-b)<20: continue
                    sw.insert(rnd.randrange(len(sw)+1),sweep(a,b,Tw+rnd.choice(ps.ROBUST_CUTS)))
                else: continue
            j=score(g0,sw,Tw,c,w,tol)
            tp=.06*(.003/.06)**(it/n) if swap==2 else 0
            if j<cj-1e-9 or (tp and rnd.random()<math.exp((cj-j)/tp)): cur,cj=sw,j
            if cj<bj-1e-9: bj,best=cj,cur
        return bj,best
    ns,n1,n2=iters
    R=[]
    for q in range(ns):
        rnd=random.Random(seed*100+q); R.append((*run(*c0,rnd,n1),rnd))
    cj,cur,rnd=min(R,key=lambda q:q[0])
    cj,cur=run(cj,cur,rnd,n2)
    return cur,g0,Tw
def ev(sw,g0,T):
    out=[]
    for d,e in ((.5,1),(1,1),(1.5,1),(1,.5)):
        g=list(g0); pk=0;ov=0
        for s in sw: simulate(g,[dict(x0=s['x0'],x1=s['x1'],cut=s['z']-d,cap=None)],T,fill_eff=e); pk=max(pk,max(g)); ov=max(ov,sum(max(0,v-W) for v in g))
        v=g[10:296]; m=sum(v)/len(v); out.append(((sum((x-m)**2 for x in v)/len(v))**.5,pk,ov,sum(g0)-sum(g)))
    return out
def job(a):
    m,(w,tol,swap,it,seed)=a; r=analyze(S+f'20261214_{m}_s04_surf')['rows']; t=time.time()
    sw,g0,T=plan([q['x'] for q in r],[q['z'] for q in r],dict(P),w,tol,swap,it,seed); o=ev(sw,g0,T)
    return a,len(sw),max(x[0] for x in o),o[1][0],max(x[1] for x in o),max(x[2] for x in o),max(x[3] for x in o),time.time()-t
if __name__=='__main__':
    print(datetime.datetime.now().isoformat()); M=('205011','200037','203425','194440')
    V=[(w,0.,sp,it,sd) for w,sp,it in ((.02,0,(4,750,2000)),(.02,0,(3,1700,0)),(.02,2,(1,5000,0)),(.02,2,(2,2500,0)),(.02,2,(1,3000,0))) for sd in range(4)]
    res={}
    with Pool(15) as p:
        for a,*r in p.imap_unordered(job,[(m,v) for v in V for m in M]): res.setdefault(a[1][:4],[]).append((a[0],a[1][4],*r))
    for k,v in res.items():
        print(k,'σ최악: 평균 %.2f 최대 %.2f | σ 평균 %.2f 최대 %.2f | 더미 최고 %.1f | 벽위 최대 '%(sum(x[3] for x in v)/len(v),max(x[3] for x in v),sum(x[4] for x in v)/len(v),max(x[4] for x in v),max(x[5] for x in v)),{m:round(max(x[6] for x in v if x[0]==m)) for m in M},'끝벽 평균 %.0f 최대 %.0f'%(sum(x[7] for x in v)/len(v),max(x[7] for x in v)),'쓸기',sorted(x[2] for x in v),'시간 %.0f'%(sum(x[8] for x in v)/len(v)))
    print(datetime.datetime.now().isoformat())
