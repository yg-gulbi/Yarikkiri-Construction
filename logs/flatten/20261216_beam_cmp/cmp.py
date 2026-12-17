"""지금 방식(무작위로 고치기) 과 beam 탐색 비교. 로봇 없음, 시뮬레이션만. 사용: python3 cmp.py check|run"""
import sys,os,time,datetime,random,ctypes as ct,json
from multiprocessing import Pool
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE+'/../../../ws_cobot1/src/paving_flatten')
from paving_flatten import plan_sweep as ps
from paving_flatten.params import PARAMS as P
from paving_flatten.surface_report import analyze
from paving_flatten.sweep_model import grid,simulate,load_cap
DATA='/tmp/claude-1000/s/501610592605/scratchpad/'
class S(ct.Structure): _fields_=[(k,ct.c_double) for k in('x0','x1','z')]
class C(ct.Structure): _fields_=[(k,ct.c_double) for k in('lost_w','time_w','wtop','marg','xn','xf','zlo','zhi','Tw')]+[('maxn',ct.c_int)]
L=ct.CDLL(HERE+'/sim.so')
for f in('score','beam','local'): getattr(L,f).restype=ct.c_double
D=ct.c_double
def G(g): return (D*305)(*g)
def cfg(T): return C(P['flat_robust_lost'],.0005,P['flat_wall_top_z'],P['flat_wall_margin'],P['flat_end_x'],P['flat_far_x'],P['floor_z']+P['floor_margin'],P['start_z']-1,T,P['flat_robust_max'])
def arr(sw): return (S*24)(*[S(s['x0'],s['x1'],s['z']) for s in sw])
def lst(a,n): return [dict(x0=a[i].x0,x1=a[i].x1,z=a[i].z) for i in range(n)]
def load(m,fl):
    r=analyze(DATA+f'20261214_{m}_s04_surf')['rows']; xs=[q['x'] for q in r]; zs=[q['z'] for q in r]
    if fl: xs=[1014-x for x in xs]
    return xs,zs
def one(g0,T):   # plan_robust 와 같은 '하나씩' 출발 계획
    c=dict(P); xn,xf=c['flat_end_x'],c['flat_far_x']; lo,hi=c['floor_z']+c['floor_margin'],c['start_z']-1
    pos=[float(xn)]+[float(x) for x in range(360,659,10) if xn<x<xf]+[float(xf)]
    def sweep(a,b,cut):
        z=min(max(round(cut,3),lo),hi); return dict(x0=a,x1=b,z=z,cut=z,cap=load_cap(z,c))
    return ps.one_by_one(g0,T,c,pos,sweep,int(c['flat_robust_max']))
def parts(g0,sw,T,ens):
    o=[]
    for d,e,tan in ens:
        g=list(g0); c=dict(P,flat_repose_tan=tan)
        l=simulate(g,[dict(x0=s['x0'],x1=s['x1'],cut=s['z']-d,cap=load_cap(s['z']-d,c)) for s in sw],T,fill_eff=e,wall_top=P['flat_wall_top_z'])
        v=g[10:296]; m=sum(v)/len(v); o.append(((sum((x-m)**2 for x in v)/len(v))**.5,l))
    return o
_r=random.Random(7); HOLD=[(_r.uniform(0,2),_r.uniform(.3,1),_r.uniform(.15,.5)) for _ in range(100)]   # 계획 때 안 쓴 모래 성질 100가지
def summ(g0,sw,T):
    t=sum(abs(s['x1']-s['x0']) for s in sw)/10+20*len(sw); a=parts(g0,sw,T,ps.ROBUST_ENS); h=parts(g0,sw,T,HOLD); n=len(a)
    hs=sorted(x[0] for x in h)
    return dict(J=ps.robust_score(g0,sw,T,P),sd=sum(x[0] for x in a)/n,lost=sum(x[1] for x in a)/n,n=len(sw),t=t,
                hJ=sum(x[0]+.02*x[1] for x in h)/100+.0005*t,hsd=sum(hs)/100,h90=hs[89])
def job(a):
    m,fl,meth,seed=a; xs,zs=load(m,fl); g0=grid(xs,zs); T=sum(g0)/305; c=cfg(T); out=(S*24)(); n=ct.c_int(); t0=time.process_time()
    if meth=='지금(Python 3000번)':
        sw,_=ps.plan_robust(xs,zs,dict(P,flat_robust_seed=seed))
    elif meth.startswith('지금(C'):      # 같은 방식, 같은 시간
        lim=float(meth.split()[1][:-2]); s0=one(g0,T); t0=time.process_time()
        L.local(G(g0),ct.byref(c),arr(s0),len(s0),1000000,ct.c_long(5000),ct.c_long(20000),D(lim),seed,out,ct.byref(n)); sw=lst(out,n.value)
    else:
        W=int(meth.split()[1]); cur=(D*25)(); L.beam(G(g0),ct.byref(c),W,max(1,min(W,20)),out,ct.byref(n),cur); sw=lst(out,n.value)
        if '+다듬기' in meth:
            o2=(S*24)(); L.local(G(g0),ct.byref(c),out,n.value,4,ct.c_long(5000),ct.c_long(20000),D(1e9),seed,o2,ct.byref(n)); sw=lst(o2,n.value)
    t=time.process_time()-t0
    return a,summ(g0,sw,T),t,[(s['x0'],s['x1'],round(s['z']-T,2)) for s in sw]
if __name__=='__main__':
    print('start',datetime.datetime.now().isoformat(),sys.argv[1:],{k:P[k] for k in P if k.startswith('flat_robust') or k in('flat_wall_top_z','flat_wall_margin','flat_end_x','flat_far_x')},flush=True)
    if sys.argv[1]=='check':
        rnd=random.Random(1); w=0; k=0
        for m in('205011','200037','203425','194440'):
            xs,zs=load(m,0); g0=grid(xs,zs); T=sum(g0)/305; c=cfg(T)
            for _ in range(100):
                sw=[]
                for _ in range(rnd.randint(1,20)):
                    x,y=rnd.sample(range(362,653),2); sw.append(dict(x0=float(x),x1=float(y),z=min(20.2,max(8.2,round(T+rnd.choice(ps.ROBUST_CUTS),3)))))
                w=max(w,abs(ps.robust_score(g0,sw,T,P)-L.score(G(g0),arr(sw),len(sw),ct.byref(c)))); k+=1
        print('C 와 Python J 차이 최대',w,'계획',k,'개')
        for W in(1,10):print(job(('205011',0,f'beam {W}',0)),flush=True)
        for m in sorted(d[9:15] for d in os.listdir(DATA) if d.endswith('_s04_surf')):
            xs,zs=load(m,0); g=grid(xs,zs); v=g[10:296]; a=sum(v)/286; print(m,len(xs),'점 σ %.2f'%((sum((x-a)**2 for x in v)/286)**.5))
    else:
        J=[(m,f,me,s) for me,ns in json.loads(sys.argv[2]).items() for m in sys.argv[3].split(',') for f in(0,1) for s in range(ns)]
        res={}
        with Pool(int(sys.argv[4])) as p:
            for a,s,t,sw in p.imap_unordered(job,J,chunksize=1):
                res.setdefault(a[2],[]).append((a,s,t)); print(json.dumps(dict(a=a,s=s,t=t,sw=sw),ensure_ascii=False),flush=True)
        for me,r in res.items():
            av=lambda f:sum(map(f,r))/len(r)
            print('##',me,len(r),'| J %.3f (최악 %.3f) σ %.2f 잃음 %.1f 쓸기 %.1f 시간 %.0f | 안 쓴 성질: J %.3f σ %.2f 90%% %.2f | 계산 %.1fs'%(av(lambda x:x[1]['J']),max(x[1]['J'] for x in r),*[av(lambda x,k=k:x[1][k]) for k in('sd','lost','n','t','hJ','hsd','h90')],av(lambda x:x[2])))
    print('end',datetime.datetime.now().isoformat())
