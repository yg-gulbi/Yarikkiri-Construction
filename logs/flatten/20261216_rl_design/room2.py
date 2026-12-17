"""확인: 액션 간격 5/2/1 mm, 그리고 계획 때 안 쓴 모래 성질 100가지에서도 좋은가"""
import sys,datetime,random; from multiprocessing import Pool
import common as c, ctypes as ct
from common import ps,P,grid; from paving_flatten.sweep_model import simulate,load_cap
c.L=ct.CDLL(c.HERE+'/ls3.so'); c.L.lsearch.restype=c.L.plan_J.restype=ct.c_float
_r=random.Random(7); HOLD=[(_r.uniform(0,2),_r.uniform(.3,1),_r.uniform(.15,.5)) for _ in range(100)]
def hold(m,fl,sw):
    g0=grid(*c.load(m,fl)); T=sum(g0)/305; o=[]; t=sum(abs(b-a) for a,b,_ in sw)/10+20*len(sw)
    for d,e,tan in HOLD:
        g=list(g0); q=dict(P,flat_repose_tan=tan); l=simulate(g,[dict(x0=a,x1=b,cut=T+k-d,cap=load_cap(T+k-d,q)) for a,b,k in sw],T,fill_eff=e,wall_top=P['flat_wall_top_z']); v=g[10:296]; u=sum(v)/286; o.append(((sum((x-u)**2 for x in v)/286)**.5,l))
    s=sorted(x[0] for x in o); return sum(x[0]+.02*x[1] for x in o)/100+.0005*t,sum(s)/100,s[89],sum(x[1] for x in o)/100
def job(a):
    m,fl,(nm,gs,t,T0),sd=a; g,top,T=c.real(m,fl); j,sw,e=c.lsearch(g,top,gs,30,t,T0,.002,sd); return a,j,hold(m,fl,sw),len(sw)
if __name__=='__main__':
    print('start',datetime.datetime.now().isoformat(),flush=True); cfg=[('5mm 30초',5,30,.1),('2mm 30초',2,30,.1),('1mm 30초',1,30,.1),('2mm 100초',2,100,.1)]; R={}
    with Pool(14) as p:
        for a,j,h,n in p.imap_unordered(job,[(m,f,k,s) for k in cfg for m in c.REAL for f in(0,1) for s in range(2)],chunksize=1): R.setdefault(a[2],[]).append((j,n,*h))
    for k in cfg: r=R[k]; av=[sum(x[i] for x in r)/len(r) for i in range(6)]; print('%-10s J %.3f (최악 %.3f) 쓸기 %.1f | 안 쓴 성질: J %.3f σ %.2f 90%% %.2f 잃음 %.1f'%(k[0],av[0],max(x[0] for x in r),*av[1:]))
    print('end',datetime.datetime.now().isoformat())
